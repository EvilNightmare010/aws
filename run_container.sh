#!/bin/bash

# Construir la imagen Docker usando el Dockerfile del directorio actual
docker build -t fastapi-test .

# Ejecutar el contenedor y mapear el puerto 8000 del contenedor al puerto 8000 del host
ENV_FILE=""
if [[ -f .env ]]; then
	ENV_FILE="--env-file .env"
fi

docker run $ENV_FILE -p 8000:8000 fastapi-test
