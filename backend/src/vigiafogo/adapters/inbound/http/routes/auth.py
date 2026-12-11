from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel, EmailStr, Field

from vigiafogo.adapters.inbound.http.dependencies import ContainerDep, CurrentUser
from vigiafogo.domain.session import TokenPair
from vigiafogo.domain.user import MAX_PASSWORD_LENGTH, User

router = APIRouter(tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=200)
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)
    plan_code: str | None = Field(
        default=None, description="Código do plano escolhido; se omitido, usa o plano padrão."
    )


class LoginRequest(BaseModel):
    email: str
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)


class RefreshRequest(BaseModel):
    refresh_token: str


class UserResponse(BaseModel):
    id: UUID
    email: str
    name: str
    status: str
    is_admin: bool
    created_at: datetime

    @classmethod
    def from_domain(cls, user: User) -> "UserResponse":
        return cls(
            id=user.id,
            email=user.email,
            name=user.name,
            status=user.status.value,
            is_admin=user.is_admin,
            created_at=user.created_at,
        )


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

    @classmethod
    def from_domain(cls, pair: TokenPair) -> "TokenResponse":
        return cls(
            access_token=pair.access_token,
            refresh_token=pair.refresh_token,
            expires_in=pair.access_expires_in,
        )


@router.post("/auth/register", status_code=status.HTTP_201_CREATED, response_model=UserResponse)
def register(body: RegisterRequest, container: ContainerDep) -> UserResponse:
    user = container.register_user().execute(
        email=body.email, name=body.name, password=body.password, plan_code=body.plan_code
    )
    return UserResponse.from_domain(user)


@router.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest, container: ContainerDep) -> TokenResponse:
    pair = container.login().execute(email=body.email, password=body.password)
    return TokenResponse.from_domain(pair)


@router.post("/auth/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, container: ContainerDep) -> TokenResponse:
    pair = container.refresh_session().execute(refresh_token=body.refresh_token)
    return TokenResponse.from_domain(pair)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshRequest, container: ContainerDep) -> None:
    container.logout().execute(refresh_token=body.refresh_token)


@router.get("/users/me", response_model=UserResponse, tags=["users"])
def me(user: CurrentUser) -> UserResponse:
    return UserResponse.from_domain(user)
