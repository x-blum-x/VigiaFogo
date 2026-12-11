import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt

from vigiafogo.domain.errors import InvalidToken

ALGORITHM = "HS256"
ISSUER = "vigiafogo"


class JwtAccessTokenService:
    def __init__(self, secret: str, ttl: timedelta) -> None:
        self._secret = secret
        self._ttl = ttl

    @property
    def ttl_seconds(self) -> int:
        return int(self._ttl.total_seconds())

    def issue(self, user_id: UUID, now: datetime) -> str:
        payload = {
            "sub": str(user_id),
            "iss": ISSUER,
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int((now + self._ttl).timestamp()),
            "jti": uuid4().hex,
        }
        return jwt.encode(payload, self._secret, algorithm=ALGORITHM)

    def verify(self, token: str, now: datetime) -> UUID:
        try:
            # Validamos "exp" manualmente com o relógio injetado (testável).
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[ALGORITHM],
                issuer=ISSUER,
                options={"verify_exp": False, "require": ["sub", "exp", "iss", "type"]},
            )
            if payload["type"] != "access":
                raise InvalidToken()
            if now >= datetime.fromtimestamp(payload["exp"], tz=UTC):
                raise InvalidToken()
            return UUID(payload["sub"])
        except (jwt.PyJWTError, ValueError, KeyError) as exc:
            raise InvalidToken() from exc


class OpaqueRefreshTokenGenerator:
    """Refresh tokens são strings aleatórias; no banco fica só o SHA-256.

    Como o token tem 256 bits de entropia, um hash rápido é suficiente (não precisa argon2)."""

    def generate(self) -> str:
        return secrets.token_urlsafe(32)

    def hash(self, token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)
