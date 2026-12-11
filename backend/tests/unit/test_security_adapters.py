from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from vigiafogo.adapters.outbound.security.passwords import Argon2PasswordHasher
from vigiafogo.adapters.outbound.security.tokens import (
    JwtAccessTokenService,
    OpaqueRefreshTokenGenerator,
)
from vigiafogo.domain.errors import InvalidToken

SECRET = "segredo-de-teste-com-32-bytes-ou-mais"
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_argon2_roundtrip() -> None:
    hasher = Argon2PasswordHasher()
    password_hash = hasher.hash("senha-forte")

    assert password_hash.startswith("$argon2id$")
    assert hasher.verify(password_hash, "senha-forte")
    assert not hasher.verify(password_hash, "outra-senha")
    assert not hasher.verify("lixo", "senha-forte")


def test_jwt_roundtrip_and_expiry() -> None:
    service = JwtAccessTokenService(SECRET, timedelta(minutes=15))
    user_id = uuid4()
    token = service.issue(user_id, NOW)

    assert service.verify(token, NOW + timedelta(minutes=14)) == user_id
    with pytest.raises(InvalidToken):
        service.verify(token, NOW + timedelta(minutes=15))


def test_jwt_rejects_wrong_secret_and_garbage() -> None:
    token = JwtAccessTokenService(
        "segredo-a-com-pelo-menos-32-bytes!!", timedelta(minutes=15)
    ).issue(uuid4(), NOW)
    other = JwtAccessTokenService("segredo-b-com-pelo-menos-32-bytes!!", timedelta(minutes=15))

    with pytest.raises(InvalidToken):
        other.verify(token, NOW)
    with pytest.raises(InvalidToken):
        other.verify("nao-e-jwt", NOW)


def test_jwt_rejects_alg_none() -> None:
    forged = jwt.encode(
        {"sub": str(uuid4()), "iss": "vigiafogo", "type": "access", "exp": 9999999999},
        key=None,
        algorithm="none",
    )
    with pytest.raises(InvalidToken):
        JwtAccessTokenService(SECRET, timedelta(minutes=15)).verify(forged, NOW)


def test_refresh_tokens_are_random_and_hash_is_stable() -> None:
    generator = OpaqueRefreshTokenGenerator()
    a, b = generator.generate(), generator.generate()

    assert a != b
    assert generator.hash(a) == generator.hash(a)
    assert generator.hash(a) != a
