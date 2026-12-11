from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from vigiafogo.application.ports.repositories import UnitOfWork
from vigiafogo.application.ports.security import Clock
from vigiafogo.application.use_cases.auth import UnitOfWorkFactory
from vigiafogo.domain.errors import (
    ConflictError,
    NotFoundError,
    PermissionDenied,
    PlanCodeAlreadyExists,
    PlanNotFound,
    SubscriptionNotFound,
)
from vigiafogo.domain.plan import EDITABLE_FIELDS, Plan
from vigiafogo.domain.subscription import Subscription
from vigiafogo.domain.user import User, normalize_email


@dataclass(frozen=True)
class PlanDeps:
    uow_factory: UnitOfWorkFactory
    clock: Clock
    default_plan_code: str


def require_admin(actor: User) -> None:
    if not actor.is_admin:
        raise PermissionDenied()


def _get_plan_or_404(uow: UnitOfWork, plan_id: UUID) -> Plan:
    plan = uow.plans.get_by_id(plan_id)
    if plan is None:
        raise PlanNotFound()
    return plan


# --- consulta pública -------------------------------------------------------


class ListPublicPlans:
    """Vitrine: planos ativos e públicos."""

    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self) -> list[Plan]:
        with self._deps.uow_factory() as uow:
            return uow.plans.list(include_inactive=False, include_private=False)


class GetPlan:
    """Planos ativos podem ser lidos por id (inclusive os fora da vitrine, via link direto).
    Arquivados só aparecem para administradores."""

    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self, *, plan_id: UUID, actor: User | None = None) -> Plan:
        with self._deps.uow_factory() as uow:
            plan = _get_plan_or_404(uow, plan_id)
        if not plan.is_active and not (actor and actor.is_admin):
            raise PlanNotFound()
        return plan


# --- administração ----------------------------------------------------------


class ListAllPlans:
    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User) -> list[Plan]:
        require_admin(actor)
        with self._deps.uow_factory() as uow:
            return uow.plans.list(include_inactive=True, include_private=True)


class CreatePlan:
    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, code: str, data: Mapping[str, Any]) -> Plan:
        require_admin(actor)
        plan = Plan.create(code=code, now=self._deps.clock.now(), **dict(data))
        with self._deps.uow_factory() as uow:
            if uow.plans.get_by_code(plan.code) is not None:
                raise PlanCodeAlreadyExists()
            uow.plans.add(plan)
            try:
                uow.commit()
            except ConflictError as exc:
                raise PlanCodeAlreadyExists() from exc
        return plan


class UpdatePlan:
    """Atualização parcial. Só os campos enviados mudam; `None` num limite = ilimitado.

    Mudanças de limite valem na hora para todos os assinantes; mudanças de preço só valem
    para novas assinaturas (o preço da assinatura é congelado na contratação)."""

    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, plan_id: UUID, changes: Mapping[str, Any]) -> Plan:
        require_admin(actor)
        with self._deps.uow_factory() as uow:
            plan = _get_plan_or_404(uow, plan_id)
            plan.update(dict(changes), self._deps.clock.now())
            uow.plans.save(plan)
            uow.commit()
        return plan


class ArchivePlan:
    """Tira o plano da vitrine e bloqueia novas assinaturas. Assinantes atuais continuam."""

    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, plan_id: UUID) -> Plan:
        require_admin(actor)
        with self._deps.uow_factory() as uow:
            plan = _get_plan_or_404(uow, plan_id)
            if plan.code == self._deps.default_plan_code:
                raise ConflictError("Este é o plano padrão do cadastro e não pode ser arquivado.")
            plan.archive(self._deps.clock.now())
            uow.plans.save(plan)
            uow.commit()
        return plan


class RestorePlan:
    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, plan_id: UUID) -> Plan:
        require_admin(actor)
        with self._deps.uow_factory() as uow:
            plan = _get_plan_or_404(uow, plan_id)
            plan.restore(self._deps.clock.now())
            uow.plans.save(plan)
            uow.commit()
        return plan


# --- assinatura -------------------------------------------------------------


@dataclass(frozen=True)
class SubscriptionView:
    subscription: Subscription
    plan: Plan


class GetMySubscription:
    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User) -> SubscriptionView:
        with self._deps.uow_factory() as uow:
            subscription = uow.subscriptions.get_current_for_user(actor.id)
            if subscription is None:
                raise SubscriptionNotFound()
            plan = _get_plan_or_404(uow, subscription.plan_id)
        return SubscriptionView(subscription=subscription, plan=plan)


# --- operações de linha de comando -------------------------------------------


class SeedPlans:
    """Insere os planos que ainda não existem (pelo código). Por padrão nunca sobrescreve
    edições do administrador, então pode rodar a cada subida da aplicação.

    Com `sync=True`, os planos do catálogo que já existem são reescritos com os valores do
    catálogo (uso explícito, via `seed-plans --sync`)."""

    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self, plans: Iterable[Mapping[str, Any]], *, sync: bool = False) -> list[str]:
        changed: list[str] = []
        now = self._deps.clock.now()
        with self._deps.uow_factory() as uow:
            for data in plans:
                data = dict(data)
                code = data.pop("code")
                existing = uow.plans.get_by_code(code)
                if existing is None:
                    uow.plans.add(Plan.create(code=code, now=now, **data))
                    changed.append(code)
                elif sync:
                    # Reescreve todos os campos editáveis, inclusive os omitidos no catálogo
                    # (que voltam ao valor padrão).
                    defaults = Plan.create(code=code, now=now, **data)
                    existing.update(
                        {
                            name: getattr(defaults.limits, name)
                            if name.startswith("max_")
                            else getattr(defaults, name)
                            for name in EDITABLE_FIELDS
                        },
                        now,
                    )
                    existing.restore(now)
                    uow.plans.save(existing)
                    changed.append(code)
            uow.commit()
        return changed


class PromoteToAdmin:
    def __init__(self, deps: PlanDeps) -> None:
        self._deps = deps

    def execute(self, *, email: str) -> User:
        with self._deps.uow_factory() as uow:
            user = uow.users.get_by_email(normalize_email(email))
            if user is None:
                raise NotFoundError("Usuário não encontrado.")
            user.is_admin = True
            uow.users.save(user)
            uow.commit()
        return user
