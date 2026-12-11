from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from vigiafogo.domain.errors import ValidationError

MAX_NAME_LENGTH = 120
MAX_DESCRIPTION_LENGTH = 1000


def validate_coordinates(latitude: float | None, longitude: float | None) -> None:
    if (latitude is None) != (longitude is None):
        raise ValidationError("Informe latitude e longitude juntas.")
    if latitude is not None and not -90 <= latitude <= 90:
        raise ValidationError("Latitude deve estar entre -90 e 90.")
    if longitude is not None and not -180 <= longitude <= 180:
        raise ValidationError("Longitude deve estar entre -180 e 180.")


def clean_name(name: str | None, what: str) -> str:
    name = (name or "").strip()
    if not name or len(name) > MAX_NAME_LENGTH:
        raise ValidationError(f"O nome {what} é obrigatório (até {MAX_NAME_LENGTH} caracteres).")
    return name


FARM_EDITABLE_FIELDS = frozenset({"name", "description", "latitude", "longitude"})


@dataclass
class Farm:
    id: UUID
    owner_id: UUID
    name: str
    description: str
    latitude: float
    longitude: float
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(
        cls,
        *,
        owner_id: UUID,
        name: str,
        latitude: float,
        longitude: float,
        now: datetime,
        description: str = "",
    ) -> "Farm":
        farm = cls(
            id=uuid4(),
            owner_id=owner_id,
            name=name,
            description=description,
            latitude=latitude,
            longitude=longitude,
            created_at=now,
            updated_at=now,
        )
        farm._validate()
        return farm

    def update(self, changes: dict[str, Any], now: datetime) -> None:
        unknown = set(changes) - FARM_EDITABLE_FIELDS
        if unknown:
            raise ValidationError(f"Campos não editáveis: {', '.join(sorted(unknown))}.")
        for name, value in changes.items():
            setattr(self, name, value)
        self._validate()
        self.updated_at = now

    def is_owned_by(self, user_id: UUID) -> bool:
        return self.owner_id == user_id

    def _validate(self) -> None:
        self.name = clean_name(self.name, "da fazenda")
        self.description = (self.description or "").strip()
        if len(self.description) > MAX_DESCRIPTION_LENGTH:
            raise ValidationError(f"Descrição com mais de {MAX_DESCRIPTION_LENGTH} caracteres.")
        if self.latitude is None or self.longitude is None:
            raise ValidationError("A localização (latitude e longitude) da fazenda é obrigatória.")
        validate_coordinates(self.latitude, self.longitude)
