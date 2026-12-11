from datetime import timedelta

import pytest

from tests.unit.fakes import (
    FakeClock,
    InMemoryStore,
    make_auth_deps,
    make_collaborator_deps,
    make_farm_deps,
    seed_default_plans,
)
from vigiafogo.application.use_cases.auth import RegisterUser
from vigiafogo.application.use_cases.collaborators import (
    AcceptInvitation,
    CollaboratorDeps,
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
    FarmDeps,
    GetCamera,
    GetFarm,
    GetMyUsage,
    ListFarmCameras,
    ListMyFarms,
    UpdateCamera,
    UpdateFarm,
)
from vigiafogo.domain.collaboration import AccessLevel
from vigiafogo.domain.errors import (
    AlreadyCollaborator,
    CameraNotFound,
    CollaboratorNotFound,
    FarmNotFound,
    InvitationAlreadyPending,
    InvitationEmailMismatch,
    InvitationNotFound,
    PermissionDenied,
    PlanLimitReached,
    ValidationError,
)
from vigiafogo.domain.user import User

FARM = {"latitude": -15.6, "longitude": -56.1}


class World:
    """Titular (plano Médium) com 2 fazendas e 2 câmeras em cada; Bia é convidável."""

    def __init__(self) -> None:
        self.store = InMemoryStore()
        self.clock = FakeClock()
        seed_default_plans(self.store, self.clock)
        self.farm_deps: FarmDeps = make_farm_deps(self.store, self.clock)
        self.deps: CollaboratorDeps = make_collaborator_deps(self.store, self.clock)
        self.owner = self.user("dono@vigia.com", plan="medium")
        self.bia = self.user("bia@vigia.com")
        self.farm_a = (
            CreateFarm(self.farm_deps).execute(actor=self.owner, data={"name": "A", **FARM}).farm
        )
        self.farm_b = (
            CreateFarm(self.farm_deps).execute(actor=self.owner, data={"name": "B", **FARM}).farm
        )
        self.cams = {
            name: CreateCamera(self.farm_deps)
            .execute(
                actor=self.owner,
                farm_id=farm.id,
                data={"name": name, "stream_url": "rtsp://h/s"},
            )
            .camera
            for farm, name in [
                (self.farm_a, "a1"),
                (self.farm_a, "a2"),
                (self.farm_b, "b1"),
                (self.farm_b, "b2"),
            ]
        }

    def user(self, email: str, plan: str = "standard") -> User:
        return RegisterUser(make_auth_deps(self.store, self.clock)).execute(
            email=email, name=email.split("@")[0], password="senha-forte", plan_code=plan
        )

    def invite_and_accept(self, user: User, **grants) -> None:
        created = InviteCollaborator(self.deps).execute(
            actor=self.owner, email=user.email, **grants
        )
        AcceptInvitation(self.deps).execute(actor=user, token=created.token)


@pytest.fixture
def w() -> World:
    return World()


# --- convite ----------------------------------------------------------------------


def test_invite_and_accept_grants_listed_access(w: World) -> None:
    created = InviteCollaborator(w.deps).execute(
        actor=w.owner,
        email="BIA@vigia.com",
        farm_ids=[w.farm_a.id],
        camera_ids=[w.cams["b1"].id],
    )
    assert w.deps.notifier.sent[0]["email"] == "bia@vigia.com"
    assert created.invitation.token_hash != created.token

    AcceptInvitation(w.deps).execute(actor=w.bia, token=created.token)

    [view] = ListCollaborators(w.deps).execute(actor=w.owner)
    assert view.user.id == w.bia.id
    assert view.grants.farm_ids == {w.farm_a.id}
    assert view.grants.camera_ids == {w.cams["b1"].id}
    assert ListPendingInvitations(w.deps).execute(actor=w.owner) == []


def test_accept_requires_matching_email_and_valid_token(w: World) -> None:
    created = InviteCollaborator(w.deps).execute(actor=w.owner, email=w.bia.email)
    other = w.user("outra@vigia.com")

    with pytest.raises(InvitationEmailMismatch):
        AcceptInvitation(w.deps).execute(actor=other, token=created.token)
    with pytest.raises(InvitationNotFound):
        AcceptInvitation(w.deps).execute(actor=w.bia, token="token-errado")

    AcceptInvitation(w.deps).execute(actor=w.bia, token=created.token)
    with pytest.raises(InvitationNotFound):  # uso único
        AcceptInvitation(w.deps).execute(actor=w.bia, token=created.token)


def test_expired_and_revoked_invitations_cannot_be_accepted(w: World) -> None:
    expired = InviteCollaborator(w.deps).execute(actor=w.owner, email=w.bia.email)
    w.clock.advance(timedelta(days=7))
    with pytest.raises(InvitationNotFound):
        AcceptInvitation(w.deps).execute(actor=w.bia, token=expired.token)

    revoked = InviteCollaborator(w.deps).execute(actor=w.owner, email=w.bia.email)
    RevokeInvitation(w.deps).execute(actor=w.owner, invitation_id=revoked.invitation.id)
    with pytest.raises(InvitationNotFound):
        AcceptInvitation(w.deps).execute(actor=w.bia, token=revoked.token)


def test_invite_rules(w: World) -> None:
    with pytest.raises(ValidationError):
        InviteCollaborator(w.deps).execute(actor=w.owner, email=w.owner.email)

    InviteCollaborator(w.deps).execute(actor=w.owner, email="nova@vigia.com")
    with pytest.raises(InvitationAlreadyPending):
        InviteCollaborator(w.deps).execute(actor=w.owner, email="nova@vigia.com")

    w.invite_and_accept(w.bia)
    with pytest.raises(AlreadyCollaborator):
        InviteCollaborator(w.deps).execute(actor=w.owner, email=w.bia.email)


def test_invite_with_foreign_resource_is_rejected(w: World) -> None:
    stranger = w.user("estranho@vigia.com")
    their_farm = CreateFarm(w.farm_deps).execute(actor=stranger, data={"name": "X", **FARM}).farm

    with pytest.raises(FarmNotFound):
        InviteCollaborator(w.deps).execute(
            actor=w.owner, email="x@vigia.com", farm_ids=[their_farm.id]
        )


def test_collaborator_limit_counts_pending_invitations(w: World) -> None:
    # Standard: 2 colaboradores.
    small = w.user("pequeno@vigia.com")
    InviteCollaborator(w.deps).execute(actor=small, email="c1@vigia.com")
    InviteCollaborator(w.deps).execute(actor=small, email="c2@vigia.com")

    with pytest.raises(PlanLimitReached):
        InviteCollaborator(w.deps).execute(actor=small, email="c3@vigia.com")

    pending = ListPendingInvitations(w.deps).execute(actor=small)
    RevokeInvitation(w.deps).execute(actor=small, invitation_id=pending[0].id)
    InviteCollaborator(w.deps).execute(actor=small, email="c3@vigia.com")
    assert GetMyUsage(w.farm_deps).execute(actor=small).collaborators == 2


# --- matriz de acesso -----------------------------------------------------------------


def test_farm_access_shows_whole_farm(w: World) -> None:
    w.invite_and_accept(w.bia, farm_ids=[w.farm_a.id])

    views = ListMyFarms(w.farm_deps).execute(actor=w.bia)
    assert [(v.farm.name, v.access, v.camera_count) for v in views] == [("A", AccessLevel.FULL, 2)]
    cameras = ListFarmCameras(w.farm_deps).execute(actor=w.bia, farm_id=w.farm_a.id)
    assert {c.camera.name for c in cameras} == {"a1", "a2"}

    # Câmera criada depois também aparece.
    CreateCamera(w.farm_deps).execute(
        actor=w.owner, farm_id=w.farm_a.id, data={"name": "a3", "stream_url": "rtsp://h/s"}
    )
    assert GetFarm(w.farm_deps).execute(actor=w.bia, farm_id=w.farm_a.id).camera_count == 3

    with pytest.raises(FarmNotFound):
        GetFarm(w.farm_deps).execute(actor=w.bia, farm_id=w.farm_b.id)
    with pytest.raises(CameraNotFound):
        GetCamera(w.farm_deps).execute(actor=w.bia, camera_id=w.cams["b1"].id)


def test_camera_access_shows_partial_farm(w: World) -> None:
    w.invite_and_accept(w.bia, camera_ids=[w.cams["b1"].id])

    [view] = ListMyFarms(w.farm_deps).execute(actor=w.bia)
    assert (view.farm.id, view.access, view.camera_count) == (w.farm_b.id, AccessLevel.PARTIAL, 1)
    cameras = ListFarmCameras(w.farm_deps).execute(actor=w.bia, farm_id=w.farm_b.id)
    assert [c.camera.name for c in cameras] == ["b1"]
    assert GetCamera(w.farm_deps).execute(actor=w.bia, camera_id=w.cams["b1"].id)
    with pytest.raises(CameraNotFound):
        GetCamera(w.farm_deps).execute(actor=w.bia, camera_id=w.cams["b2"].id)


def test_collaborator_is_read_only(w: World) -> None:
    w.invite_and_accept(w.bia, farm_ids=[w.farm_a.id])
    a1 = w.cams["a1"].id

    for call in (
        lambda: UpdateFarm(w.farm_deps).execute(
            actor=w.bia, farm_id=w.farm_a.id, changes={"name": "x"}
        ),
        lambda: UpdateCamera(w.farm_deps).execute(actor=w.bia, camera_id=a1, changes={}),
        lambda: DeleteCamera(w.farm_deps).execute(actor=w.bia, camera_id=a1),
        lambda: CreateCamera(w.farm_deps).execute(
            actor=w.bia, farm_id=w.farm_a.id, data={"name": "x", "stream_url": "rtsp://h/s"}
        ),
    ):
        with pytest.raises(PermissionDenied):
            call()


def test_grant_and_revoke_after_acceptance(w: World) -> None:
    w.invite_and_accept(w.bia)
    assert ListMyFarms(w.farm_deps).execute(actor=w.bia) == []

    SetCameraAccess(w.deps).execute(
        actor=w.owner, collaborator_id=w.bia.id, camera_id=w.cams["a1"].id, granted=True
    )
    SetFarmAccess(w.deps).execute(
        actor=w.owner, collaborator_id=w.bia.id, farm_id=w.farm_a.id, granted=True
    )
    assert ListMyFarms(w.farm_deps).execute(actor=w.bia)[0].access is AccessLevel.FULL

    SetFarmAccess(w.deps).execute(
        actor=w.owner, collaborator_id=w.bia.id, farm_id=w.farm_a.id, granted=False
    )
    assert ListMyFarms(w.farm_deps).execute(actor=w.bia)[0].access is AccessLevel.PARTIAL


def test_cannot_grant_to_non_collaborator(w: World) -> None:
    with pytest.raises(CollaboratorNotFound):
        SetFarmAccess(w.deps).execute(
            actor=w.owner, collaborator_id=w.bia.id, farm_id=w.farm_a.id, granted=True
        )


def test_remove_collaborator_revokes_everything(w: World) -> None:
    w.invite_and_accept(w.bia, farm_ids=[w.farm_a.id], camera_ids=[w.cams["b1"].id])

    RemoveCollaborator(w.deps).execute(actor=w.owner, collaborator_id=w.bia.id)

    assert ListMyFarms(w.farm_deps).execute(actor=w.bia) == []
    assert ListCollaborators(w.deps).execute(actor=w.owner) == []
    assert GetMyUsage(w.farm_deps).execute(actor=w.owner).collaborators == 0


def test_collaborator_can_also_own_farms(w: World) -> None:
    w.invite_and_accept(w.bia, camera_ids=[w.cams["a1"].id])
    own = CreateFarm(w.farm_deps).execute(actor=w.bia, data={"name": "Minha", **FARM}).farm

    views = ListMyFarms(w.farm_deps).execute(actor=w.bia)
    assert [(v.farm.id, v.access) for v in views] == [
        (own.id, AccessLevel.OWNER),
        (w.farm_a.id, AccessLevel.PARTIAL),
    ]


def test_deleted_camera_disappears_for_collaborator(w: World) -> None:
    w.invite_and_accept(w.bia, camera_ids=[w.cams["a1"].id])
    DeleteCamera(w.farm_deps).execute(actor=w.owner, camera_id=w.cams["a1"].id)

    assert ListMyFarms(w.farm_deps).execute(actor=w.bia) == []
