"""Sample agent: FilesystemMiddleware backed by MinIO (boto3).

Uses the built-in filesystem tools (ls, read_file, write_file, edit_file,
glob, grep). Storage is a MinIO bucket via a custom BackendProtocol.

Requires MinIO running (see database/docker-compose-pgvector-latest.yml).

Run from backend/:
  uv run python scripts/file_create_agent.py
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from langchain.agents import create_agent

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
from deepagents.middleware import FilesystemMiddleware

_backend_root = Path(__file__).resolve().parents[1]
load_dotenv(_backend_root / ".env.local")


def _configure_langsmith() -> bool:
    """Enable LangSmith tracing from env (LANGSMITH_* in .env.local)."""
    tracing = os.getenv("LANGSMITH_TRACING", "").lower() in {"1", "true", "yes"}
    api_key = os.getenv("LANGSMITH_API_KEY", "").strip()
    if not tracing or not api_key:
        return False

    project = os.getenv("LANGSMITH_PROJECT", "deep-agent-chat").strip().strip("\"'")
    endpoint = os.getenv("LANGSMITH_ENDPOINT", "").strip()

    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = api_key
    os.environ["LANGSMITH_PROJECT"] = project
    if endpoint:
        os.environ["LANGSMITH_ENDPOINT"] = endpoint
    return True


LANGSMITH_ENABLED = _configure_langsmith()

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ROOT_USER", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "agent-files-new")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


class MinIOBackend(BackendProtocol):
    """Filesystem backend that stores text files in a MinIO/S3 bucket."""

    def __init__(
        self,
        *,
        bucket: str,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        prefix: str = "",
    ) -> None:
        self.bucket = bucket
        self.prefix = prefix.strip("/")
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
        """Map virtual absolute path -> object key."""
        relative = path.lstrip("/")
        if self.prefix:
            return f"{self.prefix}/{relative}" if relative else self.prefix
        return relative

    def _path(self, key: str) -> str:
        """Map object key -> virtual absolute path."""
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
        """Load all objects as a path -> FileData map for glob/grep."""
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
                modified = obj.get("LastModified")
                modified_at = modified.isoformat() if modified else ""
                # Content loaded lazily for listing metadata; grep needs body.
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


minio_backend = MinIOBackend(
    bucket=MINIO_BUCKET,
    endpoint_url=MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
)

agent = create_agent(
    model=f"openai:{OPENAI_MODEL}",
    system_prompt=(
        "You are a helpful assistant with a MinIO-backed filesystem. "
        "Use ls, read_file, write_file, edit_file, glob, and grep. "
        "Paths are absolute (e.g. /notes/hello.txt). Keep replies short."
    ),
    middleware=[FilesystemMiddleware(backend=minio_backend)],
)


if __name__ == "__main__":
    if LANGSMITH_ENABLED:
        print(
            "LangSmith tracing on → "
            f"project={os.environ.get('LANGSMITH_PROJECT')!r} "
            f"endpoint={os.environ.get('LANGSMITH_ENDPOINT', 'default')}"
        )
    else:
        print(
            "LangSmith tracing off (set LANGSMITH_TRACING=true and LANGSMITH_API_KEY)"
        )

    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Write 'hello from janaka br' to hello.txt, "
                        "then read it back and tell me what it says."
                    ),
                }
            ]
        }
    )
    print(result["messages"][-1].content)
