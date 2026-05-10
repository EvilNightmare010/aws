# Imagen base ligera con Python.
FROM python:3.11-slim

# Define directorio de trabajo en el contenedor.
WORKDIR /app

# Copia el proyecto al contenedor.
COPY . /app

# Instala dependencias de Python.
RUN pip install -r requirements.txt

# Expone el puerto de la aplicacion.
EXPOSE 8000

# Comando de arranque.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]