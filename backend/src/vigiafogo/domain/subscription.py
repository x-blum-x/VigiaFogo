from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID, uuid4

from vigiafogo.domain.plan import Plan


class SubscriptionStatus(StrEnum):
    TRIALING = "trialing"
    ACTIVE = "active"
    CANCELED = "canceled"


@dataclass
class Subscription:
    """Liga o usuário titular a um plano.

    O preço é congelado no momento da contratação: editar o preço do plano não muda o valor
    de quem já assina. Os limites, por outro lado, são lidos do plano vigente."""

    id: UUID
    user_id: UUID
    plan_id: UUID
    status: SubscriptionStatus
    price_cents: int
    currency: str
    started_at: datetime
    trial_ends_at: datetime | None = None
    ended_at: datetime | None = None

    @classmethod
    def start(cls, *, user_id: UUID, plan: Plan, now: datetime) -> "Subscription":
        trial_ends_at = now + timedelta(days=plan.trial_days) if plan.trial_days else None
        return cls(
            id=uuid4(),
            user_id=user_id,
            plan_id=plan.id,
            status=SubscriptionStatus.TRIALING if trial_ends_at else SubscriptionStatus.ACTIVE,
            price_cents=plan.price_cents,
            currency=plan.currency,
            started_at=now,
            trial_ends_at=trial_ends_at,
        )

    @property
    def is_current(self) -> bool:
        return self.status is not SubscriptionStatus.CANCELED
