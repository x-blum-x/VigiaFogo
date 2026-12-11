from alembic import context

from vigiafogo.adapters.outbound.persistence import models  # noqa: F401  (registra as tabelas)
from vigiafogo.adapters.outbound.persistence.database import Base, make_engine
from vigiafogo.adapters.outbound.persistence.models import UTCDateTime
from vigiafogo.config.settings import get_settings

target_metadata = Base.metadata


def _database_url() -> str:
    # Permite que os testes passem a URL explicitamente; senão, usa as configurações da app.
    return context.config.get_main_option("sqlalchemy.url") or get_settings().database_url


def _render_item(type_: str, obj, autogen_context):
    # Tipos próprios viram tipos padrão nas migrações, para elas não dependerem do código da app.
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
        render_item=_render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = make_engine(_database_url())
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # batch mode permite ALTER TABLE no SQLite; no Postgres não muda nada.
            render_as_batch=True,
            render_item=_render_item,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
