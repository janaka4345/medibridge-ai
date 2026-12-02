import os

import pytest

os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://test:test@localhost:5432/test"
)


@pytest.fixture(autouse=True)
def _skip_startup_db_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.main.ensure_dev_user", lambda _db: None)
