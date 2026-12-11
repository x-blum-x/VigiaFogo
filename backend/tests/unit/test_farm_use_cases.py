import pytest

from tests.unit.fakes import (
    FakeClock,
    InMemoryStore,
    make_auth_deps,
    make_farm_deps,
    make_plan_deps,
    seed_default_plans,
)
from vigiafogo.application.use_cases.auth import RegisterUser
from vigiafogo.application.use_cases.farms import (
    CreateCamera,
    CreateFarm,
    CredentialsInput,
    DeleteCamera,
    DeleteFarm,
    FarmDeps,
    GetCamera,
    GetFarm,
    GetMyUsage,
    ListFarmCameras,
    ListMyFarms,
    UpdateCamera,
    UpdateFarm,
)
from vigiafogo.application.use_cases.plans import UpdatePlan
from vigiafogo.domain.errors import (
    CameraNotFound,
    FarmNotFound,
    NoActiveSubscription,
    PlanLimitReached,
)
from vigiafogo.domain.user import User

FARM = {"name": "Boa Vista", "latitude": -15.6, "longitude": -56.1}


@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def deps(store: InMemoryStore, clock: FakeClock) -> FarmDeps:
    seed_default_plans(store, clock)
    return make_farm_deps(store, clock)


def _user(store: InMemoryStore, clock: FakeClock, email: str, plan: str = "standard") -> User:
    return RegisterUser(make_auth_deps(store, clock)).execute(
        email=email, name="X", password="senha-forte", plan_code=plan
    )


@pytest.fixture
def owner(deps: FarmDeps, store: InMemoryStore, clock: FakeClock) -> User:
    return _user(store, clock, "dono@vigia.com")


@pytest.fixture
def intruder(deps: FarmDeps, store: InMemoryStore, clock: FakeClock) -> User:
    return _user(store, clock, "outro@vigia.com")


def _camera(deps: FarmDeps, owner: User, farm_id, name: str = "Cam", **kw):
    data = {"name": name, "stream_url": "rtsp://10.0.0.5/s1"}
    return CreateCamera(deps).execute(actor=owner, farm_id=farm_id, data=data, **kw).camera


# --- fazendas -------------------------------------------------------------------


def test_owner_crud_farm(deps: FarmDeps, owner: User) -> None:
    created = CreateFarm(deps).execute(actor=owner, data=FARM).farm

    assert [v.farm.id for v in ListMyFarms(deps).execute(actor=owner)] == [created.id]
    UpdateFarm(deps).execute(actor=owner, farm_id=created.id, changes={"name": "Nova"})
    assert GetFarm(deps).execute(actor=owner, farm_id=created.id).farm.name == "Nova"

    DeleteFarm(deps).execute(actor=owner, farm_id=created.id)
    with pytest.raises(FarmNotFound):
        GetFarm(deps).execute(actor=owner, farm_id=created.id)


def test_other_user_sees_nothing_and_gets_not_found(
    deps: FarmDeps, owner: User, intruder: User
) -> None:
    farm = CreateFarm(deps).execute(actor=owner, data=FARM).farm
    camera = _camera(deps, owner, farm.id)

    assert ListMyFarms(deps).execute(actor=intruder) == []
    for call in (
        lambda: GetFarm(deps).execute(actor=intruder, farm_id=farm.id),
        lambda: UpdateFarm(deps).execute(actor=intruder, farm_id=farm.id, changes={"name": "x"}),
        lambda: DeleteFarm(deps).execute(actor=intruder, farm_id=farm.id),
        lambda: ListFarmCameras(deps).execute(actor=intruder, farm_id=farm.id),
        lambda: _camera(deps, intruder, farm.id),
    ):
        with pytest.raises(FarmNotFound):
            call()
    for call in (
        lambda: GetCamera(deps).execute(actor=intruder, camera_id=camera.id),
        lambda: UpdateCamera(deps).execute(actor=intruder, camera_id=camera.id, changes={}),
        lambda: DeleteCamera(deps).execute(actor=intruder, camera_id=camera.id),
    ):
        with pytest.raises(CameraNotFound):
            call()


# --- limites do plano -----------------------------------------------------------


def test_farm_limit_of_plan(deps: FarmDeps, owner: User) -> None:
    CreateFarm(deps).execute(actor=owner, data=FARM)  # Standard: 1 fazenda

    with pytest.raises(PlanLimitReached, match="1 fazenda"):
        CreateFarm(deps).execute(actor=owner, data=FARM)


def test_camera_limit_counts_all_farms_of_owner(
    deps: FarmDeps, store: InMemoryStore, clock: FakeClock
) -> None:
    owner = _user(store, clock, "medio@vigia.com", plan="medium")  # 3 fazendas, 12 câmeras
    farm_a = CreateFarm(deps).execute(actor=owner, data=FARM).farm
    farm_b = CreateFarm(deps).execute(actor=owner, data=FARM).farm
    for i in range(8):
        _camera(deps, owner, farm_a.id, name=f"A{i}")
    for i in range(4):
        _camera(deps, owner, farm_b.id, name=f"B{i}")

    with pytest.raises(PlanLimitReached):
        _camera(deps, owner, farm_b.id)

    usage = GetMyUsage(deps).execute(actor=owner)
    assert (usage.farms, usage.cameras) == (2, 12)


def test_deleting_frees_quota(deps: FarmDeps, owner: User) -> None:
    farm = CreateFarm(deps).execute(actor=owner, data=FARM).farm
    cameras = [_camera(deps, owner, farm.id, name=str(i)) for i in range(4)]
    with pytest.raises(PlanLimitReached):
        _camera(deps, owner, farm.id)

    DeleteCamera(deps).execute(actor=owner, camera_id=cameras[0].id)
    _camera(deps, owner, farm.id)


def test_unlimited_plan_limit(
    deps: FarmDeps, owner: User, store: InMemoryStore, clock: FakeClock
) -> None:
    admin = User.create(email="a@vigia.com", name="A", password_hash="h", now=clock.now())
    admin.is_admin = True
    standard = next(p for p in store.plans.values() if p.code == "standard")
    UpdatePlan(make_plan_deps(store, clock)).execute(
        actor=admin, plan_id=standard.id, changes={"max_farms": None}
    )

    for _ in range(5):
        CreateFarm(deps).execute(actor=owner, data=FARM)


def test_without_subscription_cannot_create(
    deps: FarmDeps, store: InMemoryStore, clock: FakeClock
) -> None:
    orphan = User.create(email="sem@vigia.com", name="S", password_hash="h", now=clock.now())
    with pytest.raises(NoActiveSubscription):
        CreateFarm(deps).execute(actor=orphan, data=FARM)


# --- câmeras --------------------------------------------------------------------


def test_camera_credentials_are_encrypted_and_patchable(
    deps: FarmDeps, owner: User, store: InMemoryStore
) -> None:
    farm = CreateFarm(deps).execute(actor=owner, data=FARM).farm
    camera = _camera(deps, owner, farm.id, credentials=CredentialsInput("admin", "s3nha"))

    stored = store.cameras[camera.id].credentials
    assert stored.username == "admin"
    assert stored.encrypted_password != "s3nha"
    assert deps.cipher.decrypt(stored.encrypted_password) == "s3nha"

    # Atualizar outro campo não mexe nas credenciais.
    UpdateCamera(deps).execute(actor=owner, camera_id=camera.id, changes={"name": "Nova"})
    assert store.cameras[camera.id].credentials == stored

    UpdateCamera(deps).execute(actor=owner, camera_id=camera.id, changes={}, credentials=None)
    assert store.cameras[camera.id].credentials is None


def test_delete_farm_removes_cameras(deps: FarmDeps, owner: User, store: InMemoryStore) -> None:
    farm = CreateFarm(deps).execute(actor=owner, data=FARM).farm
    _camera(deps, owner, farm.id)

    DeleteFarm(deps).execute(actor=owner, farm_id=farm.id)

    assert store.cameras == {}
    assert GetMyUsage(deps).execute(actor=owner).cameras == 0
