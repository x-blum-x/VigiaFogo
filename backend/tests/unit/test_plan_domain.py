from datetime import UTC, datetime, timedelta

import pytest

from vigiafogo.domain.errors import ValidationError
from vigiafogo.domain.plan import BillingPeriod, Plan, PlanLimits
from vigiafogo.domain.subscription import Subscription, SubscriptionStatus

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _plan(**overrides) -> Plan:
    data = {"name": "Teste", "price_cents": 1000, "max_farms": 1, **overrides}
    return Plan.create(code=data.pop("code", "teste"), now=NOW, **data)


def test_create_normalizes_and_defaults() -> None:
    plan = _plan(code=" Teste-Pro ", currency="brl", features=[" a ", "", "b"], icon="  ")

    assert plan.code == "teste-pro"
    assert plan.currency == "BRL"
    assert plan.features == ["a", "b"]
    assert plan.icon is None
    assert plan.billing_period is BillingPeriod.MONTHLY
    assert plan.limits.max_cameras is None  # ilimitado
    assert plan.is_active


@pytest.mark.parametrize(
    "overrides",
    [
        {"code": "Com Espaço"},
        {"code": "-x"},
        {"name": "  "},
        {"price_cents": -1},
        {"price_cents": 10.5},
        {"currency": "REAL"},
        {"trial_days": 400},
        {"max_farms": -1},
        {"features": ["x"] * 21},
        {"campo_inventado": 1},
    ],
)
def test_create_rejects_invalid_data(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        _plan(**overrides)


def test_update_changes_only_given_fields() -> None:
    plan = _plan()
    later = NOW + timedelta(hours=1)

    plan.update({"price_cents": 2000, "max_farms": None, "billing_period": "yearly"}, later)

    assert plan.price_cents == 2000
    assert plan.limits.max_farms is None
    assert plan.billing_period is BillingPeriod.YEARLY
    assert plan.name == "Teste"
    assert plan.updated_at == later


def test_update_rejects_code_and_unknown_fields() -> None:
    plan = _plan()
    with pytest.raises(ValidationError):
        plan.update({"code": "outro"}, NOW)
    with pytest.raises(ValidationError):
        plan.update({"is_active": False}, NOW)  # use archive()


def test_limits_allow() -> None:
    limits = PlanLimits(max_farms=2, max_cameras=None, max_collaborators=0)

    assert limits.allows("max_farms", 1)
    assert not limits.allows("max_farms", 2)
    assert limits.allows("max_cameras", 10_000)
    assert not limits.allows("max_collaborators", 0)


def test_subscription_freezes_price_and_handles_trial() -> None:
    plan = _plan(trial_days=14)
    subscription = Subscription.start(user_id=plan.id, plan=plan, now=NOW)
    plan.update({"price_cents": 99999}, NOW)

    assert subscription.price_cents == 1000
    assert subscription.status is SubscriptionStatus.TRIALING
    assert subscription.trial_ends_at == NOW + timedelta(days=14)

    no_trial = Subscription.start(user_id=plan.id, plan=_plan(), now=NOW)
    assert no_trial.status is SubscriptionStatus.ACTIVE
    assert no_trial.trial_ends_at is None
