from datetime import UTC, datetime
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.errors import InsufficientPrivilege
from sqlalchemy import text

from app.shared.config import get_settings
from app.shared.db.session import get_async_sessionmaker


def _crawler_writer_dsn() -> str:
    """Derive crawler_writer DSN on the same host/port/db as DATABASE_URL."""
    base_url = get_settings().database_url
    normalized = base_url.replace("postgresql+psycopg://", "postgresql://", 1)
    # Replace credentials with crawler_writer:crawler_password
    scheme, rest = normalized.split("://", 1)
    _, host_and_db = rest.split("@", 1)
    return f"{scheme}://crawler_writer:crawler_password@{host_and_db}"


@pytest.mark.integration
async def test_crawler_writer_db_privilege_isolation() -> None:
    """Prove crawler_writer writes staging tables and fails with InsufficientPrivilege elsewhere."""
    session_factory = get_async_sessionmaker()
    source_id = uuid4()
    run_id = uuid4()
    code = f"priv-test-{source_id.hex[:8]}"

    # Seed one DataSource and CrawlRun as app_user
    async with session_factory() as session:
        await session.execute(
            text(
                """
                INSERT INTO ingestion.data_sources (
                    id, code, name, spider_name, entity_type, base_url,
                    legal_clearance_status, is_enabled, robots_obey, crawl_delay_sec, crawl_mode
                )
                VALUES (
                    :id, :code, 'Privilege Test Hospital', 'durdans', 'doctor_profile',
                    'https://example.org', 'approved', true, false, 2.0, 'fixture'
                )
                """
            ),
            {"id": source_id, "code": code},
        )
        await session.execute(
            text(
                """
                INSERT INTO ingestion.crawl_runs (id, source_id, status, crawl_mode)
                VALUES (:id, :source_id, 'queued', 'fixture')
                """
            ),
            {"id": run_id, "source_id": source_id},
        )
        await session.commit()

    dsn = _crawler_writer_dsn()

    try:
        # Allowed: SELECT data_sources, UPDATE crawl_runs, INSERT/UPDATE staged_items
        with psycopg.connect(dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT code, legal_clearance_status FROM ingestion.data_sources WHERE id = %s",
                    (source_id,),
                )
                row = cur.fetchone()
                assert row == (code, "approved")

                cur.execute(
                    "UPDATE ingestion.crawl_runs SET status = 'running', "
                    "items_scraped = 1 WHERE id = %s",
                    (run_id,),
                )
                cur.execute(
                    """
                    INSERT INTO ingestion.staged_items (
                        id, crawl_run_id, source_id, entity_type, external_source_key,
                        source_url, raw_hash, payload, ingest_status, scraped_at
                    )
                    VALUES (
                        %s, %s, %s, 'doctor_profile', 'dr-test', 'https://example.org/dr-test',
                        %s, '{}'::jsonb, 'raw_ingested', %s
                    )
                    """,
                    (uuid4(), run_id, source_id, "a" * 64, datetime.now(UTC)),
                )
            conn.commit()

        # Forbidden: catalog.*, identity.*, safety.*, staged_changes, and mutating data_sources
        forbidden_statements = [
            "SELECT id FROM doctors LIMIT 1",
            (
                "INSERT INTO hospitals (id, name_i18n) "
                "VALUES ('00000000-0000-0000-0000-000000000001', '{}'::jsonb)"
            ),
            "SELECT id FROM catalog_revisions LIMIT 1",
            "SELECT id FROM users LIMIT 1",
            "SELECT id FROM clinical_rulesets LIMIT 1",
            "SELECT id FROM ingestion.staged_changes LIMIT 1",
            f"UPDATE ingestion.data_sources SET is_enabled = false WHERE id = '{source_id}'",
        ]

        for stmt in forbidden_statements:
            with psycopg.connect(dsn) as conn, conn.cursor() as cur:
                with pytest.raises(InsufficientPrivilege):
                    cur.execute(sql.SQL(stmt))  # type: ignore[arg-type]
                conn.rollback()
    finally:
        async with session_factory() as session:
            await session.execute(
                text("DELETE FROM ingestion.data_sources WHERE id = :id"),
                {"id": source_id},
            )
            await session.commit()
