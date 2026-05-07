# Taller AWS - Sistemas Operativos (S3, EC2, FastAPI, Docker, ECR, Lambda)

Este README guia la ejecucion completa del taller. Seguir el orden y agregar evidencias en los marcadores indicados.

## 0) Requisitos previos
- Cuenta AWS con permisos para S3, EC2, RDS, ECR, Lambda e IAM.
- AWS CLI configurado (verificar con `aws sts get-caller-identity`).
- Git, Docker y Python 3.11.
- Acceso a Internet desde el equipo de evaluacion.

## 0.1) Estructura del repositorio
- [main.py](main.py) (API FastAPI).
- [requirements.txt](requirements.txt) (dependencias).
- [Dockerfile](Dockerfile) (contenedor local).
- [Dockerfile.lambda](Dockerfile.lambda) (imagen para Lambda).
- [run_container.sh](run_container.sh) (ejecucion local con Docker).
- [.env.example](.env.example) (variables de entorno).
- Carpeta de evidencias: [evidencias](evidencias) (capturas organizadas por punto).
- Carpeta S3 para el punto 1: [AWS/punto1_s3](AWS/punto1_s3).
  - [AWS/punto1_s3/archivo_prueba_s3.txt](AWS/punto1_s3/archivo_prueba_s3.txt)
  - [AWS/punto1_s3/archivos_multiples](AWS/punto1_s3/archivos_multiples)
  - [AWS/punto1_s3/boto3_punto1_s3.py](AWS/punto1_s3/boto3_punto1_s3.py)

## 1) Gestion de archivos en Amazon S3

### 1a) Creacion del bucket
1. Verificar credenciales y region:
```bash
aws --version
aws sts get-caller-identity
aws configure get region
```
2. Crear el bucket con el nombre exacto `user-1018233565-ueia-so`.
   - Si la region es `us-east-1`:
```bash
aws s3api create-bucket --bucket user-1018233565-ueia-so --region us-east-1
```
   - Si la region es otra (ejemplo `us-west-2`):
```bash
aws s3api create-bucket \
  --bucket user-1018233565-ueia-so \
  --region us-west-2 \
  --create-bucket-configuration LocationConstraint=us-west-2
```
3. Verificar existencia:
```bash
aws s3api head-bucket --bucket user-1018233565-ueia-so
```

EVIDENCIA 1A: insertar captura del bucket creado en la consola S3 en [evidencias/1_s3](evidencias/1_s3).

### 1b) Operaciones usando Bash / AWS CLI
1. Cargar un archivo:
```bash
aws s3 cp AWS/punto1_s3/archivo_prueba_s3.txt s3://user-1018233565-ueia-so/cli/archivo_prueba_s3.txt
```
2. Verificar carga:
```bash
aws s3 ls s3://user-1018233565-ueia-so/cli/
```
3. Descargar en otra carpeta:
```bash
mkdir -p AWS/punto1_s3/descargas_cli
aws s3 cp s3://user-1018233565-ueia-so/cli/archivo_prueba_s3.txt AWS/punto1_s3/descargas_cli/archivo_prueba_s3.txt
```
4. Verificar descarga (integridad):
```bash
sha256sum AWS/punto1_s3/archivo_prueba_s3.txt
sha256sum AWS/punto1_s3/descargas_cli/archivo_prueba_s3.txt
```
5. Multiples archivos (carga y descarga):
```bash
aws s3 cp AWS/punto1_s3/archivos_multiples s3://user-1018233565-ueia-so/cli-multi/ --recursive
aws s3 ls s3://user-1018233565-ueia-so/cli-multi/
mkdir -p AWS/punto1_s3/descargas_cli_multi
aws s3 cp s3://user-1018233565-ueia-so/cli-multi/ AWS/punto1_s3/descargas_cli_multi/ --recursive
sha256sum AWS/punto1_s3/archivos_multiples/archivo_multi_1.txt AWS/punto1_s3/archivos_multiples/archivo_multi_2.txt AWS/punto1_s3/archivos_multiples/archivo_multi_3.txt
sha256sum AWS/punto1_s3/descargas_cli_multi/archivo_multi_1.txt AWS/punto1_s3/descargas_cli_multi/archivo_multi_2.txt AWS/punto1_s3/descargas_cli_multi/archivo_multi_3.txt
```

EVIDENCIA 1B-1: captura del comando de carga y listado en S3 en [evidencias/1_s3](evidencias/1_s3).
EVIDENCIA 1B-2: captura de descarga y hashes iguales en [evidencias/1_s3](evidencias/1_s3).
EVIDENCIA 1B-3: captura de carga/descarga multiple y listado del prefijo en [evidencias/1_s3](evidencias/1_s3).

### 1c) Operaciones usando boto3 (Python)
1. Crear entorno e instalar boto3:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install boto3
```
2. Carga y descarga de un archivo:
```bash
python3 AWS/punto1_s3/boto3_punto1_s3.py single \
  --bucket user-1018233565-ueia-so \
  --file AWS/punto1_s3/archivo_prueba_s3.txt \
  --key boto3/archivo_prueba_s3.txt \
  --download-dir AWS/punto1_s3/descargas_boto3
```
3. Carga y descarga de tres archivos:
```bash
python3 AWS/punto1_s3/boto3_punto1_s3.py multi \
  --bucket user-1018233565-ueia-so \
  --source-dir AWS/punto1_s3/archivos_multiples \
  --prefix boto3-multi \
  --download-dir AWS/punto1_s3/descargas_boto3_multi
```

EVIDENCIA 1C-1: captura de salida del script (verificacion OK) en [evidencias/1_s3](evidencias/1_s3).
EVIDENCIA 1C-2: captura del listado en S3 del prefijo boto3-multi en [evidencias/1_s3](evidencias/1_s3).

## 2) Despliegue de aplicacion FastAPI en Amazon EC2

### 2a) Crear repositorio en GitHub y subir codigo
```bash
git init
git add .
git commit -m "Inicial: taller AWS"
git branch -M main
git remote add origin <URL_DEL_REPO>
git push -u origin main
```

EVIDENCIA 2A: captura del repo en GitHub con archivos en [evidencias/2_ec2](evidencias/2_ec2).

### 2b) Crear instancia EC2
- AMI recomendada: Ubuntu 22.04 LTS.
- Tipo: t2.micro o t3.micro.
- Security Group:
  - Inbound SSH 22 desde tu IP.
  - Inbound TCP 8000 desde 0.0.0.0/0.

EVIDENCIA 2B-1: captura de la instancia en estado running en [evidencias/2_ec2](evidencias/2_ec2).
EVIDENCIA 2B-2: captura del Security Group con el puerto 8000 abierto en [evidencias/2_ec2](evidencias/2_ec2).

### 2c) Clonar y ejecutar en la instancia
```bash
chmod 400 <KEY.pem>
ssh -i <KEY.pem> ubuntu@<PUBLIC_IP>
sudo apt update
sudo apt install -y python3-venv python3-pip git
git clone <URL_DEL_REPO>
cd <NOMBRE_DEL_REPO>
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

EVIDENCIA 2C-1: captura del `curl http://localhost:8000/` en la instancia en [evidencias/2_ec2](evidencias/2_ec2).
EVIDENCIA 2C-2: captura en navegador `http://<PUBLIC_IP>:8000/` en [evidencias/2_ec2](evidencias/2_ec2).

### 2d) Servicio systemd (autoarranque)
```bash
sudo tee /etc/systemd/system/fastapi-app.service > /dev/null <<'EOF'
[Unit]
Description=FastAPI App
After=network.target

[Service]
User=<usuario>
WorkingDirectory=<ruta_repo>
Environment="PATH=<ruta_repo>/.venv/bin"
ExecStart=<ruta_repo>/.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable fastapi-app
sudo systemctl start fastapi-app
sudo systemctl status fastapi-app
```

EVIDENCIA 2D: captura del servicio `active (running)` en [evidencias/2_ec2](evidencias/2_ec2).

## 3) Desarrollo y despliegue de la aplicacion FastAPI

### 3a) Endpoints requeridos
- POST `/images/` (multipart/form-data)
  - `username`: string
  - `file`: PNG o JPG/JPEG
  - Valida extension y `Content-Type`. Si es invalido retorna 415.
- GET `/images/?username=<user>&image_name=<archivo>`
  - Retorna URL prefirmada y fecha.
  - Si no existe usuario o imagen, retorna 404 con mensaje claro.

Pruebas con curl:
```bash
curl -X POST \
  -F "username=juan" \
  -F "file=@/ruta/imagen.png" \
  http://localhost:8000/images/

curl "http://localhost:8000/images/?username=juan&image_name=imagen.png"
```

EVIDENCIA 3A: captura de respuesta exitosa POST y GET en [evidencias/3_app](evidencias/3_app).

### 3b) S3 y RDS
- Bucket: `user-1018233565-ueia-so`.
- RDS recomendado: PostgreSQL.
- DATABASE_URL (ejemplo):
  `postgresql+psycopg2://user:password@rds-endpoint:5432/dbname`
- La tabla se crea automaticamente al iniciar la app.

EVIDENCIA 3B-1: captura del bucket con objetos almacenados por usuario en [evidencias/3_app](evidencias/3_app).
EVIDENCIA 3B-2: captura del RDS en estado disponible en [evidencias/3_app](evidencias/3_app).

### 3c) Contenerizacion (Docker)
```bash
cp .env.example .env
# Editar .env con valores reales
docker build -t fastapi-test .
./run_container.sh
```

EVIDENCIA 3C: captura del contenedor ejecutando y respuesta en navegador en [evidencias/3_app](evidencias/3_app).

### 3d) Publicacion en ECR
1. Crear repositorio en ECR (ejemplo: fastapi-s3-rds).
2. Login:
```bash
aws ecr get-login-password --region <region> | docker login --username AWS --password-stdin <account>.dkr.ecr.<region>.amazonaws.com
```
3. Build y push:
```bash
docker build -f Dockerfile.lambda -t fastapi-s3-rds-lambda .
docker tag fastapi-s3-rds-lambda:latest <account>.dkr.ecr.<region>.amazonaws.com/fastapi-s3-rds:latest
docker push <account>.dkr.ecr.<region>.amazonaws.com/fastapi-s3-rds:latest
```

EVIDENCIA 3D: captura del repositorio ECR con la imagen publicada en [evidencias/3_app](evidencias/3_app).

### 3e) Despliegue en AWS Lambda
1. Crear funcion Lambda desde imagen ECR.
2. Configurar variables de entorno (AWS_REGION, S3_BUCKET, DATABASE_URL, PRESIGN_EXPIRES).
3. Asignar rol IAM con permisos S3: GetObject, PutObject, ListBucket.
4. Si RDS esta en VPC, asociar la Lambda a la VPC y SG correctos.
5. Crear Function URL (Auth: NONE).

EVIDENCIA 3E-1: captura de la funcion Lambda creada en [evidencias/3_app](evidencias/3_app).
EVIDENCIA 3E-2: captura de la Function URL y prueba con curl en [evidencias/3_app](evidencias/3_app).

### 3f) Entrega del proyecto
- El repositorio debe contener codigo, Dockerfiles, scripts, README y evidencias.
- Agregar las capturas en el README o en una carpeta de evidencias y enlazarlas desde aqui.

EVIDENCIA 3F: captura del repo final con evidencias incluidas en [evidencias/3_app](evidencias/3_app).

## 4) Checklist final para ejecutar en otro computador (AWS)
1. Clonar el repo y verificar que la carpeta AWS exista.
2. Configurar AWS CLI y validar con `aws sts get-caller-identity`.
3. Ejecutar todo el punto 1 (S3) y guardar capturas.
4. Crear RDS PostgreSQL y preparar `DATABASE_URL`.
5. Configurar `.env` con `AWS_REGION`, `S3_BUCKET` y `DATABASE_URL`.
6. Probar endpoints locales (POST/GET) y guardar capturas.
7. Crear EC2, clonar repo en la instancia, levantar la app y guardar capturas.
8. Configurar systemd para autoarranque y guardar captura del servicio activo.
9. Construir Docker local y validar funcionamiento.
10. Crear ECR, publicar imagen y guardar captura.
11. Crear Lambda con la imagen ECR, configurar variables, Function URL y capturas.
12. Subir evidencias al repo y hacer `git push` final.
