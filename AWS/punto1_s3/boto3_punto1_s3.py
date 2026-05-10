#!/usr/bin/env python3
"""Demo de carga/descarga S3 con boto3 para el taller."""  # Docstring del script.

import argparse  # Parseo de argumentos por CLI.
import hashlib  # Funciones de hash.
from pathlib import Path  # Manejo de rutas.

import boto3  # SDK de AWS.
from botocore.exceptions import ClientError  # Errores de AWS.


def sha256sum(path: Path) -> str:  # Calcula hash SHA256 de un archivo.
    h = hashlib.sha256()  # Inicializa el hash.
    with path.open("rb") as f:  # Abre el archivo en binario.
        for chunk in iter(lambda: f.read(8192), b""):  # Lee en bloques.
            h.update(chunk)  # Actualiza el hash.
    return h.hexdigest()  # Retorna el hash final.


def verify_upload(s3, bucket: str, key: str, local_path: Path) -> None:  # Verifica subida.
    head = s3.head_object(Bucket=bucket, Key=key)  # Obtiene metadatos del objeto.
    local_size = local_path.stat().st_size  # Tamano local en bytes.
    if head.get("ContentLength") != local_size:  # Compara tamanos.
        raise RuntimeError("Upload verification failed: size mismatch")  # Error si difiere.


def verify_download(local_path: Path, original_path: Path) -> None:  # Verifica descarga.
    if not local_path.exists():  # Comprueba existencia.
        raise RuntimeError("Download verification failed: file not found")  # Error si falta.
    if sha256sum(local_path) != sha256sum(original_path):  # Compara hashes.
        raise RuntimeError("Download verification failed: checksum mismatch")  # Error si difiere.


def run_single(bucket: str, local_file: Path, key: str, download_dir: Path) -> None:  # Flujo simple.
    s3 = boto3.client("s3")  # Cliente S3.
    download_dir.mkdir(parents=True, exist_ok=True)  # Crea carpeta de descarga.
    download_path = download_dir / local_file.name  # Ruta destino.

    print(f"Subiendo: {local_file} -> s3://{bucket}/{key}")  # Muestra accion.
    s3.upload_file(str(local_file), bucket, key)  # Sube el archivo.
    verify_upload(s3, bucket, key, local_file)  # Verifica la subida.
    print("OK: verificacion de carga")  # Confirma subida.

    print(f"Descargando: s3://{bucket}/{key} -> {download_path}")  # Muestra accion.
    s3.download_file(bucket, key, str(download_path))  # Descarga el archivo.
    verify_download(download_path, local_file)  # Verifica la descarga.
    print("OK: verificacion de descarga")  # Confirma descarga.


def run_multi(bucket: str, source_dir: Path, prefix: str, download_dir: Path) -> None:  # Flujo multiple.
    s3 = boto3.client("s3")  # Cliente S3.
    download_dir.mkdir(parents=True, exist_ok=True)  # Crea carpeta de descarga.

    files = [p for p in sorted(source_dir.iterdir()) if p.is_file()]  # Lista archivos.
    if not files:  # Verifica que haya archivos.
        raise RuntimeError("No hay archivos para cargar en el directorio indicado")  # Error si vacio.

    uploaded_keys = []  # Guarda claves subidas.
    for path in files:  # Recorre archivos.
        key = f"{prefix.rstrip('/')}/{path.name}" if prefix else path.name  # Define clave S3.
        print(f"Subiendo: {path} -> s3://{bucket}/{key}")  # Muestra accion.
        s3.upload_file(str(path), bucket, key)  # Sube el archivo.
        verify_upload(s3, bucket, key, path)  # Verifica la subida.
        uploaded_keys.append(key)  # Guarda la clave.
    print("OK: verificacion de carga multiple")  # Confirma carga multiple.

    for key in uploaded_keys:  # Recorre claves subidas.
        dest_path = download_dir / Path(key).name  # Ruta destino local.
        print(f"Descargando: s3://{bucket}/{key} -> {dest_path}")  # Muestra accion.
        s3.download_file(bucket, key, str(dest_path))  # Descarga archivo.
        original = source_dir / Path(key).name  # Ruta original.
        verify_download(dest_path, original)  # Verifica descarga.
    print("OK: verificacion de descarga multiple")  # Confirma descarga multiple.


def main() -> None:  # Entrada principal.
    parser = argparse.ArgumentParser(description="Demo S3 con boto3")  # Parser CLI.
    subparsers = parser.add_subparsers(dest="command", required=True)  # Subcomandos.

    single = subparsers.add_parser("single", help="Carga y descarga un archivo")  # Comando single.
    single.add_argument("--bucket", required=True)  # Bucket requerido.
    single.add_argument("--file", required=True)  # Archivo local requerido.
    single.add_argument("--key", required=True)  # Clave S3 requerida.
    single.add_argument("--download-dir", required=True)  # Carpeta destino.

    multi = subparsers.add_parser("multi", help="Carga y descarga multiples archivos")  # Comando multi.
    multi.add_argument("--bucket", required=True)  # Bucket requerido.
    multi.add_argument("--source-dir", required=True)  # Carpeta fuente.
    multi.add_argument("--prefix", required=True)  # Prefijo S3.
    multi.add_argument("--download-dir", required=True)  # Carpeta destino.

    args = parser.parse_args()  # Lee argumentos.

    try:  # Manejo general de errores.
        if args.command == "single":  # Si comando single.
            run_single(  # Ejecuta flujo simple.
                bucket=args.bucket,  # Bucket recibido.
                local_file=Path(args.file),  # Convierte ruta.
                key=args.key,  # Clave S3.
                download_dir=Path(args.download_dir),  # Carpeta destino.
            )  # Cierra llamada.
        elif args.command == "multi":  # Si comando multi.
            run_multi(  # Ejecuta flujo multiple.
                bucket=args.bucket,  # Bucket recibido.
                source_dir=Path(args.source_dir),  # Carpeta fuente.
                prefix=args.prefix,  # Prefijo S3.
                download_dir=Path(args.download_dir),  # Carpeta destino.
            )  # Cierra llamada.
    except ClientError as exc:  # Errores AWS.
        raise SystemExit(f"AWS error: {exc}")  # Sale con mensaje claro.


if __name__ == "__main__":  # Punto de entrada del script.
    main()  # Ejecuta main.