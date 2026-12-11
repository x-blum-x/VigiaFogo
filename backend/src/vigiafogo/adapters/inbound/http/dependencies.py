from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from vigiafogo.application.use_cases.check_health import CheckHealth
from vigiafogo.config.container import Container
from vigiafogo.domain.errors import InvalidToken
from vigiafogo.domain.user import User

_bearer = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def get_check_health(container: ContainerDep) -> CheckHealth:
    return container.check_health()


def get_current_user(
    container: ContainerDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise InvalidToken("Token de acesso ausente.")
    return container.get_authenticated_user().execute(access_token=credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_optional_user(
    container: ContainerDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User | None:
    """Usuário autenticado, se houver token; sem token, None (rotas públicas)."""
    if credentials is None:
        return None
    return get_current_user(container, credentials)


OptionalUser = Annotated[User | None, Depends(get_optional_user)]
