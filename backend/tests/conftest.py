import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from vigiafogo.adapters.outbound.persistence.database import Base, make_engine
from vigiafogo.config.container import build_container
from vigiafogo.config.default_plans import DEFAULT_PLANS
from vigiafogo.config.settings import Settings
from vigiafogo.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    # Usa o DATABASE_URL do ambiente (Postgres no Docker); fora dele, um SQLite temporário.
    database_url = os.environ.get("DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    return Settings(
        database_url=database_url,
        jwt_secret="test-secret-with-at-least-32-bytes!",
        environment="test",
    )


def alembic_config(database_url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


@pytest.fixture
def engine(settings: Settings) -> Iterator[Engine]:
    """Banco migrado até a última versão; as tabelas são esvaziadas ao fim de cada teste."""
    command.upgrade(alembic_config(settings.database_url), "head")

    engine = make_engine(settings.database_url)
    container = build_container(settings)
    container.seed_plans().execute(DEFAULT_PLANS)
    container.close()
    yield engine
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    engine.dispose()


@pytest.fixture
def client(settings: Settings, engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client
