"""Object storage for research Document bytes (MinIO in prod; memory in tests)."""

from typing import Protocol


class ObjectStore(Protocol):
    def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None: ...

    def get_bytes(self, key: str) -> bytes | None: ...


class MemoryObjectStore:
    def __init__(self) -> None:
        self._objects: dict[str, tuple[bytes, str]] = {}

    def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        self._objects[key] = (data, content_type)

    def get_bytes(self, key: str) -> bytes | None:
        item = self._objects.get(key)
        return item[0] if item is not None else None

    def keys(self) -> list[str]:
        return list(self._objects.keys())


class MinioObjectStore:
    """boto3 S3-compatible client pointed at MinIO."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        bucket: str,
    ) -> None:
        import boto3
        from botocore.client import Config
        from botocore.exceptions import ClientError

        self._bucket = bucket
        self._ClientError = ClientError
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name="us-east-1",
            config=Config(signature_version="s3v4"),
        )
        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except self._ClientError:
            self._client.create_bucket(Bucket=self._bucket)

    def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        self._client.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )

    def get_bytes(self, key: str) -> bytes | None:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
        except self._ClientError:
            return None
        return response["Body"].read()


def build_object_store_from_settings() -> MinioObjectStore:
    from app.shared.config import get_settings

    settings = get_settings()
    return MinioObjectStore(
        endpoint_url=settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        bucket=settings.minio_bucket,
    )
