from fastapi.testclient import TestClient

from vigiafogo.config.settings import Settings
from vigiafogo.main import create_app


def test_health_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_degraded_when_database_unreachable() -> None:
    settings = Settings(
        database_url="postgresql+psycopg://x:x@127.0.0.1:1/x?connect_timeout=1",
        environment="test",
    )
    with TestClient(create_app(settings)) as client:
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}


def test_cors_allows_browser_app(client: TestClient) -> None:
    response = client.options(
        "/plans",
        headers={"Origin": "http://localhost:8081", "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] in {"*", "http://localhost:8081"}


def test_cors_wildcard_is_ignored_in_production() -> None:
    settings = Settings(
        database_url="sqlite://",
        environment="production",
        jwt_secret="x" * 40,
        camera_credentials_key="k",
        cors_origins="*",
    )
    app = create_app(settings)
    assert not any(m.cls.__name__ == "CORSMiddleware" for m in app.user_middleware)
