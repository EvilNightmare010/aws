import os
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from mangum import Mangum
from sqlalchemy import Column, DateTime, Index, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

S3_BUCKET = os.getenv("S3_BUCKET", "")
AWS_REGION = os.getenv("AWS_REGION", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")
PRESIGN_EXPIRES = int(os.getenv("PRESIGN_EXPIRES", "3600"))

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg"}
ALLOWED_CONTENT_TYPES = {"image/png", "image/jpeg", "image/jpg"}

app = FastAPI(title="FastAPI S3 RDS")

Base = declarative_base()
engine = create_engine(DATABASE_URL, pool_pre_ping=True) if DATABASE_URL else None
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine) if engine else None
s3_client = boto3.client("s3", region_name=AWS_REGION) if AWS_REGION else boto3.client("s3")


class ImageRecord(Base):
    __tablename__ = "image_records"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(255), index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    s3_key = Column(String(512), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_user_filename", "username", "filename"),)


@app.on_event("startup")
def startup() -> None:
    if engine:
        Base.metadata.create_all(bind=engine)


def ensure_configured() -> None:
    if not S3_BUCKET:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "S3_BUCKET no configurado"
        )
    if not DATABASE_URL or not SessionLocal:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "DATABASE_URL no configurado"
        )


def sanitize_segment(value: str) -> str:
    cleaned = value.strip()
    cleaned = cleaned.replace("/", "_").replace("\\", "_")
    return cleaned


def validate_upload(file: UploadFile) -> str:
    if not file.filename:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nombre de archivo requerido")
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Formato no permitido. Use PNG o JPG/JPEG",
        )
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Content-Type no permitido",
        )
    return ext


@app.get("/")
def read_root():
    return {"message": "API S3 + RDS OK"}


@app.post("/images/")
async def upload_image(
    username: str = Form(...),
    file: UploadFile = File(...),
):
    ensure_configured()
    user = sanitize_segment(username)
    if not user:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Usuario requerido")
    validate_upload(file)

    filename = Path(file.filename).name
    s3_key = f"{user}/{filename}"

    try:
        with SessionLocal() as session:
            existing = (
                session.query(ImageRecord)
                .filter(ImageRecord.username == user, ImageRecord.filename == filename)
                .first()
            )
            if existing:
                raise HTTPException(
                    status.HTTP_409_CONFLICT, "La imagen ya existe para el usuario"
                )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Error guardando en RDS"
        ) from exc

    try:
        s3_client.upload_fileobj(
            file.file,
            S3_BUCKET,
            s3_key,
            ExtraArgs={"ContentType": file.content_type or "application/octet-stream"},
        )
    except ClientError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Error subiendo archivo a S3"
        ) from exc

    record = ImageRecord(
        username=user,
        filename=filename,
        s3_key=s3_key,
        created_at=datetime.now(timezone.utc),
    )

    try:
        with SessionLocal() as session:
            session.add(record)
            session.commit()
            session.refresh(record)
    except Exception as exc:
        try:
            s3_client.delete_object(Bucket=S3_BUCKET, Key=s3_key)
        except ClientError:
            pass
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Error guardando en RDS"
        ) from exc

    return {
        "id": record.id,
        "usuario": record.username,
        "imagen": record.filename,
        "s3_key": record.s3_key,
        "fecha_creacion": record.created_at.isoformat(),
    }


@app.get("/images/")
def get_image(username: str, image_name: str):
    ensure_configured()
    user = sanitize_segment(username)
    if not user:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Usuario requerido")

    filename = Path(image_name).name
    if not filename:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nombre de imagen requerido")

    try:
        with SessionLocal() as session:
            user_exists = (
                session.query(ImageRecord)
                .filter(ImageRecord.username == user)
                .first()
            )
            if not user_exists:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "El usuario no existe")
            record = (
                session.query(ImageRecord)
                .filter(ImageRecord.username == user, ImageRecord.filename == filename)
                .first()
            )
            if not record:
                raise HTTPException(
                    status.HTTP_404_NOT_FOUND,
                    "La imagen no existe para el usuario",
                )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Error consultando RDS"
        ) from exc

    try:
        url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": S3_BUCKET, "Key": record.s3_key},
            ExpiresIn=PRESIGN_EXPIRES,
        )
    except ClientError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Error generando URL prefirmada"
        ) from exc

    return {
        "usuario": record.username,
        "imagen": record.filename,
        "url": url,
        "fecha_creacion": record.created_at.isoformat(),
    }


handler = Mangum(app)

