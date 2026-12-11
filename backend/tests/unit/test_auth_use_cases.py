from datetime import timedelta

import pytest

from tests.unit.fakes import FakeClock, InMemoryStore, make_auth_deps, seed_default_plans
from vigiafogo.application.use_cases.auth import (
    AuthDeps,
    GetAuthenticatedUser,
    Login,
    Logout,
    RefreshSession,
    RegisterUser,
)
from vigiafogo.domain.errors import (
    EmailAlreadyRegistered,
    InvalidCredentials,
    InvalidToken,
    ValidationError,
    WeakPassword,
)
from vigiafogo.domain.user import UserStatus


@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def deps(store: InMemoryStore, clock: FakeClock) -> AuthDeps:
    seed_default_plans(store, clock)
    return make_auth_deps(store, clock)


def register(deps: AuthDeps, email: str = "Ana@Fazenda.com", password: str = "senha-forte"):
    return RegisterUser(deps).execute(email=email, name="Ana", password=password)


# --- cadastro ---------------------------------------------------------------


def test_register_normalizes_email_and_hashes_password(deps: AuthDeps) -> None:
    user = register(deps)

    assert user.email == "ana@fazenda.com"
    assert user.password_hash != "senha-forte"
    assert user.status is UserStatus.ACTIVE


def test_register_rejects_duplicate_email_case_insensitive(deps: AuthDeps) -> None:
    register(deps)
    with pytest.raises(EmailAlreadyRegistered):
        register(deps, email="  ANA@fazenda.com ")


def test_register_rejects_short_password(deps: AuthDeps) -> None:
    with pytest.raises(WeakPassword):
        register(deps, password="curta")


def test_register_rejects_blank_name(deps: AuthDeps) -> None:
    with pytest.raises(ValidationError):
        RegisterUser(deps).execute(email="a@b.com", name="   ", password="senha-forte")


# --- login ------------------------------------------------------------------


def test_login_returns_token_pair(deps: AuthDeps) -> None:
    user = register(deps)
    pair = Login(deps).execute(email="ANA@fazenda.com", password="senha-forte")

    assert GetAuthenticatedUser(deps).execute(access_token=pair.access_token).id == user.id
    assert pair.refresh_token


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("ana@fazenda.com", "errada-123"),
        ("ninguem@fazenda.com", "senha-forte"),
        ("sem-arroba", "x"),
    ],
)
def test_login_rejects_bad_credentials(deps: AuthDeps, email: str, password: str) -> None:
    register(deps)
    with pytest.raises(InvalidCredentials):
        Login(deps).execute(email=email, password=password)


def test_login_rejects_disabled_user(deps: AuthDeps, store: InMemoryStore) -> None:
    user = register(deps)
    store.users[user.id].status = UserStatus.DISABLED

    with pytest.raises(InvalidCredentials):
        Login(deps).execute(email="ana@fazenda.com", password="senha-forte")


# --- refresh ----------------------------------------------------------------


def test_refresh_rotates_token(deps: AuthDeps) -> None:
    register(deps)
    first = Login(deps).execute(email="ana@fazenda.com", password="senha-forte")

    second = RefreshSession(deps).execute(refresh_token=first.refresh_token)

    assert second.refresh_token != first.refresh_token
    third = RefreshSession(deps).execute(refresh_token=second.refresh_token)
    assert third.refresh_token not in {first.refresh_token, second.refresh_token}


def test_reusing_rotated_token_revokes_whole_family(deps: AuthDeps) -> None:
    register(deps)
    first = Login(deps).execute(email="ana@fazenda.com", password="senha-forte")
    second = RefreshSession(deps).execute(refresh_token=first.refresh_token)

    with pytest.raises(InvalidToken):
        RefreshSession(deps).execute(refresh_token=first.refresh_token)  # reuso

    # O token legítimo mais recente também morre.
    with pytest.raises(InvalidToken):
        RefreshSession(deps).execute(refresh_token=second.refresh_token)


def test_reuse_does_not_affect_other_sessions(deps: AuthDeps) -> None:
    register(deps)
    login = Login(deps)
    session_a = login.execute(email="ana@fazenda.com", password="senha-forte")
    session_b = login.execute(email="ana@fazenda.com", password="senha-forte")
    RefreshSession(deps).execute(refresh_token=session_a.refresh_token)

    with pytest.raises(InvalidToken):
        RefreshSession(deps).execute(refresh_token=session_a.refresh_token)

    assert RefreshSession(deps).execute(refresh_token=session_b.refresh_token)


def test_refresh_rejects_expired_token(deps: AuthDeps, clock: FakeClock) -> None:
    register(deps)
    pair = Login(deps).execute(email="ana@fazenda.com", password="senha-forte")
    clock.advance(timedelta(days=7, seconds=1))

    with pytest.raises(InvalidToken):
        RefreshSession(deps).execute(refresh_token=pair.refresh_token)


def test_refresh_rejects_unknown_token(deps: AuthDeps) -> None:
    with pytest.raises(InvalidToken):
        RefreshSession(deps).execute(refresh_token="nao-existe")


# --- logout e token de acesso ----------------------------------------------


def test_logout_revokes_refresh_token(deps: AuthDeps) -> None:
    register(deps)
    pair = Login(deps).execute(email="ana@fazenda.com", password="senha-forte")

    Logout(deps).execute(refresh_token=pair.refresh_token)
    Logout(deps).execute(refresh_token=pair.refresh_token)  # idempotente

    with pytest.raises(InvalidToken):
        RefreshSession(deps).execute(refresh_token=pair.refresh_token)


def test_expired_access_token_is_rejected(deps: AuthDeps, clock: FakeClock) -> None:
    register(deps)
    pair = Login(deps).execute(email="ana@fazenda.com", password="senha-forte")
    clock.advance(timedelta(minutes=15))

    with pytest.raises(InvalidToken):
        GetAuthenticatedUser(deps).execute(access_token=pair.access_token)
