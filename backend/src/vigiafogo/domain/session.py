from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4


@dataclass
class RefreshToken:
    """Refresh token persistido (só o hash). Tokens rotacionados compartilham a mesma família;
    reutilizar um token já rotacionado indica roubo e revoga a família inteira."""

    id: UUID
    user_id: UUID
    family_id: UUID
    token_hash: str
    expires_at: datetime
    created_at: datetime
    revoked_at: datetime | None = None

    @classmethod
    def issue(
        cls,
        *,
        user_id: UUID,
        token_hash: str,
        now: datetime,
        expires_at: datetime,
        family_id: UUID | None = None,
    ) -> "RefreshToken":
        return cls(
            id=uuid4(),
            user_id=user_id,
            family_id=family_id or uuid4(),
            token_hash=token_hash,
            expires_at=expires_at,
            created_at=now,
        )

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None

    def is_expired(self, now: datetime) -> bool:
        return now >= self.expires_at

    def revoke(self, now: datetime) -> None:
        if self.revoked_at is None:
            self.revoked_at = now


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    access_expires_in: int  # segundos
