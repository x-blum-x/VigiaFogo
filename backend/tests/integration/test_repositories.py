"""Repositórios SQLAlchemy contra o banco real (SQLite local ou Postgres no Docker)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import Engine

from vigiafogo.adapters.outbound.persistence.database import make_session_factory
from vigiafogo.adapters.outbound.persistence.repositories import SqlAlchemyUnitOfWork
from vigiafogo.domain.errors import ConflictError
from vigiafogo.domain.session import RefreshToken
from vigiafogo.domain.user import User

NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)


@pytest.fixture
def uow(engine: Engine) -> SqlAlchemyUnitOfWork:
    return SqlAlchemyUnitOfWork(make_session_factory(engine))


def _user(email: str = "ana@fazenda.com") -> User:
    return User.create(email=email, name="Ana", password_hash="h", now=NOW)


def test_user_roundtrip_keeps_utc(uow: SqlAlchemyUnitOfWork) -> None:
    user = _user()
    with uow:
        uow.users.add(user)
        uow.commit()

    with uow:
        loaded = uow.users.get_by_email("ana@fazenda.com")

    assert loaded == user
    assert loaded.created_at.tzinfo is not None


def test_without_commit_changes_are_discarded(uow: SqlAlchemyUnitOfWork) -> None:
    with uow:
        uow.users.add(_user())

    with uow:
        assert uow.users.get_by_email("ana@fazenda.com") is None


def test_unique_email_raises_conflict(uow: SqlAlchemyUnitOfWork) -> None:
    with uow:
        uow.users.add(_user())
        uow.commit()

    with uow, pytest.raises(ConflictError):
        uow.users.add(_user())
        uow.commit()


def test_refresh_token_requires_existing_user(uow: SqlAlchemyUnitOfWork) -> None:
    """Chaves estrangeiras ativas também no SQLite."""
    token = RefreshToken.issue(
        user_id=uuid4(), token_hash="x" * 64, now=NOW, expires_at=NOW + timedelta(days=1)
    )
    with uow, pytest.raises(ConflictError):
        uow.refresh_tokens.add(token)
        uow.commit()


def test_revoke_family_only_touches_that_family(uow: SqlAlchemyUnitOfWork) -> None:
    user = _user()
    family = uuid4()
    expires = NOW + timedelta(days=1)
    same_a = RefreshToken.issue(
        user_id=user.id, token_hash="a" * 64, now=NOW, expires_at=expires, family_id=family
    )
    same_b = RefreshToken.issue(
        user_id=user.id, token_hash="b" * 64, now=NOW, expires_at=expires, family_id=family
    )
    other = RefreshToken.issue(user_id=user.id, token_hash="c" * 64, now=NOW, expires_at=expires)
    with uow:
        uow.users.add(user)
        uow.commit()
        for token in (same_a, same_b, other):
            uow.refresh_tokens.add(token)
        uow.commit()

    with uow:
        uow.refresh_tokens.revoke_family(family, NOW)
        uow.commit()

    with uow:
        assert uow.refresh_tokens.get_by_hash("a" * 64).revoked_at == NOW
        assert uow.refresh_tokens.get_by_hash("b" * 64).is_revoked
        assert not uow.refresh_tokens.get_by_hash("c" * 64).is_revoked
