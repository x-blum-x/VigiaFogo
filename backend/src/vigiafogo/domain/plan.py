import re
from dataclasses import dataclass, field, fields
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from vigiafogo.domain.errors import ValidationError

CODE_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
MAX_FEATURES = 20
MAX_FEATURE_LENGTH = 120
MAX_ICON_LENGTH = 500
MAX_DESCRIPTION_LENGTH = 1000


class BillingPeriod(StrEnum):
    MONTHLY = "monthly"
    YEARLY = "yearly"


@dataclass
class PlanLimits:
    """Limites do plano. None significa ilimitado."""

    max_farms: int | None
    max_cameras: int | None
    max_collaborators: int | None

    def validate(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            if value is not None and value < 0:
                raise ValidationError(f"{f.name} não pode ser negativo.")

    def allows(self, limit_name: str, current_count: int) -> bool:
        """True se ainda cabe mais um item além de `current_count`."""
        limit = getattr(self, limit_name)
        return limit is None or current_count < limit


# Campos que podem ser alterados depois da criação. `code` é imutável (é a identidade estável
# usada na carga inicial e em integrações).
EDITABLE_FIELDS = frozenset(
    {
        "name",
        "description",
        "icon",
        "price_cents",
        "currency",
        "billing_period",
        "trial_days",
        "max_farms",
        "max_cameras",
        "max_collaborators",
        "features",
        "is_public",
        "is_highlighted",
        "contact_only",
        "sort_order",
    }
)


@dataclass
class Plan:
    id: UUID
    code: str
    name: str
    description: str
    icon: str | None
    price_cents: int
    currency: str
    billing_period: BillingPeriod
    trial_days: int
    limits: PlanLimits
    features: list[str] = field(default_factory=list)
    is_public: bool = True
    is_highlighted: bool = False
    # Plano consultivo (ex.: "Envolve"): aparece na vitrine, mas não é contratado pelo app;
    # o cliente fala com um especialista.
    contact_only: bool = False
    is_active: bool = True
    sort_order: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def create(cls, *, code: str, now: datetime, **data: Any) -> "Plan":
        limits = PlanLimits(
            max_farms=data.pop("max_farms", None),
            max_cameras=data.pop("max_cameras", None),
            max_collaborators=data.pop("max_collaborators", None),
        )
        plan = cls(
            id=uuid4(),
            code=code.strip().lower(),
            name=data.pop("name"),
            description=data.pop("description", ""),
            icon=data.pop("icon", None),
            price_cents=data.pop("price_cents"),
            currency=data.pop("currency", "BRL"),
            billing_period=BillingPeriod(data.pop("billing_period", BillingPeriod.MONTHLY)),
            trial_days=data.pop("trial_days", 0),
            limits=limits,
            features=list(data.pop("features", [])),
            is_public=data.pop("is_public", True),
            is_highlighted=data.pop("is_highlighted", False),
            contact_only=data.pop("contact_only", False),
            sort_order=data.pop("sort_order", 0),
            created_at=now,
            updated_at=now,
        )
        if data:
            raise ValidationError(f"Campos desconhecidos: {', '.join(sorted(data))}.")
        plan._normalize_and_validate()
        return plan

    def update(self, changes: dict[str, Any], now: datetime) -> None:
        unknown = set(changes) - EDITABLE_FIELDS
        if unknown:
            raise ValidationError(f"Campos não editáveis: {', '.join(sorted(unknown))}.")
        for name, value in changes.items():
            if name in {"max_farms", "max_cameras", "max_collaborators"}:
                setattr(self.limits, name, value)
            elif name == "billing_period":
                self.billing_period = BillingPeriod(value)
            elif name == "features":
                self.features = list(value)
            else:
                setattr(self, name, value)
        self._normalize_and_validate()
        self.updated_at = now

    def archive(self, now: datetime) -> None:
        self.is_active = False
        self.updated_at = now

    def restore(self, now: datetime) -> None:
        self.is_active = True
        self.updated_at = now

    @property
    def is_available_for_signup(self) -> bool:
        return self.is_active and not self.contact_only

    def _normalize_and_validate(self) -> None:
        self.name = (self.name or "").strip()
        self.description = (self.description or "").strip()
        self.currency = (self.currency or "").strip().upper()
        self.icon = self.icon.strip() or None if self.icon else None
        self.features = [f.strip() for f in self.features if f and f.strip()]

        if not CODE_PATTERN.fullmatch(self.code) or len(self.code) > 50:
            raise ValidationError(
                "Código do plano inválido: use letras minúsculas, números e hífens (até 50)."
            )
        if not self.name or len(self.name) > 100:
            raise ValidationError("O nome do plano é obrigatório (até 100 caracteres).")
        if len(self.description) > MAX_DESCRIPTION_LENGTH:
            raise ValidationError(f"Descrição com mais de {MAX_DESCRIPTION_LENGTH} caracteres.")
        if self.icon and len(self.icon) > MAX_ICON_LENGTH:
            raise ValidationError(f"Ícone com mais de {MAX_ICON_LENGTH} caracteres.")
        if not isinstance(self.price_cents, int) or self.price_cents < 0:
            raise ValidationError("O preço deve ser um inteiro em centavos, maior ou igual a 0.")
        if not CURRENCY_PATTERN.fullmatch(self.currency):
            raise ValidationError("Moeda inválida: use o código ISO 4217 (ex.: BRL).")
        if self.trial_days < 0 or self.trial_days > 365:
            raise ValidationError("Dias de teste devem estar entre 0 e 365.")
        if len(self.features) > MAX_FEATURES:
            raise ValidationError(f"No máximo {MAX_FEATURES} itens de destaque.")
        if any(len(f) > MAX_FEATURE_LENGTH for f in self.features):
            raise ValidationError(f"Cada item de destaque tem até {MAX_FEATURE_LENGTH} caracteres.")
        self.limits.validate()
