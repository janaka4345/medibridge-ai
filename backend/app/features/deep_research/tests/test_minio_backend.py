"""MinIO BackendProtocol seam: path↔key prefix, write/read/ls without live MinIO."""

from uuid import uuid4

from app.features.deep_research.storage.minio_backend import (
    MinIOBackend,
    build_research_filesystem_backend,
)


class FakeS3Client:
    """Minimal boto3 S3 client stand-in for BackendProtocol unit tests."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.buckets: set[str] = set()

    def head_bucket(self, *, Bucket: str) -> dict:
        if Bucket not in self.buckets:
            from botocore.exceptions import ClientError

            raise ClientError(
                {"Error": {"Code": "404", "Message": "Not Found"}},
                "HeadBucket",
            )
        return {}

    def create_bucket(self, *, Bucket: str) -> dict:
        self.buckets.add(Bucket)
        return {}

    def head_object(self, *, Bucket: str, Key: str) -> dict:
        if Key not in self.objects:
            from botocore.exceptions import ClientError

            raise ClientError(
                {"Error": {"Code": "404", "Message": "Not Found"}},
                "HeadObject",
            )
        return {"ContentLength": len(self.objects[Key])}

    def get_object(self, *, Bucket: str, Key: str) -> dict:
        if Key not in self.objects:
            from botocore.exceptions import ClientError

            raise ClientError(
                {"Error": {"Code": "404", "Message": "Not Found"}},
                "GetObject",
            )

        class _Body:
            def __init__(self, data: bytes) -> None:
                self._data = data

            def read(self) -> bytes:
                return self._data

        return {"Body": _Body(self.objects[Key]), "LastModified": None}

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
        ContentType: str | None = None,
    ) -> dict:
        self.buckets.add(Bucket)
        data = Body if isinstance(Body, bytes) else Body.encode("utf-8")
        self.objects[Key] = data
        return {}

    def list_objects_v2(
        self,
        *,
        Bucket: str,
        Prefix: str = "",
        Delimiter: str | None = None,
        ContinuationToken: str | None = None,
    ) -> dict:
        keys = [k for k in self.objects if k.startswith(Prefix)]
        if Delimiter:
            contents = []
            common: set[str] = set()
            for key in keys:
                rest = key[len(Prefix) :]
                if Delimiter in rest:
                    common.add(Prefix + rest.split(Delimiter, 1)[0] + Delimiter)
                elif key != Prefix:
                    contents.append({"Key": key, "Size": len(self.objects[key])})
            return {
                "Contents": contents,
                "CommonPrefixes": [{"Prefix": p} for p in sorted(common)],
                "IsTruncated": False,
            }
        return {
            "Contents": [
                {"Key": k, "Size": len(self.objects[k])} for k in keys if not k.endswith("/")
            ],
            "IsTruncated": False,
        }


def test_minio_backend_maps_path_under_run_prefix() -> None:
    client = FakeS3Client()
    client.buckets.add("research-documents")
    user_id, project_id, run_id = uuid4(), uuid4(), uuid4()
    prefix = f"users/{user_id}/projects/{project_id}/runs/{run_id}"
    backend = MinIOBackend(
        bucket="research-documents",
        client=client,
        prefix=prefix,
    )

    written = backend.write("/notes/draft.md", "hello research")
    assert written.error is None
    assert written.path == "/notes/draft.md"
    assert f"{prefix}/notes/draft.md" in client.objects

    read = backend.read("/notes/draft.md")
    assert read.error is None
    assert read.file_data is not None
    content = read.file_data["content"]
    assert "hello research" in (content if isinstance(content, str) else "")


def test_minio_backend_write_is_create_only() -> None:
    client = FakeS3Client()
    client.buckets.add("b")
    backend = MinIOBackend(bucket="b", client=client, prefix="runs/1")
    backend.write("/a.txt", "one")
    again = backend.write("/a.txt", "two")
    assert again.error is not None
    assert "already exists" in again.error.lower()


def test_minio_backend_ls_lists_agent_visible_paths() -> None:
    client = FakeS3Client()
    client.buckets.add("b")
    backend = MinIOBackend(bucket="b", client=client, prefix="runs/1")
    backend.write("/artifacts/final.md", "report")
    backend.write("/scratch/todo.md", "todo")

    listed = backend.ls("/")
    assert listed.error is None
    paths = {e["path"] for e in (listed.entries or [])}
    assert any(p.endswith("artifacts/") or p == "/artifacts/" for p in paths) or any(
        "artifacts" in p for p in paths
    )


def test_build_research_filesystem_backend_uses_composite_with_prefix() -> None:
    client = FakeS3Client()
    client.buckets.add("research-documents")
    user_id, project_id, run_id = uuid4(), uuid4(), uuid4()
    backend = build_research_filesystem_backend(
        user_id=user_id,
        project_id=project_id,
        run_id=run_id,
        bucket="research-documents",
        client=client,
    )
    # CompositeBackend strips /artifacts/ route; object lands under run prefix.
    result = backend.write("/artifacts/note.md", "durable")
    assert result.error is None
    prefix = f"users/{user_id}/projects/{project_id}/runs/{run_id}"
    assert any(k.startswith(prefix) and k.endswith("note.md") for k in client.objects)
