from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from vigiafogo.domain.errors import ValidationError
from vigiafogo.domain.farm import clean_name, validate_coordinates

ALLOWED_STREAM_SCHEMES = frozenset({"rtsp", "rtsps", "http", "https"})
MAX_URL_LENGTH = 2000
MAX_USERNAME_LENGTH = 200


class CameraType(StrEnum):
    FIXED = "fixed"  # câmera fixa
    PTZ = "ptz"  # pan-tilt-zoom (motorizada)
    THERMAL = "thermal"  # térmica


class CameraStatus(StrEnum):
    ACTIVE = "active"  # deve ser monitorada
    INACTIVE = "inactive"  # desligada pelo titular (manutenção, sazonal...)


def validate_stream_url(url: str) -> str:
    url = (url or "").strip()
    if not url or len(url) > MAX_URL_LENGTH:
        raise ValidationError("A URL do stream é obrigatória.")
    parts = urlsplit(url)
    if parts.scheme.lower() not in ALLOWED_STREAM_SCHEMES or not parts.hostname:
        raise ValidationError("URL do stream inválida: use rtsp://, rtsps://, http:// ou https://.")
    if parts.username or parts.password:
        # Credenciais na URL acabariam gravadas em texto aberto e apareceriam nas respostas.
        raise ValidationError(
            "Não coloque usuário/senha na URL; use os campos de credenciais da câmera."
        )
    return url


# `credentials` é tratado à parte (precisa de criptografia), não entra aqui.
CAMERA_EDITABLE_FIELDS = frozenset(
    {
        "name",
        "camera_type",
        "stream_url",
        "heading_degrees",
        "field_of_view_degrees",
        "latitude",
        "longitude",
        "status",
    }
)


@dataclass
class CameraCredentials:
    """Usuário e senha da câmera. A senha só existe cifrada fora do domínio."""

    username: str
    encrypted_password: str


@dataclass
class Camera:
    id: UUID
    farm_id: UUID
    name: str
    camera_type: CameraType
    stream_url: str
    status: CameraStatus
    created_at: datetime
    updated_at: datetime
    # Direção para onde a câmera aponta, em graus a partir do norte (0–360), e abertura da lente.
    heading_degrees: float | None = None
    field_of_view_degrees: float | None = None
    # Posição da câmera, se diferente da sede da fazenda.
    latitude: float | None = None
    longitude: float | None = None
    credentials: CameraCredentials | None = None

    @classmethod
    def create(cls, *, farm_id: UUID, now: datetime, **data: Any) -> "Camera":
        camera = cls(
            id=uuid4(),
            farm_id=farm_id,
            name=data.pop("name", ""),
            camera_type=CameraType(data.pop("camera_type", CameraType.FIXED)),
            stream_url=data.pop("stream_url", ""),
            status=CameraStatus(data.pop("status", CameraStatus.ACTIVE)),
            heading_degrees=data.pop("heading_degrees", None),
            field_of_view_degrees=data.pop("field_of_view_degrees", None),
            latitude=data.pop("latitude", None),
            longitude=data.pop("longitude", None),
            created_at=now,
            updated_at=now,
        )
        if data:
            raise ValidationError(f"Campos desconhecidos: {', '.join(sorted(data))}.")
        camera._validate()
        return camera

    def update(self, changes: dict[str, Any], now: datetime) -> None:
        unknown = set(changes) - CAMERA_EDITABLE_FIELDS
        if unknown:
            raise ValidationError(f"Campos não editáveis: {', '.join(sorted(unknown))}.")
        for name, value in changes.items():
            if name == "camera_type":
                value = CameraType(value)
            elif name == "status":
                value = CameraStatus(value)
            setattr(self, name, value)
        self._validate()
        self.updated_at = now

    def set_credentials(self, credentials: CameraCredentials | None, now: datetime) -> None:
        if credentials is not None:
            credentials.username = credentials.username.strip()
            if not credentials.username or len(credentials.username) > MAX_USERNAME_LENGTH:
                raise ValidationError("Usuário da câmera inválido.")
        self.credentials = credentials
        self.updated_at = now

    def _validate(self) -> None:
        self.name = clean_name(self.name, "da câmera")
        self.stream_url = validate_stream_url(self.stream_url)
        if self.heading_degrees is not None and not 0 <= self.heading_degrees < 360:
            raise ValidationError("A direção (heading) deve estar entre 0 e 360 graus.")
        if self.field_of_view_degrees is not None and not 0 < self.field_of_view_degrees <= 360:
            raise ValidationError("O campo de visão deve estar entre 0 e 360 graus.")
        validate_coordinates(self.latitude, self.longitude)
