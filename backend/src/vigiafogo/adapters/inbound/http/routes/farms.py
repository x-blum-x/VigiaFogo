from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, ConfigDict, Field

from vigiafogo.adapters.inbound.http.dependencies import ContainerDep, CurrentUser
from vigiafogo.application.use_cases.farms import (
    UNSET,
    CameraView,
    CredentialsInput,
    FarmView,
    Usage,
)
from vigiafogo.domain.collaboration import AccessLevel

router = APIRouter()

Latitude = Field(ge=-90, le=90)
Longitude = Field(ge=-180, le=180)
CameraTypeField = Literal["fixed", "ptz", "thermal"]
CameraStatusField = Literal["active", "inactive"]
AccessField = Literal["owner", "full", "partial"]
ACCESS_DESCRIPTION = (
    "owner = titular; full = colaborador com acesso à fazenda inteira; "
    "partial = colaborador com acesso só a algumas câmeras"
)


# --- fazendas -------------------------------------------------------------------


class FarmCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=120, examples=["Fazenda Boa Vista"])
    description: str = Field(default="", max_length=1000)
    latitude: float = Latitude
    longitude: float = Longitude


class FarmUpdateRequest(BaseModel):
    """Atualização parcial: envie só o que quer mudar."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(default=None, max_length=120)
    description: str = Field(default=None, max_length=1000)
    latitude: float = Field(default=None, ge=-90, le=90)
    longitude: float = Field(default=None, ge=-180, le=180)


class FarmResponse(BaseModel):
    id: UUID
    name: str
    description: str
    latitude: float
    longitude: float
    camera_count: int = Field(description="Câmeras que quem pergunta pode ver")
    access: AccessField = Field(description=ACCESS_DESCRIPTION)
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_view(cls, view: FarmView) -> "FarmResponse":
        farm = view.farm
        return cls(
            id=farm.id,
            name=farm.name,
            description=farm.description,
            latitude=farm.latitude,
            longitude=farm.longitude,
            camera_count=view.camera_count,
            access=view.access.value,
            created_at=farm.created_at,
            updated_at=farm.updated_at,
        )


@router.get("/farms", response_model=list[FarmResponse], tags=["farms"])
def list_farms(container: ContainerDep, actor: CurrentUser) -> list[FarmResponse]:
    return [FarmResponse.from_view(v) for v in container.list_my_farms().execute(actor=actor)]


@router.post(
    "/farms", status_code=status.HTTP_201_CREATED, response_model=FarmResponse, tags=["farms"]
)
def create_farm(
    body: FarmCreateRequest, container: ContainerDep, actor: CurrentUser
) -> FarmResponse:
    view = container.create_farm().execute(actor=actor, data=body.model_dump())
    return FarmResponse.from_view(view)


@router.get("/farms/{farm_id}", response_model=FarmResponse, tags=["farms"])
def get_farm(farm_id: UUID, container: ContainerDep, actor: CurrentUser) -> FarmResponse:
    return FarmResponse.from_view(container.get_farm().execute(actor=actor, farm_id=farm_id))


@router.patch("/farms/{farm_id}", response_model=FarmResponse, tags=["farms"])
def update_farm(
    farm_id: UUID, body: FarmUpdateRequest, container: ContainerDep, actor: CurrentUser
) -> FarmResponse:
    view = container.update_farm().execute(
        actor=actor, farm_id=farm_id, changes=body.model_dump(exclude_unset=True)
    )
    return FarmResponse.from_view(view)


@router.delete("/farms/{farm_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["farms"])
def delete_farm(farm_id: UUID, container: ContainerDep, actor: CurrentUser) -> Response:
    """Remove a fazenda e todas as câmeras dela."""
    container.delete_farm().execute(actor=actor, farm_id=farm_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- câmeras --------------------------------------------------------------------


class CredentialsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=500)


class CameraCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=120, examples=["Torre Norte"])
    camera_type: CameraTypeField = "fixed"
    stream_url: str = Field(
        max_length=2000,
        description="URL do stream, sem usuário/senha embutidos",
        examples=["rtsp://192.168.0.20:554/stream1"],
    )
    status: CameraStatusField = "active"
    heading_degrees: float | None = Field(
        default=None, ge=0, lt=360, description="Direção em graus a partir do norte"
    )
    field_of_view_degrees: float | None = Field(default=None, gt=0, le=360)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    credentials: CredentialsRequest | None = Field(
        default=None, description="Usuário e senha da câmera; a senha é guardada cifrada"
    )


class CameraUpdateRequest(BaseModel):
    """Atualização parcial. Em `credentials`: omitir = não mexe; `null` = remove."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(default=None, max_length=120)
    camera_type: CameraTypeField = None
    stream_url: str = Field(default=None, max_length=2000)
    status: CameraStatusField = None
    heading_degrees: float | None = Field(default=None, ge=0, lt=360)
    field_of_view_degrees: float | None = Field(default=None, gt=0, le=360)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    credentials: CredentialsRequest | None = None


class CameraResponse(BaseModel):
    id: UUID
    farm_id: UUID
    name: str
    camera_type: CameraTypeField
    stream_url: str
    status: CameraStatusField
    heading_degrees: float | None
    field_of_view_degrees: float | None
    latitude: float | None
    longitude: float | None
    access: AccessField = Field(description=ACCESS_DESCRIPTION)
    has_credentials: bool | None = Field(
        description="A senha nunca é devolvida. Só o titular vê este campo e o `username`."
    )
    username: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_view(cls, view: CameraView) -> "CameraResponse":
        camera = view.camera
        is_owner = view.access is AccessLevel.OWNER
        return cls(
            id=camera.id,
            farm_id=camera.farm_id,
            name=camera.name,
            camera_type=camera.camera_type.value,
            stream_url=camera.stream_url,
            status=camera.status.value,
            heading_degrees=camera.heading_degrees,
            field_of_view_degrees=camera.field_of_view_degrees,
            latitude=camera.latitude,
            longitude=camera.longitude,
            access=view.access.value,
            has_credentials=(camera.credentials is not None) if is_owner else None,
            username=camera.credentials.username if is_owner and camera.credentials else None,
            created_at=camera.created_at,
            updated_at=camera.updated_at,
        )


def _credentials(body: CredentialsRequest | None) -> CredentialsInput | None:
    return CredentialsInput(body.username, body.password) if body else None


@router.get("/farms/{farm_id}/cameras", response_model=list[CameraResponse], tags=["cameras"])
def list_cameras(farm_id: UUID, container: ContainerDep, actor: CurrentUser):
    cameras = container.list_farm_cameras().execute(actor=actor, farm_id=farm_id)
    return [CameraResponse.from_view(c) for c in cameras]


@router.post(
    "/farms/{farm_id}/cameras",
    status_code=status.HTTP_201_CREATED,
    response_model=CameraResponse,
    tags=["cameras"],
)
def create_camera(
    farm_id: UUID, body: CameraCreateRequest, container: ContainerDep, actor: CurrentUser
) -> CameraResponse:
    camera = container.create_camera().execute(
        actor=actor,
        farm_id=farm_id,
        data=body.model_dump(exclude={"credentials"}),
        credentials=_credentials(body.credentials),
    )
    return CameraResponse.from_view(camera)


@router.get("/cameras/{camera_id}", response_model=CameraResponse, tags=["cameras"])
def get_camera(camera_id: UUID, container: ContainerDep, actor: CurrentUser) -> CameraResponse:
    camera = container.get_camera().execute(actor=actor, camera_id=camera_id)
    return CameraResponse.from_view(camera)


@router.patch("/cameras/{camera_id}", response_model=CameraResponse, tags=["cameras"])
def update_camera(
    camera_id: UUID, body: CameraUpdateRequest, container: ContainerDep, actor: CurrentUser
) -> CameraResponse:
    sent = body.model_dump(exclude_unset=True)
    credentials = _credentials(body.credentials) if "credentials" in sent else UNSET
    sent.pop("credentials", None)
    camera = container.update_camera().execute(
        actor=actor, camera_id=camera_id, changes=sent, credentials=credentials
    )
    return CameraResponse.from_view(camera)


@router.delete("/cameras/{camera_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["cameras"])
def delete_camera(camera_id: UUID, container: ContainerDep, actor: CurrentUser) -> Response:
    container.delete_camera().execute(actor=actor, camera_id=camera_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- consumo do plano -----------------------------------------------------------


class UsageItem(BaseModel):
    used: int
    limit: int | None = Field(description="null = ilimitado")


class UsageResponse(BaseModel):
    plan_code: str
    farms: UsageItem
    cameras: UsageItem
    collaborators: UsageItem = Field(description="Ativos + convites pendentes")

    @classmethod
    def from_usage(cls, usage: Usage) -> "UsageResponse":
        limits = usage.plan.limits
        return cls(
            plan_code=usage.plan.code,
            farms=UsageItem(used=usage.farms, limit=limits.max_farms),
            cameras=UsageItem(used=usage.cameras, limit=limits.max_cameras),
            collaborators=UsageItem(used=usage.collaborators, limit=limits.max_collaborators),
        )


@router.get("/users/me/usage", response_model=UsageResponse, tags=["users"])
def my_usage(container: ContainerDep, actor: CurrentUser) -> UsageResponse:
    """Quanto do plano já foi usado (fazendas e câmeras)."""
    return UsageResponse.from_usage(container.get_my_usage().execute(actor=actor))
