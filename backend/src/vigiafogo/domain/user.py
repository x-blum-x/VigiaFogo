from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from vigiafogo.domain.errors import ValidationError, WeakPassword

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


class UserStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


def normalize_email(email: str) -> str:
    normalized = email.strip().lower()
    if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
        raise ValidationError("E-mail inválido.")
    return normalized


def validate_password(password: str) -> None:
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise WeakPassword(
            f"A senha deve ter entre {MIN_PASSWORD_LENGTH} e {MAX_PASSWORD_LENGTH} caracteres."
        )


@dataclass
class User:
    id: UUID
    email: str
    name: str
    password_hash: str
    status: UserStatus
    created_at: datetime
    is_admin: bool = False

    @classmethod
    def create(cls, *, email: str, name: str, password_hash: str, now: datetime) -> "User":
        name = name.strip()
        if not name:
            raise ValidationError("O nome é obrigatório.")
        return cls(
            id=uuid4(),
            email=normalize_email(email),
            name=name,
            password_hash=password_hash,
            status=UserStatus.ACTIVE,
            created_at=now,
        )

    @property
    def is_active(self) -> bool:
        return self.status is UserStatus.ACTIVE
