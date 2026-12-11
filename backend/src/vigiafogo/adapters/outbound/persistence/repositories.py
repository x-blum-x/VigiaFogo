from datetime import datetime
from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from vigiafogo.adapters.outbound.persistence.models import (
    CameraAccessModel,
    CameraModel,
    CollaborationModel,
    FarmAccessModel,
    FarmModel,
    InvitationModel,
    PlanModel,
    RefreshTokenModel,
    SubscriptionModel,
    UserModel,
)
from vigiafogo.domain.camera import Camera, CameraCredentials, CameraStatus, CameraType
from vigiafogo.domain.collaboration import Collaboration, Grants, Invitation, InvitationStatus
from vigiafogo.domain.errors import ConflictError
from vigiafogo.domain.farm import Farm
from vigiafogo.domain.plan import BillingPeriod, Plan, PlanLimits
from vigiafogo.domain.session import RefreshToken
from vigiafogo.domain.subscription import Subscription, SubscriptionStatus
from vigiafogo.domain.user import User, UserStatus


def _user_to_domain(row: UserModel) -> User:
    return User(
        id=row.id,
        email=row.email,
        name=row.name,
        password_hash=row.password_hash,
        status=UserStatus(row.status),
        created_at=row.created_at,
        is_admin=row.is_admin,
    )


def _token_to_domain(row: RefreshTokenModel) -> RefreshToken:
    return RefreshToken(
        id=row.id,
        user_id=row.user_id,
        family_id=row.family_id,
        token_hash=row.token_hash,
        expires_at=row.expires_at,
        created_at=row.created_at,
        revoked_at=row.revoked_at,
    )


class SqlAlchemyUserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user: User) -> None:
        self._session.add(
            UserModel(
                id=user.id,
                email=user.email,
                name=user.name,
                password_hash=user.password_hash,
                status=user.status.value,
                created_at=user.created_at,
                is_admin=user.is_admin,
            )
        )

    def get_by_id(self, user_id: UUID) -> User | None:
        row = self._session.get(UserModel, user_id)
        return _user_to_domain(row) if row else None

    def get_by_email(self, email: str) -> User | None:
        row = self._session.scalar(select(UserModel).where(UserModel.email == email))
        return _user_to_domain(row) if row else None

    def save(self, user: User) -> None:
        row = self._session.get(UserModel, user.id)
        if row is None:
            raise LookupError(f"Usuário {user.id} não existe")
        row.email = user.email
        row.name = user.name
        row.password_hash = user.password_hash
        row.status = user.status.value
        row.is_admin = user.is_admin


class SqlAlchemyRefreshTokenRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, token: RefreshToken) -> None:
        self._session.add(
            RefreshTokenModel(
                id=token.id,
                user_id=token.user_id,
                family_id=token.family_id,
                token_hash=token.token_hash,
                expires_at=token.expires_at,
                created_at=token.created_at,
                revoked_at=token.revoked_at,
            )
        )

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        row = self._session.scalar(
            select(RefreshTokenModel).where(RefreshTokenModel.token_hash == token_hash)
        )
        return _token_to_domain(row) if row else None

    def save(self, token: RefreshToken) -> None:
        row = self._session.get(RefreshTokenModel, token.id)
        if row is None:
            raise LookupError(f"Refresh token {token.id} não existe")
        row.revoked_at = token.revoked_at

    def revoke_family(self, family_id: UUID, now: datetime) -> None:
        self._session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.family_id == family_id)
            .where(RefreshTokenModel.revoked_at.is_(None))
            .values(revoked_at=now)
        )


_PLAN_COLUMNS = (
    "code",
    "name",
    "description",
    "icon",
    "price_cents",
    "currency",
    "trial_days",
    "is_public",
    "is_highlighted",
    "contact_only",
    "is_active",
    "sort_order",
    "created_at",
    "updated_at",
)
_LIMIT_COLUMNS = ("max_farms", "max_cameras", "max_collaborators")


def _plan_to_domain(row: PlanModel) -> Plan:
    return Plan(
        id=row.id,
        billing_period=BillingPeriod(row.billing_period),
        limits=PlanLimits(**{c: getattr(row, c) for c in _LIMIT_COLUMNS}),
        features=list(row.features or []),
        **{c: getattr(row, c) for c in _PLAN_COLUMNS},
    )


def _copy_plan_to_row(plan: Plan, row: PlanModel) -> None:
    for column in _PLAN_COLUMNS:
        setattr(row, column, getattr(plan, column))
    for column in _LIMIT_COLUMNS:
        setattr(row, column, getattr(plan.limits, column))
    row.billing_period = plan.billing_period.value
    row.features = list(plan.features)


class SqlAlchemyPlanRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, plan: Plan) -> None:
        row = PlanModel(id=plan.id)
        _copy_plan_to_row(plan, row)
        self._session.add(row)

    def get_by_id(self, plan_id: UUID) -> Plan | None:
        row = self._session.get(PlanModel, plan_id)
        return _plan_to_domain(row) if row else None

    def get_by_code(self, code: str) -> Plan | None:
        row = self._session.scalar(select(PlanModel).where(PlanModel.code == code))
        return _plan_to_domain(row) if row else None

    def list(self, *, include_inactive: bool, include_private: bool) -> list[Plan]:
        query = select(PlanModel).order_by(
            PlanModel.sort_order, PlanModel.price_cents, PlanModel.name
        )
        if not include_inactive:
            query = query.where(PlanModel.is_active.is_(True))
        if not include_private:
            query = query.where(PlanModel.is_public.is_(True))
        return [_plan_to_domain(row) for row in self._session.scalars(query)]

    def save(self, plan: Plan) -> None:
        row = self._session.get(PlanModel, plan.id)
        if row is None:
            raise LookupError(f"Plano {plan.id} não existe")
        _copy_plan_to_row(plan, row)


def _subscription_to_domain(row: SubscriptionModel) -> Subscription:
    return Subscription(
        id=row.id,
        user_id=row.user_id,
        plan_id=row.plan_id,
        status=SubscriptionStatus(row.status),
        price_cents=row.price_cents,
        currency=row.currency,
        started_at=row.started_at,
        trial_ends_at=row.trial_ends_at,
        ended_at=row.ended_at,
    )


def _flush(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError() from exc


class SqlAlchemySubscriptionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, subscription: Subscription) -> None:
        # Sem relationship() o SQLAlchemy não sabe que o usuário precisa ser inserido antes;
        # gravamos o que está pendente para a FK user_id já encontrar a linha.
        _flush(self._session)
        self._session.add(
            SubscriptionModel(
                id=subscription.id,
                user_id=subscription.user_id,
                plan_id=subscription.plan_id,
                status=subscription.status.value,
                price_cents=subscription.price_cents,
                currency=subscription.currency,
                started_at=subscription.started_at,
                trial_ends_at=subscription.trial_ends_at,
                ended_at=subscription.ended_at,
            )
        )

    def get_current_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Subscription | None:
        query = (
            select(SubscriptionModel)
            .where(SubscriptionModel.user_id == user_id)
            .where(SubscriptionModel.status != SubscriptionStatus.CANCELED.value)
            .order_by(SubscriptionModel.started_at.desc())
            .limit(1)
        )
        if for_update:
            query = query.with_for_update()  # SELECT ... FOR UPDATE no Postgres; no-op no SQLite
        row = self._session.scalar(query)
        return _subscription_to_domain(row) if row else None


_FARM_COLUMNS = (
    "owner_id",
    "name",
    "description",
    "latitude",
    "longitude",
    "created_at",
    "updated_at",
)


class SqlAlchemyFarmRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: FarmModel) -> Farm:
        return Farm(id=row.id, **{c: getattr(row, c) for c in _FARM_COLUMNS})

    def add(self, farm: Farm) -> None:
        self._session.add(FarmModel(id=farm.id, **{c: getattr(farm, c) for c in _FARM_COLUMNS}))

    def get_by_id(self, farm_id: UUID) -> Farm | None:
        row = self._session.get(FarmModel, farm_id)
        return self._to_domain(row) if row else None

    def list_by_owner(self, owner_id: UUID) -> list[Farm]:
        rows = self._session.scalars(
            select(FarmModel)
            .where(FarmModel.owner_id == owner_id)
            .order_by(FarmModel.name, FarmModel.created_at)
        )
        return [self._to_domain(row) for row in rows]

    def count_by_owner(self, owner_id: UUID) -> int:
        return self._session.scalar(
            select(func.count()).select_from(FarmModel).where(FarmModel.owner_id == owner_id)
        )

    def save(self, farm: Farm) -> None:
        row = self._session.get(FarmModel, farm.id)
        if row is None:
            raise LookupError(f"Fazenda {farm.id} não existe")
        for column in _FARM_COLUMNS:
            setattr(row, column, getattr(farm, column))

    def delete(self, farm_id: UUID) -> None:
        # Apaga dependentes explicitamente além do ON DELETE CASCADE, para não depender do banco.
        camera_ids = select(CameraModel.id).where(CameraModel.farm_id == farm_id)
        self._session.execute(
            delete(CameraAccessModel).where(CameraAccessModel.camera_id.in_(camera_ids))
        )
        self._session.execute(delete(FarmAccessModel).where(FarmAccessModel.farm_id == farm_id))
        self._session.execute(delete(CameraModel).where(CameraModel.farm_id == farm_id))
        self._session.execute(delete(FarmModel).where(FarmModel.id == farm_id))


_CAMERA_COLUMNS = (
    "farm_id",
    "name",
    "stream_url",
    "heading_degrees",
    "field_of_view_degrees",
    "latitude",
    "longitude",
    "created_at",
    "updated_at",
)


class SqlAlchemyCameraRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: CameraModel) -> Camera:
        credentials = (
            CameraCredentials(username=row.username, encrypted_password=row.encrypted_password)
            if row.username and row.encrypted_password
            else None
        )
        return Camera(
            id=row.id,
            camera_type=CameraType(row.camera_type),
            status=CameraStatus(row.status),
            credentials=credentials,
            **{c: getattr(row, c) for c in _CAMERA_COLUMNS},
        )

    @staticmethod
    def _copy_to_row(camera: Camera, row: CameraModel) -> None:
        for column in _CAMERA_COLUMNS:
            setattr(row, column, getattr(camera, column))
        row.camera_type = camera.camera_type.value
        row.status = camera.status.value
        row.username = camera.credentials.username if camera.credentials else None
        row.encrypted_password = (
            camera.credentials.encrypted_password if camera.credentials else None
        )

    def add(self, camera: Camera) -> None:
        row = CameraModel(id=camera.id)
        self._copy_to_row(camera, row)
        self._session.add(row)

    def get_by_id(self, camera_id: UUID) -> Camera | None:
        row = self._session.get(CameraModel, camera_id)
        return self._to_domain(row) if row else None

    def list_by_farm(self, farm_id: UUID) -> list[Camera]:
        rows = self._session.scalars(
            select(CameraModel)
            .where(CameraModel.farm_id == farm_id)
            .order_by(CameraModel.name, CameraModel.created_at)
        )
        return [self._to_domain(row) for row in rows]

    def count_by_farm(self, farm_id: UUID) -> int:
        return self._session.scalar(
            select(func.count()).select_from(CameraModel).where(CameraModel.farm_id == farm_id)
        )

    def count_by_owner(self, owner_id: UUID) -> int:
        return self._session.scalar(
            select(func.count())
            .select_from(CameraModel)
            .join(FarmModel, FarmModel.id == CameraModel.farm_id)
            .where(FarmModel.owner_id == owner_id)
        )

    def save(self, camera: Camera) -> None:
        row = self._session.get(CameraModel, camera.id)
        if row is None:
            raise LookupError(f"Câmera {camera.id} não existe")
        self._copy_to_row(camera, row)

    def delete(self, camera_id: UUID) -> None:
        self._session.execute(
            delete(CameraAccessModel).where(CameraAccessModel.camera_id == camera_id)
        )
        self._session.execute(delete(CameraModel).where(CameraModel.id == camera_id))


class SqlAlchemyInvitationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: InvitationModel) -> Invitation:
        return Invitation(
            id=row.id,
            owner_id=row.owner_id,
            email=row.email,
            token_hash=row.token_hash,
            status=InvitationStatus(row.status),
            expires_at=row.expires_at,
            created_at=row.created_at,
            farm_ids=[UUID(x) for x in row.farm_ids or []],
            camera_ids=[UUID(x) for x in row.camera_ids or []],
            accepted_at=row.accepted_at,
            accepted_by=row.accepted_by,
        )

    @staticmethod
    def _copy_to_row(invitation: Invitation, row: InvitationModel) -> None:
        row.owner_id = invitation.owner_id
        row.email = invitation.email
        row.token_hash = invitation.token_hash
        row.status = invitation.status.value
        row.expires_at = invitation.expires_at
        row.created_at = invitation.created_at
        row.farm_ids = [str(x) for x in invitation.farm_ids]
        row.camera_ids = [str(x) for x in invitation.camera_ids]
        row.accepted_at = invitation.accepted_at
        row.accepted_by = invitation.accepted_by

    def add(self, invitation: Invitation) -> None:
        row = InvitationModel(id=invitation.id)
        self._copy_to_row(invitation, row)
        self._session.add(row)

    def get_by_id(self, invitation_id: UUID) -> Invitation | None:
        row = self._session.get(InvitationModel, invitation_id)
        return self._to_domain(row) if row else None

    def get_by_token_hash(self, token_hash: str) -> Invitation | None:
        row = self._session.scalar(
            select(InvitationModel).where(InvitationModel.token_hash == token_hash)
        )
        return self._to_domain(row) if row else None

    def list_open_by_owner(self, owner_id: UUID, now: datetime) -> list[Invitation]:
        rows = self._session.scalars(
            select(InvitationModel)
            .where(InvitationModel.owner_id == owner_id)
            .where(InvitationModel.status == InvitationStatus.PENDING.value)
            .where(InvitationModel.expires_at > now)
            .order_by(InvitationModel.created_at)
        )
        return [self._to_domain(row) for row in rows]

    def save(self, invitation: Invitation) -> None:
        row = self._session.get(InvitationModel, invitation.id)
        if row is None:
            raise LookupError(f"Convite {invitation.id} não existe")
        self._copy_to_row(invitation, row)


class SqlAlchemyCollaborationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: CollaborationModel) -> Collaboration:
        return Collaboration(
            id=row.id,
            owner_id=row.owner_id,
            collaborator_id=row.collaborator_id,
            created_at=row.created_at,
        )

    def add(self, collaboration: Collaboration) -> None:
        _flush(self._session)  # garante que o usuário recém-criado já foi gravado
        self._session.add(
            CollaborationModel(
                id=collaboration.id,
                owner_id=collaboration.owner_id,
                collaborator_id=collaboration.collaborator_id,
                created_at=collaboration.created_at,
            )
        )

    def get(self, owner_id: UUID, collaborator_id: UUID) -> Collaboration | None:
        row = self._session.scalar(
            select(CollaborationModel)
            .where(CollaborationModel.owner_id == owner_id)
            .where(CollaborationModel.collaborator_id == collaborator_id)
        )
        return self._to_domain(row) if row else None

    def list_by_owner(self, owner_id: UUID) -> list[Collaboration]:
        rows = self._session.scalars(
            select(CollaborationModel)
            .where(CollaborationModel.owner_id == owner_id)
            .order_by(CollaborationModel.created_at)
        )
        return [self._to_domain(row) for row in rows]

    def count_by_owner(self, owner_id: UUID) -> int:
        return self._session.scalar(
            select(func.count())
            .select_from(CollaborationModel)
            .where(CollaborationModel.owner_id == owner_id)
        )

    def delete(self, owner_id: UUID, collaborator_id: UUID) -> None:
        self._session.execute(
            delete(CollaborationModel)
            .where(CollaborationModel.owner_id == owner_id)
            .where(CollaborationModel.collaborator_id == collaborator_id)
        )


class SqlAlchemyAccessGrantRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def _farm_row(self, farm_id: UUID, user_id: UUID) -> FarmAccessModel | None:
        return self._session.scalar(
            select(FarmAccessModel)
            .where(FarmAccessModel.farm_id == farm_id)
            .where(FarmAccessModel.user_id == user_id)
        )

    def _camera_row(self, camera_id: UUID, user_id: UUID) -> CameraAccessModel | None:
        return self._session.scalar(
            select(CameraAccessModel)
            .where(CameraAccessModel.camera_id == camera_id)
            .where(CameraAccessModel.user_id == user_id)
        )

    def grant_farm(self, *, farm_id: UUID, user_id: UUID, now: datetime) -> None:
        _flush(self._session)
        if self._farm_row(farm_id, user_id) is None:
            self._session.add(
                FarmAccessModel(id=uuid4(), farm_id=farm_id, user_id=user_id, granted_at=now)
            )

    def revoke_farm(self, *, farm_id: UUID, user_id: UUID) -> None:
        self._session.execute(
            delete(FarmAccessModel)
            .where(FarmAccessModel.farm_id == farm_id)
            .where(FarmAccessModel.user_id == user_id)
        )

    def grant_camera(self, *, camera_id: UUID, user_id: UUID, now: datetime) -> None:
        _flush(self._session)
        if self._camera_row(camera_id, user_id) is None:
            self._session.add(
                CameraAccessModel(id=uuid4(), camera_id=camera_id, user_id=user_id, granted_at=now)
            )

    def revoke_camera(self, *, camera_id: UUID, user_id: UUID) -> None:
        self._session.execute(
            delete(CameraAccessModel)
            .where(CameraAccessModel.camera_id == camera_id)
            .where(CameraAccessModel.user_id == user_id)
        )

    def has_farm_access(self, *, farm_id: UUID, user_id: UUID) -> bool:
        return self._farm_row(farm_id, user_id) is not None

    def has_camera_access(self, *, camera_id: UUID, user_id: UUID) -> bool:
        return self._camera_row(camera_id, user_id) is not None

    def grants_for_user(self, user_id: UUID) -> Grants:
        farm_ids = self._session.scalars(
            select(FarmAccessModel.farm_id).where(FarmAccessModel.user_id == user_id)
        )
        camera_ids = self._session.scalars(
            select(CameraAccessModel.camera_id).where(CameraAccessModel.user_id == user_id)
        )
        return Grants(farm_ids=frozenset(farm_ids), camera_ids=frozenset(camera_ids))

    def _owner_farm_ids(self, owner_id: UUID):
        return select(FarmModel.id).where(FarmModel.owner_id == owner_id)

    def _owner_camera_ids(self, owner_id: UUID):
        return select(CameraModel.id).where(CameraModel.farm_id.in_(self._owner_farm_ids(owner_id)))

    def grants_from_owner(self, *, owner_id: UUID, user_id: UUID) -> Grants:
        farm_ids = self._session.scalars(
            select(FarmAccessModel.farm_id)
            .where(FarmAccessModel.user_id == user_id)
            .where(FarmAccessModel.farm_id.in_(self._owner_farm_ids(owner_id)))
        )
        camera_ids = self._session.scalars(
            select(CameraAccessModel.camera_id)
            .where(CameraAccessModel.user_id == user_id)
            .where(CameraAccessModel.camera_id.in_(self._owner_camera_ids(owner_id)))
        )
        return Grants(farm_ids=frozenset(farm_ids), camera_ids=frozenset(camera_ids))

    def revoke_all_from_owner(self, *, owner_id: UUID, user_id: UUID) -> None:
        self._session.execute(
            delete(FarmAccessModel)
            .where(FarmAccessModel.user_id == user_id)
            .where(FarmAccessModel.farm_id.in_(self._owner_farm_ids(owner_id)))
        )
        self._session.execute(
            delete(CameraAccessModel)
            .where(CameraAccessModel.user_id == user_id)
            .where(CameraAccessModel.camera_id.in_(self._owner_camera_ids(owner_id)))
        )


class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def __enter__(self) -> Self:
        self._session: Session = self._session_factory()
        self.users = SqlAlchemyUserRepository(self._session)
        self.refresh_tokens = SqlAlchemyRefreshTokenRepository(self._session)
        self.plans = SqlAlchemyPlanRepository(self._session)
        self.subscriptions = SqlAlchemySubscriptionRepository(self._session)
        self.farms = SqlAlchemyFarmRepository(self._session)
        self.cameras = SqlAlchemyCameraRepository(self._session)
        self.invitations = SqlAlchemyInvitationRepository(self._session)
        self.collaborations = SqlAlchemyCollaborationRepository(self._session)
        self.grants = SqlAlchemyAccessGrantRepository(self._session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._session.rollback()
        self._session.close()

    def commit(self) -> None:
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError() from exc
