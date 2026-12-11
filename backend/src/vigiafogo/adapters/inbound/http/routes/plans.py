from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field

from vigiafogo.adapters.inbound.http.dependencies import ContainerDep, CurrentUser, OptionalUser
from vigiafogo.application.use_cases.plans import SubscriptionView, require_admin
from vigiafogo.domain.plan import Plan

router = APIRouter()

BillingPeriodField = Literal["monthly", "yearly"]
Limit = int | None


# --- schemas ----------------------------------------------------------------


class PlanLimitsResponse(BaseModel):
    max_farms: Limit = Field(description="null = ilimitado")
    max_cameras: Limit = Field(description="null = ilimitado")
    max_collaborators: Limit = Field(description="null = ilimitado")


class PlanResponse(BaseModel):
    id: UUID
    code: str
    name: str
    description: str
    icon: str | None
    price_cents: int = Field(description="Preço em centavos (9900 = 99,00)")
    price: str = Field(description="Preço formatado em unidades da moeda, ex.: '99.00'")
    currency: str
    billing_period: BillingPeriodField
    trial_days: int
    limits: PlanLimitsResponse
    features: list[str]
    is_highlighted: bool
    contact_only: bool = Field(
        description="Plano consultivo: não é contratado no cadastro, só via especialista"
    )
    sort_order: int

    @classmethod
    def from_domain(cls, plan: Plan) -> "PlanResponse":
        return cls(
            id=plan.id,
            code=plan.code,
            name=plan.name,
            description=plan.description,
            icon=plan.icon,
            price_cents=plan.price_cents,
            price=f"{plan.price_cents // 100}.{plan.price_cents % 100:02d}",
            currency=plan.currency,
            billing_period=plan.billing_period.value,
            trial_days=plan.trial_days,
            limits=PlanLimitsResponse(
                max_farms=plan.limits.max_farms,
                max_cameras=plan.limits.max_cameras,
                max_collaborators=plan.limits.max_collaborators,
            ),
            features=plan.features,
            is_highlighted=plan.is_highlighted,
            contact_only=plan.contact_only,
            sort_order=plan.sort_order,
        )


class AdminPlanResponse(PlanResponse):
    is_public: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, plan: Plan) -> "AdminPlanResponse":
        return cls(
            **PlanResponse.from_domain(plan).model_dump(),
            is_public=plan.is_public,
            is_active=plan.is_active,
            created_at=plan.created_at,
            updated_at=plan.updated_at,
        )


class PlanCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        max_length=50,
        description="Identificador estável (letras minúsculas, números e hífens). Não muda depois.",
        examples=["enterprise"],
    )
    name: str = Field(max_length=100)
    description: str = Field(default="", max_length=1000)
    icon: str | None = Field(
        default=None, max_length=500, description="Nome do ícone (ex.: 'flame') ou URL de imagem"
    )
    price_cents: int = Field(ge=0)
    currency: str = Field(default="BRL", min_length=3, max_length=3)
    billing_period: BillingPeriodField = "monthly"
    trial_days: int = Field(default=0, ge=0, le=365)
    max_farms: Limit = Field(default=None, ge=0, description="null = ilimitado")
    max_cameras: Limit = Field(default=None, ge=0, description="null = ilimitado")
    max_collaborators: Limit = Field(default=None, ge=0, description="null = ilimitado")
    features: list[str] = Field(default_factory=list, max_length=20)
    is_public: bool = True
    is_highlighted: bool = False
    contact_only: bool = False
    sort_order: int = 0


class PlanUpdateRequest(BaseModel):
    """Atualização parcial: envie só o que quer mudar. Nos limites, `null` = ilimitado."""

    model_config = ConfigDict(extra="forbid")

    # Campos sem `| None` não aceitam null explícito; o default None só marca "não enviado".
    name: str = Field(default=None, max_length=100)
    description: str = Field(default=None, max_length=1000)
    icon: str | None = Field(default=None, max_length=500)
    price_cents: int = Field(default=None, ge=0)
    currency: str = Field(default=None, min_length=3, max_length=3)
    billing_period: BillingPeriodField = None
    trial_days: int = Field(default=None, ge=0, le=365)
    max_farms: Limit = Field(default=None, ge=0)
    max_cameras: Limit = Field(default=None, ge=0)
    max_collaborators: Limit = Field(default=None, ge=0)
    features: list[str] = Field(default=None, max_length=20)
    is_public: bool = None
    is_highlighted: bool = None
    contact_only: bool = None
    sort_order: int = None


class SubscriptionResponse(BaseModel):
    id: UUID
    status: str
    price_cents: int = Field(description="Preço congelado na contratação")
    currency: str
    started_at: datetime
    trial_ends_at: datetime | None
    plan: PlanResponse

    @classmethod
    def from_view(cls, view: SubscriptionView) -> "SubscriptionResponse":
        sub = view.subscription
        return cls(
            id=sub.id,
            status=sub.status.value,
            price_cents=sub.price_cents,
            currency=sub.currency,
            started_at=sub.started_at,
            trial_ends_at=sub.trial_ends_at,
            plan=PlanResponse.from_domain(view.plan),
        )


# --- vitrine (pública) --------------------------------------------------------


@router.get("/plans", response_model=list[PlanResponse], tags=["plans"])
def list_plans(container: ContainerDep) -> list[PlanResponse]:
    """Planos ativos e públicos, na ordem de exibição."""
    return [PlanResponse.from_domain(p) for p in container.list_public_plans().execute()]


@router.get("/plans/{plan_id}", response_model=PlanResponse, tags=["plans"])
def get_plan(plan_id: UUID, container: ContainerDep, actor: OptionalUser) -> PlanResponse:
    return PlanResponse.from_domain(container.get_plan().execute(plan_id=plan_id, actor=actor))


# --- assinatura do usuário ----------------------------------------------------


@router.get("/users/me/subscription", response_model=SubscriptionResponse, tags=["users"])
def my_subscription(container: ContainerDep, actor: CurrentUser) -> SubscriptionResponse:
    return SubscriptionResponse.from_view(container.get_my_subscription().execute(actor=actor))


# --- administração --------------------------------------------------------------


@router.get("/admin/plans", response_model=list[AdminPlanResponse], tags=["admin: plans"])
def admin_list_plans(container: ContainerDep, actor: CurrentUser) -> list[AdminPlanResponse]:
    """Todos os planos, inclusive privados e arquivados."""
    plans = container.list_all_plans().execute(actor=actor)
    return [AdminPlanResponse.from_domain(p) for p in plans]


@router.get("/admin/plans/{plan_id}", response_model=AdminPlanResponse, tags=["admin: plans"])
def admin_get_plan(plan_id: UUID, container: ContainerDep, actor: CurrentUser) -> AdminPlanResponse:
    require_admin(actor)
    return AdminPlanResponse.from_domain(container.get_plan().execute(plan_id=plan_id, actor=actor))


@router.post(
    "/admin/plans",
    status_code=status.HTTP_201_CREATED,
    response_model=AdminPlanResponse,
    tags=["admin: plans"],
)
def admin_create_plan(
    body: PlanCreateRequest, container: ContainerDep, actor: CurrentUser
) -> AdminPlanResponse:
    data = body.model_dump(exclude={"code"})
    plan = container.create_plan().execute(actor=actor, code=body.code, data=data)
    return AdminPlanResponse.from_domain(plan)


@router.patch("/admin/plans/{plan_id}", response_model=AdminPlanResponse, tags=["admin: plans"])
def admin_update_plan(
    plan_id: UUID, body: PlanUpdateRequest, container: ContainerDep, actor: CurrentUser
) -> AdminPlanResponse:
    changes = body.model_dump(exclude_unset=True)
    plan = container.update_plan().execute(actor=actor, plan_id=plan_id, changes=changes)
    return AdminPlanResponse.from_domain(plan)


@router.post(
    "/admin/plans/{plan_id}/archive", response_model=AdminPlanResponse, tags=["admin: plans"]
)
def admin_archive_plan(
    plan_id: UUID, container: ContainerDep, actor: CurrentUser
) -> AdminPlanResponse:
    """Tira da vitrine e bloqueia novas assinaturas; assinantes atuais não são afetados."""
    plan = container.archive_plan().execute(actor=actor, plan_id=plan_id)
    return AdminPlanResponse.from_domain(plan)


@router.post(
    "/admin/plans/{plan_id}/restore", response_model=AdminPlanResponse, tags=["admin: plans"]
)
def admin_restore_plan(
    plan_id: UUID, container: ContainerDep, actor: CurrentUser
) -> AdminPlanResponse:
    plan = container.restore_plan().execute(actor=actor, plan_id=plan_id)
    return AdminPlanResponse.from_domain(plan)
