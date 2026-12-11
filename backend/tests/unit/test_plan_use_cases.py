import pytest

from tests.unit.fakes import (
    FakeClock,
    InMemoryStore,
    make_auth_deps,
    make_plan_deps,
    seed_default_plans,
)
from vigiafogo.application.use_cases.auth import RegisterUser
from vigiafogo.application.use_cases.plans import (
    ArchivePlan,
    CreatePlan,
    GetMySubscription,
    GetPlan,
    ListAllPlans,
    ListPublicPlans,
    PlanDeps,
    RestorePlan,
    SeedPlans,
    UpdatePlan,
)
from vigiafogo.config.default_plans import DEFAULT_PLANS
from vigiafogo.domain.errors import (
    ConflictError,
    PermissionDenied,
    PlanCodeAlreadyExists,
    PlanNotFound,
    PlanUnavailable,
)
from vigiafogo.domain.user import User


@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def deps(store: InMemoryStore, clock: FakeClock) -> PlanDeps:
    seed_default_plans(store, clock)
    return make_plan_deps(store, clock)


@pytest.fixture
def admin(clock: FakeClock) -> User:
    user = User.create(email="admin@vigia.com", name="Admin", password_hash="h", now=clock.now())
    user.is_admin = True
    return user


@pytest.fixture
def common_user(clock: FakeClock) -> User:
    return User.create(email="ana@vigia.com", name="Ana", password_hash="h", now=clock.now())


def _plan_id(deps: PlanDeps, code: str):
    root = User.create(
        email="root@vigia.com", name="Root", password_hash="h", now=FakeClock().now()
    )
    root.is_admin = True
    return next(p.id for p in ListAllPlans(deps).execute(actor=root) if p.code == code)


# --- carga inicial ------------------------------------------------------------


def test_seed_is_idempotent_and_keeps_admin_edits(deps: PlanDeps, admin: User) -> None:
    standard = _plan_id(deps, "standard")
    UpdatePlan(deps).execute(actor=admin, plan_id=standard, changes={"price_cents": 1})

    assert SeedPlans(deps).execute(DEFAULT_PLANS) == []
    assert GetPlan(deps).execute(plan_id=standard).price_cents == 1


def test_public_listing_is_ordered_and_hides_private_and_archived(
    deps: PlanDeps, admin: User
) -> None:
    assert [p.code for p in ListPublicPlans(deps).execute()] == [
        "standard",
        "medium",
        "premium",
        "envolve",
    ]

    UpdatePlan(deps).execute(
        actor=admin, plan_id=_plan_id(deps, "medium"), changes={"is_public": False}
    )
    ArchivePlan(deps).execute(actor=admin, plan_id=_plan_id(deps, "premium"))

    assert [p.code for p in ListPublicPlans(deps).execute()] == ["standard", "envolve"]
    assert len(ListAllPlans(deps).execute(actor=admin)) == 4


# --- permissões ---------------------------------------------------------------


def test_only_admin_can_manage_plans(deps: PlanDeps, common_user: User) -> None:
    plan_id = _plan_id(deps, "standard")
    with pytest.raises(PermissionDenied):
        ListAllPlans(deps).execute(actor=common_user)
    with pytest.raises(PermissionDenied):
        CreatePlan(deps).execute(actor=common_user, code="x", data={"name": "X", "price_cents": 1})
    with pytest.raises(PermissionDenied):
        UpdatePlan(deps).execute(actor=common_user, plan_id=plan_id, changes={"name": "Y"})
    with pytest.raises(PermissionDenied):
        ArchivePlan(deps).execute(actor=common_user, plan_id=plan_id)


# --- CRUD ---------------------------------------------------------------------


def test_create_plan_and_reject_duplicate_code(deps: PlanDeps, admin: User) -> None:
    data = {
        "name": "Enterprise",
        "description": "Sob medida",
        "icon": "building",
        "price_cents": 199900,
        "max_farms": None,
        "max_cameras": None,
        "max_collaborators": None,
        "features": ["Tudo ilimitado"],
        "is_public": False,
    }
    plan = CreatePlan(deps).execute(actor=admin, code="enterprise", data=data)

    assert GetPlan(deps).execute(plan_id=plan.id).name == "Enterprise"
    with pytest.raises(PlanCodeAlreadyExists):
        CreatePlan(deps).execute(actor=admin, code="ENTERPRISE", data=data)


def test_archive_and_restore(deps: PlanDeps, admin: User, common_user: User) -> None:
    plan_id = _plan_id(deps, "premium")
    ArchivePlan(deps).execute(actor=admin, plan_id=plan_id)

    with pytest.raises(PlanNotFound):
        GetPlan(deps).execute(plan_id=plan_id, actor=common_user)
    assert not GetPlan(deps).execute(plan_id=plan_id, actor=admin).is_active

    RestorePlan(deps).execute(actor=admin, plan_id=plan_id)
    assert GetPlan(deps).execute(plan_id=plan_id).is_active


def test_default_plan_cannot_be_archived(deps: PlanDeps, admin: User) -> None:
    with pytest.raises(ConflictError):
        ArchivePlan(deps).execute(actor=admin, plan_id=_plan_id(deps, "standard"))


# --- cadastro com plano ---------------------------------------------------------


def _register(store: InMemoryStore, clock: FakeClock, plan_code: str | None = None) -> User:
    return RegisterUser(make_auth_deps(store, clock)).execute(
        email="novo@vigia.com", name="Novo", password="senha-forte", plan_code=plan_code
    )


def test_register_subscribes_to_default_plan(
    deps: PlanDeps, store: InMemoryStore, clock: FakeClock
) -> None:
    user = _register(store, clock)

    view = GetMySubscription(deps).execute(actor=user)
    assert view.plan.code == "standard"
    assert view.subscription.price_cents == view.plan.price_cents


def test_register_with_chosen_plan_and_price_is_frozen(
    deps: PlanDeps, store: InMemoryStore, clock: FakeClock, admin: User
) -> None:
    user = _register(store, clock, plan_code="Premium")
    UpdatePlan(deps).execute(
        actor=admin, plan_id=_plan_id(deps, "premium"), changes={"price_cents": 1}
    )

    view = GetMySubscription(deps).execute(actor=user)
    assert view.plan.code == "premium"
    assert view.plan.price_cents == 1
    assert view.subscription.price_cents == 59900


@pytest.mark.parametrize("plan_code", ["nao-existe", "premium"])
def test_register_rejects_unknown_or_archived_plan(
    deps: PlanDeps, store: InMemoryStore, clock: FakeClock, admin: User, plan_code: str
) -> None:
    ArchivePlan(deps).execute(actor=admin, plan_id=_plan_id(deps, "premium"))

    with pytest.raises(PlanUnavailable):
        _register(store, clock, plan_code=plan_code)
    assert store.users == {}  # nada foi gravado


def test_contact_only_plan_cannot_be_subscribed(
    deps: PlanDeps, store: InMemoryStore, clock: FakeClock
) -> None:
    with pytest.raises(PlanUnavailable):
        _register(store, clock, plan_code="envolve")


def test_seed_sync_restores_catalog_values(deps: PlanDeps, admin: User) -> None:
    medium = _plan_id(deps, "medium")
    UpdatePlan(deps).execute(
        actor=admin,
        plan_id=medium,
        changes={"price_cents": 1, "is_highlighted": False, "max_cameras": 99},
    )
    ArchivePlan(deps).execute(actor=admin, plan_id=medium)

    assert SeedPlans(deps).execute(DEFAULT_PLANS) == []  # sem --sync, não mexe
    assert SeedPlans(deps).execute(DEFAULT_PLANS, sync=True) == [
        "standard",
        "medium",
        "premium",
        "envolve",
    ]

    plan = GetPlan(deps).execute(plan_id=medium)
    assert (plan.price_cents, plan.is_highlighted, plan.limits.max_cameras) == (24900, True, 12)
    assert plan.is_active
