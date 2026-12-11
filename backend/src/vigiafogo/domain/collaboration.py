from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from vigiafogo.domain.errors import ValidationError
from vigiafogo.domain.user import normalize_email


class AccessLevel(StrEnum):
    """Nível de acesso de quem pergunta a uma fazenda."""

    OWNER = "owner"  # titular: tudo
    FULL = "full"  # colaborador com acesso à fazenda: vê todas as câmeras dela
    PARTIAL = "partial"  # colaborador com acesso só a algumas câmeras da fazenda


class InvitationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REVOKED = "revoked"


@dataclass
class Invitation:
    """Convite do titular para alguém virar colaborador.

    O token só existe em texto aberto no momento da criação (vai para o convidado);
    no banco fica o hash. Os acessos listados são concedidos no aceite."""

    id: UUID
    owner_id: UUID
    email: str
    token_hash: str
    status: InvitationStatus
    expires_at: datetime
    created_at: datetime
    farm_ids: list[UUID] = field(default_factory=list)
    camera_ids: list[UUID] = field(default_factory=list)
    accepted_at: datetime | None = None
    accepted_by: UUID | None = None

    @classmethod
    def create(
        cls,
        *,
        owner_id: UUID,
        email: str,
        token_hash: str,
        now: datetime,
        expires_at: datetime,
        farm_ids: list[UUID] | None = None,
        camera_ids: list[UUID] | None = None,
    ) -> "Invitation":
        return cls(
            id=uuid4(),
            owner_id=owner_id,
            email=normalize_email(email),
            token_hash=token_hash,
            status=InvitationStatus.PENDING,
            expires_at=expires_at,
            created_at=now,
            farm_ids=list(dict.fromkeys(farm_ids or [])),
            camera_ids=list(dict.fromkeys(camera_ids or [])),
        )

    def is_open(self, now: datetime) -> bool:
        return self.status is InvitationStatus.PENDING and now < self.expires_at

    def accept(self, user_id: UUID, now: datetime) -> None:
        if not self.is_open(now):
            raise ValidationError("Convite inválido ou expirado.")
        self.status = InvitationStatus.ACCEPTED
        self.accepted_at = now
        self.accepted_by = user_id

    def revoke(self) -> None:
        if self.status is InvitationStatus.PENDING:
            self.status = InvitationStatus.REVOKED


@dataclass
class Collaboration:
    """Vínculo titular → colaborador. É o que conta no limite `max_collaborators`."""

    id: UUID
    owner_id: UUID
    collaborator_id: UUID
    created_at: datetime

    @classmethod
    def create(cls, *, owner_id: UUID, collaborator_id: UUID, now: datetime) -> "Collaboration":
        if owner_id == collaborator_id:
            raise ValidationError("O titular não pode ser colaborador de si mesmo.")
        return cls(id=uuid4(), owner_id=owner_id, collaborator_id=collaborator_id, created_at=now)


@dataclass(frozen=True)
class Grants:
    """Acessos concedidos a um colaborador."""

    farm_ids: frozenset[UUID] = frozenset()
    camera_ids: frozenset[UUID] = frozenset()
