"""Regras de acesso a fazendas e câmeras, da mais ampla para a mais específica:

1. Titular da fazenda: acesso total (OWNER).
2. Colaborador com acesso à fazenda: vê a fazenda e todas as câmeras dela (FULL).
3. Colaborador com acesso só a câmeras específicas: vê essas câmeras, e a fazenda aparece
   como acesso parcial (PARTIAL).
4. Nenhum vínculo: o recurso é tratado como inexistente (404), para não revelar que existe.

Colaboradores só leem. Tentar alterar algo que se pode ver dá 403; algo que não se pode ver, 404.
"""

from uuid import UUID

from vigiafogo.application.ports.repositories import UnitOfWork
from vigiafogo.domain.camera import Camera
from vigiafogo.domain.collaboration import AccessLevel
from vigiafogo.domain.errors import CameraNotFound, FarmNotFound, PermissionDenied
from vigiafogo.domain.farm import Farm
from vigiafogo.domain.user import User

OWNER_ONLY = "Somente o titular pode alterar este recurso."


def farm_access_level(uow: UnitOfWork, user: User, farm: Farm) -> AccessLevel | None:
    if farm.is_owned_by(user.id):
        return AccessLevel.OWNER
    if uow.grants.has_farm_access(farm_id=farm.id, user_id=user.id):
        return AccessLevel.FULL
    granted = uow.grants.grants_for_user(user.id).camera_ids
    if any(c.id in granted for c in uow.cameras.list_by_farm(farm.id)):
        return AccessLevel.PARTIAL
    return None


def get_visible_farm(uow: UnitOfWork, actor: User, farm_id: UUID) -> tuple[Farm, AccessLevel]:
    farm = uow.farms.get_by_id(farm_id)
    level = farm_access_level(uow, actor, farm) if farm else None
    if farm is None or level is None:
        raise FarmNotFound()
    return farm, level


def get_owned_farm(uow: UnitOfWork, actor: User, farm_id: UUID) -> Farm:
    farm, level = get_visible_farm(uow, actor, farm_id)
    if level is not AccessLevel.OWNER:
        raise PermissionDenied(OWNER_ONLY)
    return farm


def visible_cameras(uow: UnitOfWork, actor: User, farm: Farm, level: AccessLevel) -> list[Camera]:
    cameras = uow.cameras.list_by_farm(farm.id)
    if level is AccessLevel.PARTIAL:
        granted = uow.grants.grants_for_user(actor.id).camera_ids
        cameras = [c for c in cameras if c.id in granted]
    return cameras


def get_visible_camera(
    uow: UnitOfWork, actor: User, camera_id: UUID
) -> tuple[Camera, Farm, AccessLevel]:
    camera = uow.cameras.get_by_id(camera_id)
    farm = uow.farms.get_by_id(camera.farm_id) if camera else None
    if camera is None or farm is None:
        raise CameraNotFound()
    if farm.is_owned_by(actor.id):
        return camera, farm, AccessLevel.OWNER
    if uow.grants.has_farm_access(farm_id=farm.id, user_id=actor.id):
        return camera, farm, AccessLevel.FULL
    if uow.grants.has_camera_access(camera_id=camera.id, user_id=actor.id):
        return camera, farm, AccessLevel.PARTIAL
    raise CameraNotFound()


def get_owned_camera(uow: UnitOfWork, actor: User, camera_id: UUID) -> tuple[Camera, Farm]:
    camera, farm, level = get_visible_camera(uow, actor, camera_id)
    if level is not AccessLevel.OWNER:
        raise PermissionDenied(OWNER_ONLY)
    return camera, farm


def list_visible_farms(uow: UnitOfWork, actor: User) -> list[tuple[Farm, AccessLevel]]:
    """Fazendas próprias + compartilhadas, cada uma com o nível de acesso."""
    result: dict[UUID, tuple[Farm, AccessLevel]] = {
        farm.id: (farm, AccessLevel.OWNER) for farm in uow.farms.list_by_owner(actor.id)
    }
    grants = uow.grants.grants_for_user(actor.id)
    for farm_id in grants.farm_ids:
        farm = uow.farms.get_by_id(farm_id)
        if farm and farm.id not in result:
            result[farm.id] = (farm, AccessLevel.FULL)
    for camera_id in grants.camera_ids:
        camera = uow.cameras.get_by_id(camera_id)
        farm = uow.farms.get_by_id(camera.farm_id) if camera else None
        if farm and farm.id not in result:
            result[farm.id] = (farm, AccessLevel.PARTIAL)
    order = {AccessLevel.OWNER: 0, AccessLevel.FULL: 1, AccessLevel.PARTIAL: 2}
    return sorted(result.values(), key=lambda item: (order[item[1]], item[0].name))
