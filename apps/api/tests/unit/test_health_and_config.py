import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.shared.config import Settings, get_settings
from app.shared.health import get_database_checker, get_redis_checker


@pytest.mark.unit
async def test_healthz_returns_ok_without_external_dependencies() -> None:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "x-request-id" in response.headers


@pytest.mark.unit
async def test_readyz_returns_200_when_database_and_redis_are_healthy() -> None:
    app = create_app()

    async def ok_check() -> bool:
        return True

    app.dependency_overrides[get_database_checker] = lambda: ok_check
    app.dependency_overrides[get_redis_checker] = lambda: ok_check

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "redis": "ok"},
    }


@pytest.mark.unit
async def test_readyz_returns_503_when_database_or_redis_is_unavailable() -> None:
    app = create_app()

    async def ok_check() -> bool:
        return True

    async def fail_check() -> bool:
        return False

    app.dependency_overrides[get_database_checker] = lambda: ok_check
    app.dependency_overrides[get_redis_checker] = lambda: fail_check

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/readyz")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "ok", "redis": "error"},
    }


@pytest.mark.unit
async def test_api_config_returns_pattern_b_runtime_config() -> None:
    app = create_app()
    test_settings = Settings(
        app_env="test",
        clerk_publishable_key="pk_test_example",
        dev_allow_draft=True,
        feature_discovery=True,
        feature_manual_directory=True,
    )
    app.dependency_overrides[get_settings] = lambda: test_settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/config")

    assert response.status_code == 200
    assert response.json() == {
        "appEnv": "test",
        "clerkPublishableKey": "pk_test_example",
        "features": {
            "discovery": True,
            "manualDirectory": True,
            "devAllowDraft": True,
        },
    }
