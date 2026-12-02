"""Run-scoped MinIO BackendProtocol for the Research deep agent filesystem."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from deepagents.backends import CompositeBackend, StateBackend
from deepagents.backends.protocol import (
    BackendProtocol,
    EditResult,
    FileData,
    FileInfo,
    GlobResult,
    GrepResult,
    LsResult,
    ReadResult,
    WriteResult,
)
from deepagents.backends.utils import (
    _get_file_type,
    _glob_search_files,
    file_data_to_string,
    grep_matches_from_files,
    perform_string_replacement,
    slice_read_response,
    update_file_data,
)

ARTIFACTS_ROUTE = "/artifacts/"


class MinIOBackend(BackendProtocol):
    """Filesystem backend that stores text files in a MinIO/S3 bucket."""

    def __init__(
        self,
        *,
        bucket: str,
        prefix: str = "",
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        client: Any | None = None,
    ) -> None:
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        if client is not None:
            self._client = client
        else:
            if not endpoint_url or not access_key or not secret_key:
                raise ValueError(
                    "endpoint_url, access_key, and secret_key are required "
                    "when client is not injected"
                )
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
            self._client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self.bucket)

    def _key(self, path: str) -> str:
        relative = path.lstrip("/")
        if self.prefix:
            return f"{self.prefix}/{relative}" if relative else self.prefix
        return relative

    def _path(self, key: str) -> str:
        if self.prefix and key.startswith(self.prefix + "/"):
            key = key[len(self.prefix) + 1 :]
        elif self.prefix and key == self.prefix:
            key = ""
        return "/" + key if key else "/"

    def _exists(self, path: str) -> bool:
        try:
            self._client.head_object(Bucket=self.bucket, Key=self._key(path))
        except ClientError:
            return False
        return True

    def _get_text(self, path: str) -> FileData | None:
        try:
            response = self._client.get_object(
                Bucket=self.bucket,
                Key=self._key(path),
            )
        except ClientError:
            return None
        body = response["Body"].read().decode("utf-8")
        modified = response.get("LastModified")
        modified_at = modified.isoformat() if modified else ""
        return FileData(
            content=body,
            encoding="utf-8",
            created_at=modified_at,
            modified_at=modified_at,
        )

    def _put_text(self, path: str, content: str) -> None:
        self._client.put_object(
            Bucket=self.bucket,
            Key=self._key(path),
            Body=content.encode("utf-8"),
            ContentType="text/plain; charset=utf-8",
        )

    def _list_all_files(self) -> dict[str, Any]:
        files: dict[str, Any] = {}
        token: str | None = None
        list_prefix = f"{self.prefix}/" if self.prefix else ""
        while True:
            kwargs: dict[str, Any] = {"Bucket": self.bucket, "Prefix": list_prefix}
            if token:
                kwargs["ContinuationToken"] = token
            response = self._client.list_objects_v2(**kwargs)
            for obj in response.get("Contents") or []:
                key = obj["Key"]
                if key.endswith("/"):
                    continue
                path = self._path(key)
                text = self._get_text(path)
                if text is None:
                    continue
                files[path] = text
            if not response.get("IsTruncated"):
                break
            token = response.get("NextContinuationToken")
        return files

    def ls(self, path: str) -> LsResult:
        normalized = path if path.endswith("/") else path + "/"
        if normalized == "//":
            normalized = "/"
        key_prefix = self._key(normalized)
        if key_prefix and not key_prefix.endswith("/"):
            key_prefix += "/"

        try:
            response = self._client.list_objects_v2(
                Bucket=self.bucket,
                Prefix=key_prefix,
                Delimiter="/",
            )
        except ClientError as exc:
            return LsResult(error=str(exc))

        infos: list[FileInfo] = []
        for common in response.get("CommonPrefixes") or []:
            prefix = common["Prefix"]
            infos.append(
                FileInfo(
                    path=self._path(prefix.rstrip("/")) + "/",
                    is_dir=True,
                    size=0,
                    modified_at="",
                )
            )
        for obj in response.get("Contents") or []:
            key = obj["Key"]
            if key.endswith("/") or key == key_prefix:
                continue
            modified = obj.get("LastModified")
            infos.append(
                FileInfo(
                    path=self._path(key),
                    is_dir=False,
                    size=int(obj.get("Size") or 0),
                    modified_at=modified.isoformat() if modified else "",
                )
            )
        infos.sort(key=lambda x: x.get("path", ""))
        return LsResult(entries=infos)

    def read(
        self,
        file_path: str,
        offset: int = 0,
        limit: int = 2000,
    ) -> ReadResult:
        file_data = self._get_text(file_path)
        if file_data is None:
            return ReadResult(error=f"File '{file_path}' not found")

        if _get_file_type(file_path) != "text":
            return ReadResult(file_data=file_data)

        sliced = slice_read_response(file_data, offset, limit)
        if isinstance(sliced, ReadResult):
            return sliced
        sliced_fd = FileData(
            content=sliced,
            encoding=file_data.get("encoding", "utf-8"),
        )
        if "created_at" in file_data:
            sliced_fd["created_at"] = file_data["created_at"]
        if "modified_at" in file_data:
            sliced_fd["modified_at"] = file_data["modified_at"]
        return ReadResult(file_data=sliced_fd)

    def write(self, file_path: str, content: str) -> WriteResult:
        if self._exists(file_path):
            return WriteResult(
                error=(
                    f"Cannot write to {file_path} because it already exists. "
                    "Read and then make an edit, or write to a new path."
                )
            )
        self._put_text(file_path, content)
        return WriteResult(path=file_path)

    def edit(
        self,
        file_path: str,
        old_string: str,
        new_string: str,
        replace_all: bool = False,  # noqa: FBT001, FBT002
    ) -> EditResult:
        file_data = self._get_text(file_path)
        if file_data is None:
            return EditResult(error=f"Error: File '{file_path}' not found")

        content = file_data_to_string(file_data)
        result = perform_string_replacement(
            content, old_string, new_string, replace_all
        )
        if isinstance(result, str):
            return EditResult(error=result)

        new_content, occurrences = result
        updated = update_file_data(file_data, new_content)
        self._put_text(file_path, file_data_to_string(updated))
        return EditResult(path=file_path, occurrences=int(occurrences))

    def grep(
        self,
        pattern: str,
        path: str | None = None,
        glob: str | None = None,
    ) -> GrepResult:
        files = self._list_all_files()
        return grep_matches_from_files(
            files, pattern, path if path is not None else "/", glob
        )

    def glob(self, pattern: str, path: str | None = None) -> GlobResult:
        files = self._list_all_files()
        result = _glob_search_files(files, pattern, path)
        if result == "No files found":
            return GlobResult(matches=[])
        matches: list[FileInfo] = []
        for p in result.split("\n"):
            fd = files.get(p)
            raw = fd.get("content", "") if fd else ""
            size = len(raw) if isinstance(raw, str) else 0
            matches.append(
                FileInfo(
                    path=p,
                    is_dir=False,
                    size=size,
                    modified_at=fd.get("modified_at", "") if fd else "",
                )
            )
        return GlobResult(matches=matches)


def run_prefix(user_id: UUID | str, project_id: UUID | str, run_id: UUID | str) -> str:
    return f"users/{user_id}/projects/{project_id}/runs/{run_id}"


def build_research_filesystem_backend(
    *,
    user_id: UUID | str,
    project_id: UUID | str,
    run_id: UUID | str,
    bucket: str,
    endpoint_url: str | None = None,
    access_key: str | None = None,
    secret_key: str | None = None,
    client: Any | None = None,
) -> BackendProtocol:
    """CompositeBackend: StateBackend default + MinIO under ``/artifacts/``."""
    minio = MinIOBackend(
        bucket=bucket,
        prefix=run_prefix(user_id, project_id, run_id),
        endpoint_url=endpoint_url,
        access_key=access_key,
        secret_key=secret_key,
        client=client,
    )
    return CompositeBackend(
        default=StateBackend(),
        routes={ARTIFACTS_ROUTE: minio},
    )
