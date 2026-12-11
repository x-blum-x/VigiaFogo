from datetime import datetime
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from vigiafogo.domain.camera import Camera
from vigiafogo.domain.collaboration import Collaboration, Grants, Invitation
from vigiafogo.domain.farm import Farm
from vigiafogo.domain.plan import Plan
from vigiafogo.domain.session import RefreshToken
from vigiafogo.domain.subscription import Subscription
from vigiafogo.domain.user import User


class UserRepository(Protocol):
    def add(self, user: User) -> None: ...

    def get_by_id(self, user_id: UUID) -> User | None: ...

    def get_by_email(self, email: str) -> User | None: ...

    def save(self, user: User) -> None: ...


class RefreshTokenRepository(Protocol):
    def add(self, token: RefreshToken) -> None: ...

    def get_by_hash(self, token_hash: str) -> RefreshToken | None: ...

    def save(self, token: RefreshToken) -> None: ...

    def revoke_family(self, family_id: UUID, now: datetime) -> None: ...


class PlanRepository(Protocol):
    def add(self, plan: Plan) -> None: ...

    def get_by_id(self, plan_id: UUID) -> Plan | None: ...

    def get_by_code(self, code: str) -> Plan | None: ...

    def list(self, *, include_inactive: bool, include_private: bool) -> list[Plan]:
        """Planos ordenados por sort_order e preço."""
        ...

    def save(self, plan: Plan) -> None: ...


class SubscriptionRepository(Protocol):
    def add(self, subscription: Subscription) -> None: ...

    def get_current_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Subscription | None:
        """`for_update=True` trava a assinatura até o fim da transação (onde o banco suporta),
        serializando operações que conferem limites do plano."""
        ...


class FarmRepository(Protocol):
    def add(self, farm: Farm) -> None: ...

    def get_by_id(self, farm_id: UUID) -> Farm | None: ...

    def list_by_owner(self, owner_id: UUID) -> list[Farm]: ...

    def count_by_owner(self, owner_id: UUID) -> int: ...

    def save(self, farm: Farm) -> None: ...

    def delete(self, farm_id: UUID) -> None:
        """Remove a fazenda e, em cascata, as câmeras dela."""
        ...


class CameraRepository(Protocol):
    def add(self, camera: Camera) -> None: ...

    def get_by_id(self, camera_id: UUID) -> Camera | None: ...

    def list_by_farm(self, farm_id: UUID) -> list[Camera]: ...

    def count_by_farm(self, farm_id: UUID) -> int: ...

    def count_by_owner(self, owner_id: UUID) -> int:
        """Total de câmeras somando todas as fazendas do titular."""
        ...

    def save(self, camera: Camera) -> None: ...

    def delete(self, camera_id: UUID) -> None: ...


class InvitationRepository(Protocol):
    def add(self, invitation: Invitation) -> None: ...

    def get_by_id(self, invitation_id: UUID) -> Invitation | None: ...

    def get_by_token_hash(self, token_hash: str) -> Invitation | None: ...

    def list_open_by_owner(self, owner_id: UUID, now: datetime) -> list[Invitation]: ...

    def save(self, invitation: Invitation) -> None: ...


class CollaborationRepository(Protocol):
    def add(self, collaboration: Collaboration) -> None: ...

    def get(self, owner_id: UUID, collaborator_id: UUID) -> Collaboration | None: ...

    def list_by_owner(self, owner_id: UUID) -> list[Collaboration]: ...

    def count_by_owner(self, owner_id: UUID) -> int: ...

    def delete(self, owner_id: UUID, collaborator_id: UUID) -> None: ...


class AccessGrantRepository(Protocol):
    """Acessos de colaboradores a fazendas e a câmeras específicas."""

    def grant_farm(self, *, farm_id: UUID, user_id: UUID, now: datetime) -> None:
        """Idempotente."""
        ...

    def revoke_farm(self, *, farm_id: UUID, user_id: UUID) -> None: ...

    def grant_camera(self, *, camera_id: UUID, user_id: UUID, now: datetime) -> None:
        """Idempotente."""
        ...

    def revoke_camera(self, *, camera_id: UUID, user_id: UUID) -> None: ...

    def has_farm_access(self, *, farm_id: UUID, user_id: UUID) -> bool: ...

    def has_camera_access(self, *, camera_id: UUID, user_id: UUID) -> bool: ...

    def grants_for_user(self, user_id: UUID) -> Grants:
        """Todos os acessos do usuário, de qualquer titular."""
        ...

    def grants_from_owner(self, *, owner_id: UUID, user_id: UUID) -> Grants:
        """Só os acessos a recursos daquele titular."""
        ...

    def revoke_all_from_owner(self, *, owner_id: UUID, user_id: UUID) -> None: ...


class UnitOfWork(Protocol):
    """Agrupa repositórios numa transação. Sem commit explícito, tudo é desfeito ao sair."""

    users: UserRepository
    refresh_tokens: RefreshTokenRepository
    plans: PlanRepository
    subscriptions: SubscriptionRepository
    farms: FarmRepository
    cameras: CameraRepository
    invitations: InvitationRepository
    collaborations: CollaborationRepository
    grants: AccessGrantRepository

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...
