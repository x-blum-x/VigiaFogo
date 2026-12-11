"""Migrações: reversíveis e em sincronia com os models (roda em SQLite e Postgres)."""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect

from tests.conftest import alembic_config
from vigiafogo.adapters.outbound.persistence.database import Base
from vigiafogo.config.settings import Settings


def test_models_match_migrations(engine: Engine) -> None:
    """Falha se alguém mudou um model e esqueceu de gerar a migração."""
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        diff = compare_metadata(context, Base.metadata)
    assert diff == [], f"Models e migrações divergem; gere uma migração: {diff}"


def test_downgrade_to_base_and_upgrade_again(settings: Settings, engine: Engine) -> None:
    config = alembic_config(settings.database_url)
    expected = set(Base.metadata.tables)

    command.downgrade(config, "base")
    remaining = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert remaining.isdisjoint(expected), remaining

    command.upgrade(config, "head")
    assert expected <= set(inspect(engine).get_table_names())
