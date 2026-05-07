#!/usr/bin/env python3
"""Demo de carga/descarga S3 con boto3 para el taller."""

import argparse
import hashlib
from pathlib import Path

import boto3
from botocore.exceptions import ClientError


def sha256sum(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_upload(s3, bucket: str, key: str, local_path: Path) -> None:
    head = s3.head_object(Bucket=bucket, Key=key)
    local_size = local_path.stat().st_size
    if head.get("ContentLength") != local_size:
        raise RuntimeError("Upload verification failed: size mismatch")


def verify_download(local_path: Path, original_path: Path) -> None:
    if not local_path.exists():
        raise RuntimeError("Download verification failed: file not found")
    if sha256sum(local_path) != sha256sum(original_path):
        raise RuntimeError("Download verification failed: checksum mismatch")


def run_single(bucket: str, local_file: Path, key: str, download_dir: Path) -> None:
    s3 = boto3.client("s3")
    download_dir.mkdir(parents=True, exist_ok=True)
    download_path = download_dir / local_file.name

    print(f"Subiendo: {local_file} -> s3://{bucket}/{key}")
    s3.upload_file(str(local_file), bucket, key)
    verify_upload(s3, bucket, key, local_file)
    print("OK: verificacion de carga")

    print(f"Descargando: s3://{bucket}/{key} -> {download_path}")
    s3.download_file(bucket, key, str(download_path))
    verify_download(download_path, local_file)
    print("OK: verificacion de descarga")


def run_multi(bucket: str, source_dir: Path, prefix: str, download_dir: Path) -> None:
    s3 = boto3.client("s3")
    download_dir.mkdir(parents=True, exist_ok=True)

    files = [p for p in sorted(source_dir.iterdir()) if p.is_file()]
    if not files:
        raise RuntimeError("No hay archivos para cargar en el directorio indicado")

    uploaded_keys = []
    for path in files:
        key = f"{prefix.rstrip('/')}/{path.name}" if prefix else path.name
        print(f"Subiendo: {path} -> s3://{bucket}/{key}")
        s3.upload_file(str(path), bucket, key)
        verify_upload(s3, bucket, key, path)
        uploaded_keys.append(key)
    print("OK: verificacion de carga multiple")

    for key in uploaded_keys:
        dest_path = download_dir / Path(key).name
        print(f"Descargando: s3://{bucket}/{key} -> {dest_path}")
        s3.download_file(bucket, key, str(dest_path))
        original = source_dir / Path(key).name
        verify_download(dest_path, original)
    print("OK: verificacion de descarga multiple")


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo S3 con boto3")
    subparsers = parser.add_subparsers(dest="command", required=True)

    single = subparsers.add_parser("single", help="Carga y descarga un archivo")
    single.add_argument("--bucket", required=True)
    single.add_argument("--file", required=True)
    single.add_argument("--key", required=True)
    single.add_argument("--download-dir", required=True)

    multi = subparsers.add_parser("multi", help="Carga y descarga multiples archivos")
    multi.add_argument("--bucket", required=True)
    multi.add_argument("--source-dir", required=True)
    multi.add_argument("--prefix", required=True)
    multi.add_argument("--download-dir", required=True)

    args = parser.parse_args()

    try:
        if args.command == "single":
            run_single(
                bucket=args.bucket,
                local_file=Path(args.file),
                key=args.key,
                download_dir=Path(args.download_dir),
            )
        elif args.command == "multi":
            run_multi(
                bucket=args.bucket,
                source_dir=Path(args.source_dir),
                prefix=args.prefix,
                download_dir=Path(args.download_dir),
            )
    except ClientError as exc:
        raise SystemExit(f"AWS error: {exc}")


if __name__ == "__main__":
    main()
