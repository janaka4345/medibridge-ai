import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.main import create_app
from app.shared.db.session import get_async_engine


@pytest.mark.integration
async def test_healthz_returns_ok_in_integration_environment() -> None:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.integration
async def test_readyz_connects_to_real_postgres_and_redis() -> None:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "redis": "ok"},
    }


@pytest.mark.integration
async def test_baseline_migration_enables_extensions_and_ingestion_schema() -> None:
    engine = get_async_engine()
    async with engine.connect() as conn:
        ext_rows = await conn.execute(
            text(
                "SELECT extname FROM pg_extension WHERE extname IN ('postgis', 'pg_trgm', 'vector')"
            )
        )
        extensions = {row[0] for row in ext_rows.fetchall()}

        schema_row = await conn.execute(
            text(
                "SELECT schema_name FROM information_schema.schemata "
                "WHERE schema_name = 'ingestion'"
            )
        )
        has_ingestion = schema_row.scalar_one_or_none() == "ingestion"

    assert extensions == {"postgis", "pg_trgm", "vector"}
    assert has_ingestion is True
