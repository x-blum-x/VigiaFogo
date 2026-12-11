"""Convites, colaboradores e concessão/revogação de acesso por fazenda e por câmera."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from vigiafogo.application.ports.notifications import InvitationNotifier
from vigiafogo.application.ports.repositories import UnitOfWork
from vigiafogo.application.ports.security import Clock, RefreshTokenGenerator
from vigiafogo.application.use_cases.access import get_owned_camera, get_owned_farm
from vigiafogo.application.use_cases.auth import UnitOfWorkFactory
from vigiafogo.application.use_cases.farms import current_plan
from vigiafogo.domain.collaboration import Collaboration, Grants, Invitation
from vigiafogo.domain.errors import (
    AlreadyCollaborator,
    CollaboratorNotFound,
    InvitationAlreadyPending,
    InvitationEmailMismatch,
    InvitationNotFound,
    PlanLimitReached,
    ValidationError,
)
from vigiafogo.domain.user import User, normalize_email


@dataclass(frozen=True)
class CollaboratorDeps:
    uow_factory: UnitOfWorkFactory
    clock: Clock
    tokens: RefreshTokenGenerator  # mesmo gerador de token opaco + hash
    notifier: InvitationNotifier
    invitation_ttl: timedelta = timedelta(days=7)


@dataclass(frozen=True)
class CreatedInvitation:
    invitation: Invitation
    token: str  # só existe aqui; no banco fica o hash


@dataclass(frozen=True)
class CollaboratorView:
    user: User
    since: datetime
    grants: Grants


def _validate_resources(
    uow: UnitOfWork, actor: User, farm_ids: Iterable[UUID], camera_ids: Iterable[UUID]
) -> None:
    """Todos os recursos precisam ser do titular (senão 404/403, como nas demais rotas)."""
    for farm_id in farm_ids:
        get_owned_farm(uow, actor, farm_id)
    for camera_id in camera_ids:
        get_owned_camera(uow, actor, camera_id)


def _ensure_collaborator_slot(uow: UnitOfWork, owner: User, now: datetime) -> None:
    plan = current_plan(uow, owner.id, lock=True)
    used = uow.collaborations.count_by_owner(owner.id) + len(
        uow.invitations.list_open_by_owner(owner.id, now)
    )
    if not plan.limits.allows("max_collaborators", used):
        raise PlanLimitReached(
            f"Seu plano ({plan.name}) permite até {plan.limits.max_collaborators} "
            "colaborador(es), contando convites pendentes."
        )


def _get_collaborator(uow: UnitOfWork, owner: User, collaborator_id: UUID) -> Collaboration:
    collaboration = uow.collaborations.get(owner.id, collaborator_id)
    if collaboration is None:
        raise CollaboratorNotFound()
    return collaboration


# --- convites -------------------------------------------------------------------


class InviteCollaborator:
    def __init__(self, deps: CollaboratorDeps) -> None:
        self._deps = deps

    def execute(
        self,
        *,
        actor: User,
        email: str,
        farm_ids: list[UUID] | None = None,
        camera_ids: list[UUID] | None = None,
    ) -> CreatedInvitation:
        email = normalize_email(email)
        if email == actor.email:
            raise ValidationError("Você não pode convidar a si mesmo.")
        now = self._deps.clock.now()
        token = self._deps.tokens.generate()
        invitation = Invitation.create(
            owner_id=actor.id,
            email=email,
            token_hash=self._deps.tokens.hash(token),
            now=now,
            expires_at=now + self._deps.invitation_ttl,
            farm_ids=farm_ids,
            camera_ids=camera_ids,
        )
        with self._deps.uow_factory() as uow:
            _validate_resources(uow, actor, invitation.farm_ids, invitation.camera_ids)
            existing = uow.users.get_by_email(email)
            if existing and uow.collaborations.get(actor.id, existing.id):
                raise AlreadyCollaborator()
            if any(i.email == email for i in uow.invitations.list_open_by_owner(actor.id, now)):
                raise InvitationAlreadyPending()
            _ensure_collaborator_slot(uow, actor, now)
            uow.invitations.add(invitation)
            uow.commit()

        self._deps.notifier.send_invitation(
            email=email, owner_name=actor.name, token=token, expires_at=invitation.expires_at
        )
        return CreatedInvitation(invitation=invitation, token=token)


class ListPendingInvitations:
    def __init__(self, deps: CollaboratorDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User) -> list[Invitation]:
        with self._deps.uow_factory() as uow:
            return uow.invitations.list_open_by_owner(actor.id, self._deps.clock.now())


class RevokeInvitation:
    def __init__(self, deps: CollaboratorDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, invitation_id: UUID) -> None:
        with self._deps.uow_factory() as uow:
            invitation = uow.invitations.get_by_id(invitation_id)
            if invitation is None or invitation.owner_id != actor.id:
                raise InvitationNotFound()
            invitation.revoke()
            uow.invitations.save(invitation)
            uow.commit()


class AcceptInvitation:
    """Quem aceita precisa estar logado com o mesmo e-mail do convite."""

    def __init__(self, deps: CollaboratorDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, token: str) -> Collaboration:
        now = self._deps.clock.now()
        with self._deps.uow_factory() as uow:
            invitation = uow.invitations.get_by_token_hash(self._deps.tokens.hash(token))
            if invitation is None or not invitation.is_open(now):
                raise InvitationNotFound()
            if invitation.email != actor.email:
                raise InvitationEmailMismatch()

            collaboration = uow.collaborations.get(invitation.owner_id, actor.id)
            if collaboration is None:
                collaboration = Collaboration.create(
                    owner_id=invitation.owner_id, collaborator_id=actor.id, now=now
                )
                uow.collaborations.add(collaboration)

            # Concede só o que ainda existe e ainda é do titular.
            for farm_id in invitation.farm_ids:
                farm = uow.farms.get_by_id(farm_id)
                if farm and farm.owner_id == invitation.owner_id:
                    uow.grants.grant_farm(farm_id=farm_id, user_id=actor.id, now=now)
            for camera_id in invitation.camera_ids:
                camera = uow.cameras.get_by_id(camera_id)
                farm = uow.farms.get_by_id(camera.farm_id) if camera else None
                if farm and farm.owner_id == invitation.owner_id:
                    uow.grants.grant_camera(camera_id=camera_id, user_id=actor.id, now=now)

            invitation.accept(actor.id, now)
            uow.invitations.save(invitation)
            uow.commit()
        return collaboration


# --- colaboradores ----------------------------------------------------------------


class ListCollaborators:
    def __init__(self, deps: CollaboratorDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User) -> list[CollaboratorView]:
        with self._deps.uow_factory() as uow:
            views = []
            for collaboration in uow.collaborations.list_by_owner(actor.id):
                user = uow.users.get_by_id(collaboration.collaborator_id)
                if user is None:
                    continue
                grants = uow.grants.grants_from_owner(owner_id=actor.id, user_id=user.id)
                views.append(
                    CollaboratorView(user=user, since=collaboration.created_at, grants=grants)
                )
            return sorted(views, key=lambda v: v.user.name.lower())


class RemoveCollaborator:
    """Desfaz o vínculo e revoga todos os acessos aos recursos deste titular."""

    def __init__(self, deps: CollaboratorDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, collaborator_id: UUID) -> None:
        with self._deps.uow_factory() as uow:
            _get_collaborator(uow, actor, collaborator_id)
            uow.grants.revoke_all_from_owner(owner_id=actor.id, user_id=collaborator_id)
            uow.collaborations.delete(actor.id, collaborator_id)
            uow.commit()


class SetFarmAccess:
    def __init__(self, deps: CollaboratorDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, collaborator_id: UUID, farm_id: UUID, granted: bool) -> None:
        with self._deps.uow_factory() as uow:
            _get_collaborator(uow, actor, collaborator_id)
            get_owned_farm(uow, actor, farm_id)
            if granted:
                uow.grants.grant_farm(
                    farm_id=farm_id, user_id=collaborator_id, now=self._deps.clock.now()
                )
            else:
                uow.grants.revoke_farm(farm_id=farm_id, user_id=collaborator_id)
            uow.commit()


class SetCameraAccess:
    def __init__(self, deps: CollaboratorDeps) -> None:
        self._deps = deps

    def execute(
        self, *, actor: User, collaborator_id: UUID, camera_id: UUID, granted: bool
    ) -> None:
        with self._deps.uow_factory() as uow:
            _get_collaborator(uow, actor, collaborator_id)
            get_owned_camera(uow, actor, camera_id)
            if granted:
                uow.grants.grant_camera(
                    camera_id=camera_id, user_id=collaborator_id, now=self._deps.clock.now()
                )
            else:
                uow.grants.revoke_camera(camera_id=camera_id, user_id=collaborator_id)
            uow.commit()


class GetCollaborator:
    def __init__(self, deps: CollaboratorDeps) -> None:
        self._deps = deps

    def execute(self, *, actor: User, collaborator_id: UUID) -> CollaboratorView:
        with self._deps.uow_factory() as uow:
            collaboration = _get_collaborator(uow, actor, collaborator_id)
            user = uow.users.get_by_id(collaborator_id)
            if user is None:
                raise CollaboratorNotFound()
            grants = uow.grants.grants_from_owner(owner_id=actor.id, user_id=user.id)
            return CollaboratorView(user=user, since=collaboration.created_at, grants=grants)
