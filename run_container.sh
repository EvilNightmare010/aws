#!/bin/bash
# Usa bash como interprete del script.

docker build -t fastapi-test .  # Construye la imagen Docker local.

ENV_FILE=""  # Inicializa variable para cargar .env si existe.
if [[ -f .env ]]; then  # Verifica si el archivo .env existe.
	ENV_FILE="--env-file .env"  # Agrega opcion para variables de entorno.
fi  # Finaliza la condicion.

docker run $ENV_FILE -p 8000:8000 fastapi-test  # Ejecuta contenedor y expone puerto.