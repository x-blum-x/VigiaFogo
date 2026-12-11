from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from vigiafogo.application.ports.repositories import UnitOfWork
from vigiafogo.application.ports.security import (
    AccessTokenService,
    Clock,
    PasswordHasher,
    RefreshTokenGenerator,
)
from vigiafogo.domain.errors import (
    ConflictError,
    EmailAlreadyRegistered,
    InvalidCredentials,
    InvalidToken,
    PlanUnavailable,
    ValidationError,
)
from vigiafogo.domain.plan import Plan
from vigiafogo.domain.session import RefreshToken, TokenPair
from vigiafogo.domain.subscription import Subscription
from vigiafogo.domain.user import User, normalize_email, validate_password

UnitOfWorkFactory = Callable[[], UnitOfWork]


@dataclass(frozen=True)
class AuthDeps:
    uow_factory: UnitOfWorkFactory
    clock: Clock
    hasher: PasswordHasher
    access_tokens: AccessTokenService
    refresh_tokens: RefreshTokenGenerator
    refresh_ttl: timedelta
    default_plan_code: str = "standard"


def resolve_plan_for_signup(uow: UnitOfWork, code: str) -> Plan:
    plan = uow.plans.get_by_code(code.strip().lower())
    if plan is None or not plan.is_available_for_signup:
        raise PlanUnavailable()
    return plan


def _issue_pair(
    deps: AuthDeps, uow: UnitOfWork, user_id: UUID, family_id: UUID | None = None
) -> TokenPair:
    now = deps.clock.now()
    raw_refresh = deps.refresh_tokens.generate()
    uow.refresh_tokens.add(
        RefreshToken.issue(
            user_id=user_id,
            token_hash=deps.refresh_tokens.hash(raw_refresh),
            now=now,
            expires_at=now + deps.refresh_ttl,
            family_id=family_id,
        )
    )
    return TokenPair(
        access_token=deps.access_tokens.issue(user_id, now),
        refresh_token=raw_refresh,
        access_expires_in=deps.access_tokens.ttl_seconds,
    )


class RegisterUser:
    def __init__(self, deps: AuthDeps) -> None:
        self._deps = deps

    def execute(
        self, *, email: str, name: str, password: str, plan_code: str | None = None
    ) -> User:
        """Cria o usuário titular já com a assinatura do plano escolhido (ou do plano padrão)."""
        validate_password(password)
        email = normalize_email(email)
        now = self._deps.clock.now()
        with self._deps.uow_factory() as uow:
            plan = resolve_plan_for_signup(uow, plan_code or self._deps.default_plan_code)
            if uow.users.get_by_email(email) is not None:
                raise EmailAlreadyRegistered()
            user = User.create(
                email=email,
                name=name,
                password_hash=self._deps.hasher.hash(password),
                now=now,
            )
            try:
                uow.users.add(user)
                uow.subscriptions.add(Subscription.start(user_id=user.id, plan=plan, now=now))
                uow.commit()
            except ConflictError as exc:  # cadastro concorrente com o mesmo e-mail
                raise EmailAlreadyRegistered() from exc
        return user


class Login:
    def __init__(self, deps: AuthDeps) -> None:
        self._deps = deps
        # Hash de referência para gastar o mesmo tempo quando o e-mail não existe.
        self._dummy_hash = deps.hasher.hash("dummy-password-for-timing")

    def execute(self, *, email: str, password: str) -> TokenPair:
        try:
            email = normalize_email(email)
        except ValidationError as exc:
            raise InvalidCredentials() from exc

        with self._deps.uow_factory() as uow:
            user = uow.users.get_by_email(email)
            if user is None:
                self._deps.hasher.verify(self._dummy_hash, password)
                raise InvalidCredentials()
            if not self._deps.hasher.verify(user.password_hash, password) or not user.is_active:
                raise InvalidCredentials()

            if self._deps.hasher.needs_rehash(user.password_hash):
                user.password_hash = self._deps.hasher.hash(password)
                uow.users.save(user)

            pair = _issue_pair(self._deps, uow, user.id)
            uow.commit()
        return pair


class RefreshSession:
    """Troca um refresh token válido por um novo par (rotação).

    Se um token já usado/revogado for apresentado de novo, a família inteira é revogada:
    quem roubou e quem é legítimo precisam fazer login de novo.
    """

    def __init__(self, deps: AuthDeps) -> None:
        self._deps = deps

    def execute(self, *, refresh_token: str) -> TokenPair:
        now = self._deps.clock.now()
        with self._deps.uow_factory() as uow:
            stored = uow.refresh_tokens.get_by_hash(self._deps.refresh_tokens.hash(refresh_token))
            if stored is None:
                raise InvalidToken()
            if stored.is_revoked:
                uow.refresh_tokens.revoke_family(stored.family_id, now)
                uow.commit()
                raise InvalidToken()
            if stored.is_expired(now):
                raise InvalidToken()

            user = uow.users.get_by_id(stored.user_id)
            if user is None or not user.is_active:
                uow.refresh_tokens.revoke_family(stored.family_id, now)
                uow.commit()
                raise InvalidToken()

            stored.revoke(now)
            uow.refresh_tokens.save(stored)
            pair = _issue_pair(self._deps, uow, user.id, family_id=stored.family_id)
            uow.commit()
        return pair


class Logout:
    """Revoga a sessão (família) do refresh token informado. Idempotente."""

    def __init__(self, deps: AuthDeps) -> None:
        self._deps = deps

    def execute(self, *, refresh_token: str) -> None:
        with self._deps.uow_factory() as uow:
            stored = uow.refresh_tokens.get_by_hash(self._deps.refresh_tokens.hash(refresh_token))
            if stored is not None:
                uow.refresh_tokens.revoke_family(stored.family_id, self._deps.clock.now())
                uow.commit()


class GetAuthenticatedUser:
    """Resolve o usuário dono de um access token."""

    def __init__(self, deps: AuthDeps) -> None:
        self._deps = deps

    def execute(self, *, access_token: str) -> User:
        user_id = self._deps.access_tokens.verify(access_token, self._deps.clock.now())
        with self._deps.uow_factory() as uow:
            user = uow.users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise InvalidToken()
        return user
