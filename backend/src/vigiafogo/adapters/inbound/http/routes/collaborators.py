from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from vigiafogo.adapters.inbound.http.dependencies import ContainerDep, CurrentUser
from vigiafogo.application.use_cases.collaborators import CollaboratorView, CreatedInvitation
from vigiafogo.domain.collaboration import Invitation

router = APIRouter()
NO_CONTENT = status.HTTP_204_NO_CONTENT


# --- schemas ----------------------------------------------------------------------


class InvitationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    farm_ids: list[UUID] = Field(
        default_factory=list, max_length=100, description="Fazendas inteiras a liberar no aceite"
    )
    camera_ids: list[UUID] = Field(
        default_factory=list, max_length=500, description="Câmeras específicas a liberar no aceite"
    )


class InvitationResponse(BaseModel):
    id: UUID
    email: str
    status: str
    farm_ids: list[UUID]
    camera_ids: list[UUID]
    expires_at: datetime
    created_at: datetime

    @classmethod
    def from_domain(cls, invitation: Invitation) -> "InvitationResponse":
        return cls(
            id=invitation.id,
            email=invitation.email,
            status=invitation.status.value,
            farm_ids=invitation.farm_ids,
            camera_ids=invitation.camera_ids,
            expires_at=invitation.expires_at,
            created_at=invitation.created_at,
        )


class CreatedInvitationResponse(InvitationResponse):
    dev_accept_token: str | None = Field(
        default=None,
        description="Só fora de produção: token para aceitar o convite sem envio de e-mail",
    )


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=1, max_length=200)


class AcceptInvitationResponse(BaseModel):
    owner_id: UUID
    since: datetime


class CollaboratorResponse(BaseModel):
    id: UUID
    email: str
    name: str
    since: datetime
    farm_ids: list[UUID] = Field(description="Fazendas inteiras liberadas")
    camera_ids: list[UUID] = Field(description="Câmeras liberadas individualmente")

    @classmethod
    def from_view(cls, view: CollaboratorView) -> "CollaboratorResponse":
        return cls(
            id=view.user.id,
            email=view.user.email,
            name=view.user.name,
            since=view.since,
            farm_ids=sorted(view.grants.farm_ids, key=str),
            camera_ids=sorted(view.grants.camera_ids, key=str),
        )


# --- convites (titular) -------------------------------------------------------------


@router.post(
    "/collaborators/invitations",
    status_code=status.HTTP_201_CREATED,
    response_model=CreatedInvitationResponse,
    tags=["collaborators"],
)
def invite(
    body: InvitationRequest, container: ContainerDep, actor: CurrentUser
) -> CreatedInvitationResponse:
    """Convida alguém por e-mail. Conta no limite de colaboradores do plano enquanto pendente."""
    created: CreatedInvitation = container.invite_collaborator().execute(
        actor=actor, email=body.email, farm_ids=body.farm_ids, camera_ids=body.camera_ids
    )
    expose_token = container.settings.environment != "production"
    return CreatedInvitationResponse(
        **InvitationResponse.from_domain(created.invitation).model_dump(),
        dev_accept_token=created.token if expose_token else None,
    )


@router.get(
    "/collaborators/invitations",
    response_model=list[InvitationResponse],
    tags=["collaborators"],
)
def list_invitations(container: ContainerDep, actor: CurrentUser) -> list[InvitationResponse]:
    """Convites pendentes e ainda válidos."""
    invitations = container.list_pending_invitations().execute(actor=actor)
    return [InvitationResponse.from_domain(i) for i in invitations]


@router.delete(
    "/collaborators/invitations/{invitation_id}", status_code=NO_CONTENT, tags=["collaborators"]
)
def revoke_invitation(invitation_id: UUID, container: ContainerDep, actor: CurrentUser):
    container.revoke_invitation().execute(actor=actor, invitation_id=invitation_id)
    return Response(status_code=NO_CONTENT)


# --- aceite (convidado) --------------------------------------------------------------


@router.post("/invitations/accept", response_model=AcceptInvitationResponse, tags=["collaborators"])
def accept_invitation(
    body: AcceptInvitationRequest, container: ContainerDep, actor: CurrentUser
) -> AcceptInvitationResponse:
    """Aceita o convite. É preciso estar logado com o mesmo e-mail para o qual ele foi enviado
    (quem não tem conta se cadastra primeiro)."""
    collaboration = container.accept_invitation().execute(actor=actor, token=body.token)
    return AcceptInvitationResponse(owner_id=collaboration.owner_id, since=collaboration.created_at)


# --- colaboradores (titular) -----------------------------------------------------------


@router.get("/collaborators", response_model=list[CollaboratorResponse], tags=["collaborators"])
def list_collaborators(container: ContainerDep, actor: CurrentUser) -> list[CollaboratorResponse]:
    views = container.list_collaborators().execute(actor=actor)
    return [CollaboratorResponse.from_view(v) for v in views]


@router.get("/collaborators/{user_id}", response_model=CollaboratorResponse, tags=["collaborators"])
def get_collaborator(
    user_id: UUID, container: ContainerDep, actor: CurrentUser
) -> CollaboratorResponse:
    view = container.get_collaborator().execute(actor=actor, collaborator_id=user_id)
    return CollaboratorResponse.from_view(view)


@router.delete("/collaborators/{user_id}", status_code=NO_CONTENT, tags=["collaborators"])
def remove_collaborator(user_id: UUID, container: ContainerDep, actor: CurrentUser):
    """Remove o colaborador e revoga todos os acessos dele às suas fazendas e câmeras."""
    container.remove_collaborator().execute(actor=actor, collaborator_id=user_id)
    return Response(status_code=NO_CONTENT)


@router.put(
    "/collaborators/{user_id}/farms/{farm_id}", status_code=NO_CONTENT, tags=["collaborators"]
)
def grant_farm(user_id: UUID, farm_id: UUID, container: ContainerDep, actor: CurrentUser):
    """Libera a fazenda inteira (todas as câmeras dela, inclusive as futuras). Idempotente."""
    container.set_farm_access().execute(
        actor=actor, collaborator_id=user_id, farm_id=farm_id, granted=True
    )
    return Response(status_code=NO_CONTENT)


@router.delete(
    "/collaborators/{user_id}/farms/{farm_id}", status_code=NO_CONTENT, tags=["collaborators"]
)
def revoke_farm(user_id: UUID, farm_id: UUID, container: ContainerDep, actor: CurrentUser):
    container.set_farm_access().execute(
        actor=actor, collaborator_id=user_id, farm_id=farm_id, granted=False
    )
    return Response(status_code=NO_CONTENT)


@router.put(
    "/collaborators/{user_id}/cameras/{camera_id}",
    status_code=NO_CONTENT,
    tags=["collaborators"],
)
def grant_camera(user_id: UUID, camera_id: UUID, container: ContainerDep, actor: CurrentUser):
    """Libera uma câmera específica. Idempotente."""
    container.set_camera_access().execute(
        actor=actor, collaborator_id=user_id, camera_id=camera_id, granted=True
    )
    return Response(status_code=NO_CONTENT)


@router.delete(
    "/collaborators/{user_id}/cameras/{camera_id}",
    status_code=NO_CONTENT,
    tags=["collaborators"],
)
def revoke_camera(user_id: UUID, camera_id: UUID, container: ContainerDep, actor: CurrentUser):
    container.set_camera_access().execute(
        actor=actor, collaborator_id=user_id, camera_id=camera_id, granted=False
    )
    return Response(status_code=NO_CONTENT)
