import os  # Acceso a variables de entorno.
from datetime import datetime, timezone  # Fecha y hora con zona horaria.
from pathlib import Path  # Manejo de rutas y extensiones.

import boto3  # SDK de AWS para S3.
from botocore.exceptions import ClientError  # Manejo de errores de AWS.
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status  # API y tipos HTTP.
from mangum import Mangum  # Adaptador para Lambda.
from sqlalchemy import Column, DateTime, Index, Integer, String, create_engine  # ORM y DB.
from sqlalchemy.orm import declarative_base, sessionmaker  # Base declarativa y sesiones.

S3_BUCKET = os.getenv("S3_BUCKET", "")  # Bucket objetivo desde entorno.
AWS_REGION = os.getenv("AWS_REGION", "")  # Region AWS desde entorno.
DATABASE_URL = os.getenv("DATABASE_URL", "")  # URL de conexion a RDS.
PRESIGN_EXPIRES = int(os.getenv("PRESIGN_EXPIRES", "3600"))  # TTL URL prefirmada.

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg"}  # Extensiones permitidas.
ALLOWED_CONTENT_TYPES = {"image/png", "image/jpeg", "image/jpg"}  # MIME permitidos.

app = FastAPI(title="FastAPI S3 RDS")  # Crea aplicacion FastAPI.

Base = declarative_base()  # Base para modelos ORM.
engine = create_engine(DATABASE_URL, pool_pre_ping=True) if DATABASE_URL else None  # Motor DB.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine) if engine else None  # Sesiones.
s3_client = boto3.client("s3", region_name=AWS_REGION) if AWS_REGION else boto3.client("s3")  # Cliente S3.


class ImageRecord(Base):  # Modelo para registrar imagenes.
    __tablename__ = "image_records"  # Nombre de la tabla.

    id = Column(Integer, primary_key=True, index=True)  # PK autoincremental.
    username = Column(String(255), index=True, nullable=False)  # Usuario propietario.
    filename = Column(String(255), nullable=False)  # Nombre del archivo.
    s3_key = Column(String(512), nullable=False)  # Ruta en S3.
    created_at = Column(DateTime(timezone=True), nullable=False)  # Fecha de creacion.

    __table_args__ = (Index("ix_user_filename", "username", "filename"),)  # Indice compuesto.


@app.on_event("startup")  # Evento al iniciar la app.
def startup() -> None:  # Inicializa recursos.
    if engine:  # Verifica que exista motor.
        Base.metadata.create_all(bind=engine)  # Crea tabla si no existe.


def ensure_configured() -> None:  # Valida variables obligatorias.
    if not S3_BUCKET:  # Bucket no definido.
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "S3_BUCKET no configurado")  # Error 500.
    if not DATABASE_URL or not SessionLocal:  # DB no configurada.
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "DATABASE_URL no configurado")  # Error 500.


def sanitize_segment(value: str) -> str:  # Limpia segmentos usados en S3.
    cleaned = value.strip()  # Quita espacios laterales.
    cleaned = cleaned.replace("/", "_").replace("\\", "_")  # Evita rutas anidadas.
    return cleaned  # Devuelve texto limpio.


def validate_upload(file: UploadFile) -> str:  # Valida archivo subido.
    if not file.filename:  # Verifica nombre presente.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nombre de archivo requerido")  # Error 400.
    ext = Path(file.filename).suffix.lower()  # Toma extension en minuscula.
    if ext not in ALLOWED_EXTENSIONS:  # Valida extension permitida.
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Formato no permitido. Use PNG o JPG/JPEG")  # Error 415.
    if file.content_type not in ALLOWED_CONTENT_TYPES:  # Valida tipo MIME.
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Content-Type no permitido")  # Error 415.
    return ext  # Retorna extension valida.


@app.get("/")  # Endpoint raiz.
def read_root():  # Respuesta basica de salud.
    return {"message": "API S3 + RDS OK"}  # Confirma que la API responde.


@app.post("/images/")  # Endpoint de carga.
async def upload_image(  # Define ruta POST.
    username: str = Form(...),  # Campo de usuario.
    file: UploadFile = File(...),  # Archivo binario.
):  # Cierra firma.
    ensure_configured()  # Verifica variables de entorno.
    user = sanitize_segment(username)  # Limpia usuario para S3.
    if not user:  # Valida usuario.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Usuario requerido")  # Error 400.
    validate_upload(file)  # Valida extension y MIME.

    filename = Path(file.filename).name  # Toma nombre base.
    s3_key = f"{user}/{filename}"  # Organiza por usuario.

    try:  # Bloque de consulta a RDS.
        with SessionLocal() as session:  # Abre sesion DB.
            existing = (  # Busca duplicado.
                session.query(ImageRecord)  # Consulta tabla.
                .filter(ImageRecord.username == user, ImageRecord.filename == filename)  # Filtro por usuario/archivo.
                .first()  # Toma el primer registro.
            )  # Cierra consulta.
            if existing:  # Si ya existe.
                raise HTTPException(status.HTTP_409_CONFLICT, "La imagen ya existe para el usuario")  # Error 409.
    except HTTPException:  # Repropaga errores HTTP.
        raise  # Mantiene el mismo error.
    except Exception as exc:  # Cualquier otro error.
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Error guardando en RDS") from exc  # Error 500.

    try:  # Bloque de subida a S3.
        s3_client.upload_fileobj(  # Sube el archivo.
            file.file,  # Contenido del archivo.
            S3_BUCKET,  # Bucket destino.
            s3_key,  # Clave en S3.
            ExtraArgs={"ContentType": file.content_type or "application/octet-stream"},  # Conserva MIME.
        )  # Cierra subida.
    except ClientError as exc:  # Error desde AWS.
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Error subiendo archivo a S3") from exc  # Error 502.

    record = ImageRecord(  # Construye registro ORM.
        username=user,  # Usuario asociado.
        filename=filename,  # Nombre del archivo.
        s3_key=s3_key,  # Ruta en S3.
        created_at=datetime.now(timezone.utc),  # Fecha en UTC.
    )  # Cierra construccion.

    try:  # Bloque de insercion en RDS.
        with SessionLocal() as session:  # Abre sesion DB.
            session.add(record)  # Agrega registro.
            session.commit()  # Confirma cambios.
            session.refresh(record)  # Actualiza PK generada.
    except Exception as exc:  # Error al guardar.
        try:  # Intento de rollback en S3.
            s3_client.delete_object(Bucket=S3_BUCKET, Key=s3_key)  # Elimina archivo subido.
        except ClientError:  # Ignora error de borrado.
            pass  # No interrumpe por error secundario.
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Error guardando en RDS") from exc  # Error 500.

    return {  # Respuesta final.
        "id": record.id,  # ID interno.
        "usuario": record.username,  # Usuario.
        "imagen": record.filename,  # Archivo.
        "s3_key": record.s3_key,  # Ruta S3.
        "fecha_creacion": record.created_at.isoformat(),  # Fecha ISO.
    }  # Fin de respuesta.


@app.get("/images/")  # Endpoint de consulta.
def get_image(username: str, image_name: str):  # Parametros requeridos.
    ensure_configured()  # Verifica variables de entorno.
    user = sanitize_segment(username)  # Limpia usuario.
    if not user:  # Valida usuario.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Usuario requerido")  # Error 400.

    filename = Path(image_name).name  # Toma nombre base.
    if not filename:  # Valida nombre.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nombre de imagen requerido")  # Error 400.

    try:  # Bloque de consulta RDS.
        with SessionLocal() as session:  # Abre sesion DB.
            user_exists = (  # Verifica usuario.
                session.query(ImageRecord)  # Consulta tabla.
                .filter(ImageRecord.username == user)  # Filtro por usuario.
                .first()  # Toma primer registro.
            )  # Cierra consulta.
            if not user_exists:  # Usuario no encontrado.
                raise HTTPException(status.HTTP_404_NOT_FOUND, "El usuario no existe")  # Error 404.
            record = (  # Busca la imagen.
                session.query(ImageRecord)  # Consulta tabla.
                .filter(ImageRecord.username == user, ImageRecord.filename == filename)  # Filtro completo.
                .first()  # Toma primer registro.
            )  # Cierra consulta.
            if not record:  # Imagen no encontrada.
                raise HTTPException(status.HTTP_404_NOT_FOUND, "La imagen no existe para el usuario")  # Error 404.
    except HTTPException:  # Repropaga errores HTTP.
        raise  # Mantiene el mismo error.
    except Exception as exc:  # Cualquier otro error.
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Error consultando RDS") from exc  # Error 500.

    try:  # Bloque de URL prefirmada.
        url = s3_client.generate_presigned_url(  # Genera URL temporal.
            "get_object",  # Operacion S3.
            Params={"Bucket": S3_BUCKET, "Key": record.s3_key},  # Parametros de objeto.
            ExpiresIn=PRESIGN_EXPIRES,  # Tiempo de expiracion.
        )  # Cierra llamada.
    except ClientError as exc:  # Error desde AWS.
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Error generando URL prefirmada") from exc  # Error 502.

    return {  # Respuesta final.
        "usuario": record.username,  # Usuario.
        "imagen": record.filename,  # Archivo.
        "url": url,  # URL temporal.
        "fecha_creacion": record.created_at.isoformat(),  # Fecha ISO.
    }  # Fin de respuesta.


handler = Mangum(app)  # Entry point para AWS Lambda.