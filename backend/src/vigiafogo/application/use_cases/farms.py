from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final
from uuid import UUID

from vigiafogo.application.ports.repositories import UnitOfWork
from vigiafogo.application.ports.security import Clock, SecretCipher
from vigiafogo.application.use_cases.access import (
    get_owned_camera,
    get_owned_farm,
    get_visible_camera,
    get_visible_farm,
    list_visible_farms,
    visible_cameras,
)
from vigiafogo.application.use_cases.auth import UnitOfWorkFactory
from vigiafogo.domain.camera import Camera, CameraCredentials
from vigiafogo.domain.collaboration import AccessLevel
from vigiafogo.domain.errors import NoActiveSubscription, PlanLimitReached, ValidationError
from vigiafogo.domain.farm import Farm
from vigiafogo.domain.plan import Plan
from vigiafogo.domain.user import User


class _Unset:
    def __repr__(self) -> str:
        return "UNSET"


UNSET: Final = _Unset()


@dataclass(frozen=True)
class FarmDeps:
    uow_factory: UnitOfWorkFactory
    clock: Clock
    cipher: SecretCipher


@dataclass(frozen=True)
class CredentialsInput:
    username: str
    password: str


@dataclass(frozen=True)
class FarmView:
    farm: Farm
    camera_count: int  # câmeras que quem pergunta pode ver
    access: AccessLevel = AccessLevel.OWNER


@dataclass(frozen=True)
class CameraView:
    camera: Camera
    access: AccessLevel


@dataclass(frozen=True)
class Usage:
    plan: Plan
    farms: int
    cameras: int
    collaborators: int  # ativos + convites pendentes


def current_plan(uow: UnitOfWork, owner_id: UUID, *, lock: bool = False) -> Plan:
    subscription = uow.subscriptions.get_current_for_user(owner_id, for_update=lock)
    if subscription is None:
        raise NoActiveSubscription()
    plan = uow.plans.get_by_id(subscription.plan_id)
    if plan is None:
        raise NoActiveSubscription()
    return plan


def _encrypt_credentials(
    cipher: SecretCipher, credentials: CredentialsInput | None
) -> CameraCredentials | None:
    if credentials is None:
        return None
    if not credentials.password:
        raise ValidationError("Informe a senha da câmera.")
    return CameraCredentials(
        username=credentials.username,
        encrypted_password=cipher.encrypt(credentials.password),
    )


# --- fazendas -------------------------------------------------------------------


class CreateFarm:
    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, data: Mapping[str, Any]) -> FarmView:
        farm = Farm.create(owner_id=actor.id, now=self._deps.clock.now(), **dict(data))
        with self._deps.uow_factory() as uow:
            plan = current_plan(uow, actor.id, lock=True)
            if not plan.limits.allows("max_farms", uow.farms.count_by_owner(actor.id)):
                raise PlanLimitReached(
                    f"Seu plano ({plan.name}) permite até {plan.limits.max_farms} fazenda(s)."
                )
            uow.farms.add(farm)
            uow.commit()
        return FarmView(farm=farm, camera_count=0)


class ListMyFarms:
    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User) -> list[FarmView]:
        """Fazendas próprias e compartilhadas com quem pergunta."""
        with self._deps.uow_factory() as uow:
            return [
                FarmView(
                    farm=farm,
                    camera_count=len(visible_cameras(uow, actor, farm, level)),
                    access=level,
                )
                for farm, level in list_visible_farms(uow, actor)
            ]


class GetFarm:
    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, farm_id: UUID) -> FarmView:
        with self._deps.uow_factory() as uow:
            farm, level = get_visible_farm(uow, actor, farm_id)
            count = len(visible_cameras(uow, actor, farm, level))
            return FarmView(farm=farm, camera_count=count, access=level)


class UpdateFarm:
    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, farm_id: UUID, changes: Mapping[str, Any]) -> FarmView:
        with self._deps.uow_factory() as uow:
            farm = get_owned_farm(uow, actor, farm_id)
            farm.update(dict(changes), self._deps.clock.now())
            uow.farms.save(farm)
            uow.commit()
            return FarmView(farm=farm, camera_count=uow.cameras.count_by_farm(farm.id))


class DeleteFarm:
    """Remove a fazenda e todas as câmeras dela."""

    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, farm_id: UUID) -> None:
        with self._deps.uow_factory() as uow:
            farm = get_owned_farm(uow, actor, farm_id)
            uow.farms.delete(farm.id)
            uow.commit()


# --- câmeras --------------------------------------------------------------------


class CreateCamera:
    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(
        self,
        *,
        actor: User,
        farm_id: UUID,
        data: Mapping[str, Any],
        credentials: CredentialsInput | None = None,
    ) -> CameraView:
        now = self._deps.clock.now()
        camera = Camera.create(farm_id=farm_id, now=now, **dict(data))
        camera.set_credentials(_encrypt_credentials(self._deps.cipher, credentials), now)
        with self._deps.uow_factory() as uow:
            get_owned_farm(uow, actor, farm_id)
            plan = current_plan(uow, actor.id, lock=True)
            if not plan.limits.allows("max_cameras", uow.cameras.count_by_owner(actor.id)):
                raise PlanLimitReached(
                    f"Seu plano ({plan.name}) permite até {plan.limits.max_cameras} câmera(s)."
                )
            uow.cameras.add(camera)
            uow.commit()
        return CameraView(camera=camera, access=AccessLevel.OWNER)


class ListFarmCameras:
    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, farm_id: UUID) -> list[CameraView]:
        """Câmeras da fazenda que quem pergunta pode ver."""
        with self._deps.uow_factory() as uow:
            farm, level = get_visible_farm(uow, actor, farm_id)
            return [
                CameraView(camera=c, access=level) for c in visible_cameras(uow, actor, farm, level)
            ]


class GetCamera:
    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, camera_id: UUID) -> CameraView:
        with self._deps.uow_factory() as uow:
            camera, _, level = get_visible_camera(uow, actor, camera_id)
            return CameraView(camera=camera, access=level)


class UpdateCamera:
    """Atualização parcial. `credentials`: UNSET = não mexe, None = remove, valor = substitui."""

    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(
        self,
        *,
        actor: User,
        camera_id: UUID,
        changes: Mapping[str, Any],
        credentials: CredentialsInput | None | _Unset = UNSET,
    ) -> CameraView:
        now = self._deps.clock.now()
        with self._deps.uow_factory() as uow:
            camera, _ = get_owned_camera(uow, actor, camera_id)
            camera.update(dict(changes), now)
            if not isinstance(credentials, _Unset):
                camera.set_credentials(_encrypt_credentials(self._deps.cipher, credentials), now)
            uow.cameras.save(camera)
            uow.commit()
        return CameraView(camera=camera, access=AccessLevel.OWNER)


class DeleteCamera:
    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, camera_id: UUID) -> None:
        with self._deps.uow_factory() as uow:
            camera, _ = get_owned_camera(uow, actor, camera_id)
            uow.cameras.delete(camera.id)
            uow.commit()


# --- consumo do plano -----------------------------------------------------------


class GetMyUsage:
    def __init__(self, deps: FarmDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User) -> Usage:
        with self._deps.uow_factory() as uow:
            return Usage(
                plan=current_plan(uow, actor.id),
                farms=uow.farms.count_by_owner(actor.id),
                cameras=uow.cameras.count_by_owner(actor.id),
                collaborators=uow.collaborations.count_by_owner(actor.id)
                + len(uow.invitations.list_open_by_owner(actor.id, self._deps.clock.now())),
            )
