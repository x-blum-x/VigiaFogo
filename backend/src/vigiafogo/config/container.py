"""Montagem das dependências: único lugar que decide qual adaptador implementa cada porta."""

from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import Engine
from sqlalchemy.orm import sessionmaker

from vigiafogo.adapters.outbound.persistence.database import make_engine, make_session_factory
from vigiafogo.adapters.outbound.persistence.health import SqlAlchemyHealthCheck
from vigiafogo.adapters.outbound.persistence.repositories import SqlAlchemyUnitOfWork
from vigiafogo.adapters.outbound.security.cipher import FernetCipher
from vigiafogo.adapters.outbound.security.passwords import Argon2PasswordHasher
from vigiafogo.adapters.outbound.security.tokens import (
    JwtAccessTokenService,
    OpaqueRefreshTokenGenerator,
    SystemClock,
)
from vigiafogo.adapters.outbound.stubs.notifier import LoggingInvitationNotifier
from vigiafogo.application.ports.security import Clock
from vigiafogo.application.use_cases.auth import (
    AuthDeps,
    GetAuthenticatedUser,
    Login,
    Logout,
    RefreshSession,
    RegisterUser,
)
from vigiafogo.application.use_cases.check_health import CheckHealth
from vigiafogo.application.use_cases.collaborators import (
    AcceptInvitation,
    CollaboratorDeps,
    GetCollaborator,
    InviteCollaborator,
    ListCollaborators,
    ListPendingInvitations,
    RemoveCollaborator,
    RevokeInvitation,
    SetCameraAccess,
    SetFarmAccess,
)
from vigiafogo.application.use_cases.farms import (
    CreateCamera,
    CreateFarm,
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
from vigiafogo.application.use_cases.plans import (
    ArchivePlan,
    CreatePlan,
    GetMySubscription,
    GetPlan,
    ListAllPlans,
    ListPublicPlans,
    PlanDeps,
    PromoteToAdmin,
    RestorePlan,
    SeedPlans,
    UpdatePlan,
)
from vigiafogo.config.settings import Settings


@dataclass
class Container:
    settings: Settings
    engine: Engine
    session_factory: sessionmaker
    auth: AuthDeps
    plans: PlanDeps
    farms: FarmDeps
    collaborators: CollaboratorDeps
    _login: Login | None = field(default=None, init=False)

    def check_health(self) -> CheckHealth:
        return CheckHealth(SqlAlchemyHealthCheck(self.engine))

    def register_user(self) -> RegisterUser:
        return RegisterUser(self.auth)

    def login(self) -> Login:
        # Reaproveita a instância: o construtor calcula um hash argon2 de referência.
        if self._login is None:
            self._login = Login(self.auth)
        return self._login

    def refresh_session(self) -> RefreshSession:
        return RefreshSession(self.auth)

    def logout(self) -> Logout:
        return Logout(self.auth)

    def get_authenticated_user(self) -> GetAuthenticatedUser:
        return GetAuthenticatedUser(self.auth)

    # --- planos e assinatura ---
    def list_public_plans(self) -> ListPublicPlans:
        return ListPublicPlans(self.plans)

    def list_all_plans(self) -> ListAllPlans:
        return ListAllPlans(self.plans)

    def get_plan(self) -> GetPlan:
        return GetPlan(self.plans)

    def create_plan(self) -> CreatePlan:
        return CreatePlan(self.plans)

    def update_plan(self) -> UpdatePlan:
        return UpdatePlan(self.plans)

    def archive_plan(self) -> ArchivePlan:
        return ArchivePlan(self.plans)

    def restore_plan(self) -> RestorePlan:
        return RestorePlan(self.plans)

    def get_my_subscription(self) -> GetMySubscription:
        return GetMySubscription(self.plans)

    def seed_plans(self) -> SeedPlans:
        return SeedPlans(self.plans)

    def promote_to_admin(self) -> PromoteToAdmin:
        return PromoteToAdmin(self.plans)

    # --- fazendas e câmeras ---
    def create_farm(self) -> CreateFarm:
        return CreateFarm(self.farms)

    def list_my_farms(self) -> ListMyFarms:
        return ListMyFarms(self.farms)

    def get_farm(self) -> GetFarm:
        return GetFarm(self.farms)

    def update_farm(self) -> UpdateFarm:
        return UpdateFarm(self.farms)

    def delete_farm(self) -> DeleteFarm:
        return DeleteFarm(self.farms)

    def create_camera(self) -> CreateCamera:
        return CreateCamera(self.farms)

    def list_farm_cameras(self) -> ListFarmCameras:
        return ListFarmCameras(self.farms)

    def get_camera(self) -> GetCamera:
        return GetCamera(self.farms)

    def update_camera(self) -> UpdateCamera:
        return UpdateCamera(self.farms)

    def delete_camera(self) -> DeleteCamera:
        return DeleteCamera(self.farms)

    def get_my_usage(self) -> GetMyUsage:
        return GetMyUsage(self.farms)

    # --- colaboradores ---
    def invite_collaborator(self) -> InviteCollaborator:
        return InviteCollaborator(self.collaborators)

    def list_pending_invitations(self) -> ListPendingInvitations:
        return ListPendingInvitations(self.collaborators)

    def revoke_invitation(self) -> RevokeInvitation:
        return RevokeInvitation(self.collaborators)

    def accept_invitation(self) -> AcceptInvitation:
        return AcceptInvitation(self.collaborators)

    def list_collaborators(self) -> ListCollaborators:
        return ListCollaborators(self.collaborators)

    def get_collaborator(self) -> GetCollaborator:
        return GetCollaborator(self.collaborators)

    def remove_collaborator(self) -> RemoveCollaborator:
        return RemoveCollaborator(self.collaborators)

    def set_farm_access(self) -> SetFarmAccess:
        return SetFarmAccess(self.collaborators)

    def set_camera_access(self) -> SetCameraAccess:
        return SetCameraAccess(self.collaborators)

    def close(self) -> None:
        self.engine.dispose()


def build_container(settings: Settings, clock: Clock | None = None) -> Container:
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    clock = clock or SystemClock()

    def uow_factory() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(session_factory)

    auth = AuthDeps(
        uow_factory=uow_factory,
        clock=clock,
        hasher=Argon2PasswordHasher(),
        access_tokens=JwtAccessTokenService(
            settings.jwt_secret, timedelta(minutes=settings.access_token_ttl_minutes)
        ),
        refresh_tokens=OpaqueRefreshTokenGenerator(),
        refresh_ttl=timedelta(days=settings.refresh_token_ttl_days),
        default_plan_code=settings.default_plan_code,
    )
    plans = PlanDeps(
        uow_factory=uow_factory, clock=clock, default_plan_code=settings.default_plan_code
    )
    camera_key = settings.camera_credentials_key or FernetCipher.derive_key(
        settings.jwt_secret, "camera-credentials"
    )
    farms = FarmDeps(uow_factory=uow_factory, clock=clock, cipher=FernetCipher(camera_key))
    collaborators = CollaboratorDeps(
        uow_factory=uow_factory,
        clock=clock,
        tokens=OpaqueRefreshTokenGenerator(),
        notifier=LoggingInvitationNotifier(),
    )
    return Container(
        collaborators=collaborators,
        farms=farms,
        settings=settings,
        engine=engine,
        session_factory=session_factory,
        auth=auth,
        plans=plans,
    )
