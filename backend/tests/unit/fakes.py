"""Implementações em memória das portas, para testar casos de uso sem banco."""

import copy
import hashlib
import itertools
from datetime import UTC, datetime, timedelta
from typing import Self
from uuid import UUID

from vigiafogo.application.use_cases.auth import AuthDeps
from vigiafogo.application.use_cases.collaborators import CollaboratorDeps
from vigiafogo.application.use_cases.farms import FarmDeps
from vigiafogo.application.use_cases.plans import PlanDeps, SeedPlans
from vigiafogo.config.default_plans import DEFAULT_PLANS
from vigiafogo.domain.camera import Camera
from vigiafogo.domain.collaboration import Collaboration, Grants, Invitation, InvitationStatus
from vigiafogo.domain.errors import InvalidToken
from vigiafogo.domain.farm import Farm
from vigiafogo.domain.plan import Plan
from vigiafogo.domain.session import RefreshToken
from vigiafogo.domain.subscription import Subscription
from vigiafogo.domain.user import User


class FakeClock:
    def __init__(self, start: datetime | None = None) -> None:
        self.current = start or datetime(2026, 1, 1, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta


class FakeHasher:
    def hash(self, password: str) -> str:
        return f"hashed:{password}"

    def verify(self, password_hash: str, password: str) -> bool:
        return password_hash == f"hashed:{password}"

    def needs_rehash(self, password_hash: str) -> bool:
        return False


class FakeAccessTokens:
    ttl_seconds = 900

    def issue(self, user_id: UUID, now: datetime) -> str:
        return f"access:{user_id}:{int(now.timestamp()) + self.ttl_seconds}"

    def verify(self, token: str, now: datetime) -> UUID:
        try:
            _, user_id, exp = token.split(":")
            if now.timestamp() >= int(exp):
                raise InvalidToken()
            return UUID(user_id)
        except ValueError as exc:
            raise InvalidToken() from exc


class FakeRefreshTokens:
    def __init__(self) -> None:
        self._counter = itertools.count(1)

    def generate(self) -> str:
        return f"refresh-{next(self._counter)}"

    def hash(self, token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()


class InMemoryStore:
    def __init__(self) -> None:
        self.users: dict[UUID, User] = {}
        self.tokens: dict[UUID, RefreshToken] = {}
        self.plans: dict[UUID, Plan] = {}
        self.subscriptions: dict[UUID, Subscription] = {}
        self.farms: dict[UUID, Farm] = {}
        self.cameras: dict[UUID, Camera] = {}
        self.invitations: dict[UUID, Invitation] = {}
        self.collaborations: dict[UUID, Collaboration] = {}
        self.farm_access: set[tuple[UUID, UUID]] = set()  # (farm_id, user_id)
        self.camera_access: set[tuple[UUID, UUID]] = set()  # (camera_id, user_id)


class _Users:
    def __init__(self, data: dict[UUID, User]) -> None:
        self._data = data

    def add(self, user: User) -> None:
        self._data[user.id] = copy.deepcopy(user)

    def get_by_id(self, user_id: UUID) -> User | None:
        user = self._data.get(user_id)
        return copy.deepcopy(user) if user else None

    def get_by_email(self, email: str) -> User | None:
        return next((copy.deepcopy(u) for u in self._data.values() if u.email == email), None)

    def save(self, user: User) -> None:
        self._data[user.id] = copy.deepcopy(user)


class _Tokens:
    def __init__(self, data: dict[UUID, RefreshToken]) -> None:
        self._data = data

    def add(self, token: RefreshToken) -> None:
        self._data[token.id] = copy.deepcopy(token)

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        found = (t for t in self._data.values() if t.token_hash == token_hash)
        return next((copy.deepcopy(t) for t in found), None)

    def save(self, token: RefreshToken) -> None:
        self._data[token.id] = copy.deepcopy(token)

    def revoke_family(self, family_id: UUID, now: datetime) -> None:
        for token in self._data.values():
            if token.family_id == family_id:
                token.revoke(now)


class _Plans:
    def __init__(self, data: dict[UUID, Plan]) -> None:
        self._data = data

    def add(self, plan: Plan) -> None:
        self._data[plan.id] = copy.deepcopy(plan)

    def get_by_id(self, plan_id: UUID) -> Plan | None:
        plan = self._data.get(plan_id)
        return copy.deepcopy(plan) if plan else None

    def get_by_code(self, code: str) -> Plan | None:
        return next((copy.deepcopy(p) for p in self._data.values() if p.code == code), None)

    def list(self, *, include_inactive: bool, include_private: bool) -> list[Plan]:
        plans = [
            copy.deepcopy(p)
            for p in self._data.values()
            if (include_inactive or p.is_active) and (include_private or p.is_public)
        ]
        return sorted(plans, key=lambda p: (p.sort_order, p.price_cents, p.name))

    def save(self, plan: Plan) -> None:
        self._data[plan.id] = copy.deepcopy(plan)


class _Subscriptions:
    def __init__(self, data: dict[UUID, Subscription]) -> None:
        self._data = data

    def add(self, subscription: Subscription) -> None:
        self._data[subscription.id] = copy.deepcopy(subscription)

    def get_current_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Subscription | None:
        current = [s for s in self._data.values() if s.user_id == user_id and s.is_current]
        current.sort(key=lambda s: s.started_at, reverse=True)
        return copy.deepcopy(current[0]) if current else None


class _Farms:
    def __init__(self, data: dict[UUID, Farm], cameras: dict[UUID, Camera]) -> None:
        self._data = data
        self._cameras = cameras

    def add(self, farm: Farm) -> None:
        self._data[farm.id] = copy.deepcopy(farm)

    def get_by_id(self, farm_id: UUID) -> Farm | None:
        farm = self._data.get(farm_id)
        return copy.deepcopy(farm) if farm else None

    def list_by_owner(self, owner_id: UUID) -> list[Farm]:
        farms = [copy.deepcopy(f) for f in self._data.values() if f.owner_id == owner_id]
        return sorted(farms, key=lambda f: (f.name, f.created_at))

    def count_by_owner(self, owner_id: UUID) -> int:
        return sum(1 for f in self._data.values() if f.owner_id == owner_id)

    def save(self, farm: Farm) -> None:
        self._data[farm.id] = copy.deepcopy(farm)

    def delete(self, farm_id: UUID) -> None:
        self._data.pop(farm_id, None)
        for camera_id in [c.id for c in self._cameras.values() if c.farm_id == farm_id]:
            del self._cameras[camera_id]
        # Os acessos órfãos são ignorados pelas consultas (como o CASCADE faria).


class _Cameras:
    def __init__(self, data: dict[UUID, Camera], farms: dict[UUID, Farm]) -> None:
        self._data = data
        self._farms = farms

    def add(self, camera: Camera) -> None:
        self._data[camera.id] = copy.deepcopy(camera)

    def get_by_id(self, camera_id: UUID) -> Camera | None:
        camera = self._data.get(camera_id)
        return copy.deepcopy(camera) if camera else None

    def list_by_farm(self, farm_id: UUID) -> list[Camera]:
        cameras = [copy.deepcopy(c) for c in self._data.values() if c.farm_id == farm_id]
        return sorted(cameras, key=lambda c: (c.name, c.created_at))

    def count_by_farm(self, farm_id: UUID) -> int:
        return sum(1 for c in self._data.values() if c.farm_id == farm_id)

    def count_by_owner(self, owner_id: UUID) -> int:
        owned = {f.id for f in self._farms.values() if f.owner_id == owner_id}
        return sum(1 for c in self._data.values() if c.farm_id in owned)

    def save(self, camera: Camera) -> None:
        self._data[camera.id] = copy.deepcopy(camera)

    def delete(self, camera_id: UUID) -> None:
        self._data.pop(camera_id, None)


class _Invitations:
    def __init__(self, data: dict[UUID, Invitation]) -> None:
        self._data = data

    def add(self, invitation: Invitation) -> None:
        self._data[invitation.id] = copy.deepcopy(invitation)

    def get_by_id(self, invitation_id: UUID) -> Invitation | None:
        found = self._data.get(invitation_id)
        return copy.deepcopy(found) if found else None

    def get_by_token_hash(self, token_hash: str) -> Invitation | None:
        found = (i for i in self._data.values() if i.token_hash == token_hash)
        return next((copy.deepcopy(i) for i in found), None)

    def list_open_by_owner(self, owner_id: UUID, now: datetime) -> list[Invitation]:
        return [
            copy.deepcopy(i)
            for i in sorted(self._data.values(), key=lambda i: i.created_at)
            if i.owner_id == owner_id
            and i.status is InvitationStatus.PENDING
            and now < i.expires_at
        ]

    def save(self, invitation: Invitation) -> None:
        self._data[invitation.id] = copy.deepcopy(invitation)


class _Collaborations:
    def __init__(self, data: dict[UUID, Collaboration]) -> None:
        self._data = data

    def add(self, collaboration: Collaboration) -> None:
        self._data[collaboration.id] = copy.deepcopy(collaboration)

    def get(self, owner_id: UUID, collaborator_id: UUID) -> Collaboration | None:
        found = (
            c
            for c in self._data.values()
            if c.owner_id == owner_id and c.collaborator_id == collaborator_id
        )
        return next((copy.deepcopy(c) for c in found), None)

    def list_by_owner(self, owner_id: UUID) -> list[Collaboration]:
        return [copy.deepcopy(c) for c in self._data.values() if c.owner_id == owner_id]

    def count_by_owner(self, owner_id: UUID) -> int:
        return len(self.list_by_owner(owner_id))

    def delete(self, owner_id: UUID, collaborator_id: UUID) -> None:
        for key in [
            k
            for k, c in self._data.items()
            if c.owner_id == owner_id and c.collaborator_id == collaborator_id
        ]:
            del self._data[key]


class _Grants:
    def __init__(self, uow: "FakeUnitOfWork") -> None:
        self._uow = uow

    def grant_farm(self, *, farm_id: UUID, user_id: UUID, now: datetime) -> None:
        self._uow._farm_access.add((farm_id, user_id))

    def revoke_farm(self, *, farm_id: UUID, user_id: UUID) -> None:
        self._uow._farm_access.discard((farm_id, user_id))

    def grant_camera(self, *, camera_id: UUID, user_id: UUID, now: datetime) -> None:
        self._uow._camera_access.add((camera_id, user_id))

    def revoke_camera(self, *, camera_id: UUID, user_id: UUID) -> None:
        self._uow._camera_access.discard((camera_id, user_id))

    def has_farm_access(self, *, farm_id: UUID, user_id: UUID) -> bool:
        return (farm_id, user_id) in self._uow._farm_access

    def has_camera_access(self, *, camera_id: UUID, user_id: UUID) -> bool:
        return (camera_id, user_id) in self._uow._camera_access

    def grants_for_user(self, user_id: UUID) -> Grants:
        return Grants(
            farm_ids=frozenset(f for f, u in self._uow._farm_access if u == user_id),
            camera_ids=frozenset(c for c, u in self._uow._camera_access if u == user_id),
        )

    def _owner_ids(self, owner_id: UUID) -> tuple[set[UUID], set[UUID]]:
        farms = {f.id for f in self._uow._farms.values() if f.owner_id == owner_id}
        cameras = {c.id for c in self._uow._cameras.values() if c.farm_id in farms}
        return farms, cameras

    def grants_from_owner(self, *, owner_id: UUID, user_id: UUID) -> Grants:
        farms, cameras = self._owner_ids(owner_id)
        mine = self.grants_for_user(user_id)
        return Grants(farm_ids=mine.farm_ids & farms, camera_ids=mine.camera_ids & cameras)

    def revoke_all_from_owner(self, *, owner_id: UUID, user_id: UUID) -> None:
        farms, cameras = self._owner_ids(owner_id)
        self._uow._farm_access -= {(f, user_id) for f in farms}
        self._uow._camera_access -= {(c, user_id) for c in cameras}


class FakeCipher:
    def encrypt(self, plaintext: str) -> str:
        return f"enc({plaintext[::-1]})"

    def decrypt(self, ciphertext: str) -> str:
        return ciphertext[4:-1][::-1]


class FakeUnitOfWork:
    """Trabalha numa cópia do store; só publica as mudanças no commit."""

    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def __enter__(self) -> Self:
        self._users = copy.deepcopy(self._store.users)
        self._tokens = copy.deepcopy(self._store.tokens)
        self._plans = copy.deepcopy(self._store.plans)
        self._subscriptions = copy.deepcopy(self._store.subscriptions)
        self._farms = copy.deepcopy(self._store.farms)
        self._cameras = copy.deepcopy(self._store.cameras)
        self._invitations = copy.deepcopy(self._store.invitations)
        self._collaborations = copy.deepcopy(self._store.collaborations)
        self._farm_access = set(self._store.farm_access)
        self._camera_access = set(self._store.camera_access)
        self.users = _Users(self._users)
        self.refresh_tokens = _Tokens(self._tokens)
        self.plans = _Plans(self._plans)
        self.subscriptions = _Subscriptions(self._subscriptions)
        self.farms = _Farms(self._farms, self._cameras)
        self.cameras = _Cameras(self._cameras, self._farms)
        self.invitations = _Invitations(self._invitations)
        self.collaborations = _Collaborations(self._collaborations)
        self.grants = _Grants(self)
        return self

    def __exit__(self, *exc_info: object) -> None:
        pass

    def commit(self) -> None:
        self._store.users = copy.deepcopy(self._users)
        self._store.tokens = copy.deepcopy(self._tokens)
        self._store.plans = copy.deepcopy(self._plans)
        self._store.subscriptions = copy.deepcopy(self._subscriptions)
        self._store.farms = copy.deepcopy(self._farms)
        self._store.cameras = copy.deepcopy(self._cameras)
        self._store.invitations = copy.deepcopy(self._invitations)
        self._store.collaborations = copy.deepcopy(self._collaborations)
        # Limpa acessos de fazendas/câmeras apagadas (o banco faz isso via ON DELETE CASCADE).
        self._store.farm_access = {(f, u) for f, u in self._farm_access if f in self._farms}
        self._store.camera_access = {(c, u) for c, u in self._camera_access if c in self._cameras}


def make_auth_deps(store: InMemoryStore, clock: FakeClock) -> AuthDeps:
    return AuthDeps(
        uow_factory=lambda: FakeUnitOfWork(store),
        clock=clock,
        hasher=FakeHasher(),
        access_tokens=FakeAccessTokens(),
        refresh_tokens=FakeRefreshTokens(),
        refresh_ttl=timedelta(days=7),
    )


def make_plan_deps(store: InMemoryStore, clock: FakeClock) -> PlanDeps:
    return PlanDeps(
        uow_factory=lambda: FakeUnitOfWork(store), clock=clock, default_plan_code="standard"
    )


def seed_default_plans(store: InMemoryStore, clock: FakeClock) -> None:
    SeedPlans(make_plan_deps(store, clock)).execute(DEFAULT_PLANS)


def make_farm_deps(store: InMemoryStore, clock: FakeClock) -> FarmDeps:
    return FarmDeps(uow_factory=lambda: FakeUnitOfWork(store), clock=clock, cipher=FakeCipher())


def make_collaborator_deps(store: InMemoryStore, clock: FakeClock) -> CollaboratorDeps:
    class _Notifier:
        def __init__(self) -> None:
            self.sent: list[dict] = []

        def send_invitation(self, **kwargs) -> None:
            self.sent.append(kwargs)

    return CollaboratorDeps(
        uow_factory=lambda: FakeUnitOfWork(store),
        clock=clock,
        tokens=FakeRefreshTokens(),
        notifier=_Notifier(),
    )
