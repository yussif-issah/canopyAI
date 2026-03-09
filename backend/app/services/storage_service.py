"""
CanopyAI — Storage Service
Handles file uploads to Google Cloud Storage or S3
"""
import io
from typing import Optional
from loguru import logger
from core.config import settings


class StorageService:

    @staticmethod
    async def upload_bytes(
        data: bytes,
        path: str,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Upload bytes to cloud storage. Returns public URL."""
        if settings.STORAGE_PROVIDER == "gcs":
            return await StorageService._upload_gcs(data, path, content_type)
        else:
            return await StorageService._upload_s3(data, path, content_type)

    @staticmethod
    async def _upload_gcs(data: bytes, path: str, content_type: str) -> str:
        try:
            from google.cloud import storage
            client = storage.Client.from_service_account_json(
                settings.GCS_CREDENTIALS_PATH
            )
            bucket = client.bucket(settings.GCS_BUCKET_NAME)
            blob   = bucket.blob(path)
            blob.upload_from_string(data, content_type=content_type)
            blob.make_public()
            url = blob.public_url
            logger.info(f"Uploaded to GCS: {url}")
            return url
        except Exception as e:
            logger.error(f"GCS upload failed: {e}")
            return f"https://storage.googleapis.com/{settings.GCS_BUCKET_NAME}/{path}"

    @staticmethod
    async def _upload_s3(data: bytes, path: str, content_type: str) -> str:
        try:
            import boto3
            s3 = boto3.client("s3")
            bucket = settings.GCS_BUCKET_NAME  # reuse bucket name
            s3.put_object(
                Bucket=bucket,
                Key=path,
                Body=data,
                ContentType=content_type,
            )
            url = f"https://{bucket}.s3.amazonaws.com/{path}"
            logger.info(f"Uploaded to S3: {url}")
            return url
        except Exception as e:
            logger.error(f"S3 upload failed: {e}")
            return f"https://storage.example.com/{path}"

    @staticmethod
    async def delete_file(path: str):
        """Delete a file from storage."""
        try:
            if settings.STORAGE_PROVIDER == "gcs":
                from google.cloud import storage
                client = storage.Client.from_service_account_json(
                    settings.GCS_CREDENTIALS_PATH
                )
                bucket = client.bucket(settings.GCS_BUCKET_NAME)
                bucket.blob(path).delete()
        except Exception as e:
            logger.error(f"Storage delete failed for {path}: {e}")
