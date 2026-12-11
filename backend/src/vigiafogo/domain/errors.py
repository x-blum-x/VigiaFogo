class DomainError(Exception):
    """Erro de regra de negócio. Os adaptadores traduzem para o protocolo deles (ex.: HTTP)."""

    code: str = "domain_error"
    message: str = "Erro de regra de negócio."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        if message:
            self.message = message


class ValidationError(DomainError):
    code = "validation_error"
    message = "Dados inválidos."


class ConflictError(DomainError):
    code = "conflict"
    message = "Conflito com o estado atual."


class AuthenticationError(DomainError):
    code = "authentication_failed"
    message = "Não autenticado."


class PermissionDenied(DomainError):
    code = "forbidden"
    message = "Você não tem permissão para esta ação."


class NotFoundError(DomainError):
    code = "not_found"
    message = "Recurso não encontrado."


class EmailAlreadyRegistered(ConflictError):
    code = "email_already_registered"
    message = "Este e-mail já está cadastrado."


class WeakPassword(ValidationError):
    code = "weak_password"
    message = "A senha deve ter pelo menos 8 caracteres."


class InvalidCredentials(AuthenticationError):
    code = "invalid_credentials"
    message = "E-mail ou senha inválidos."


class InvalidToken(AuthenticationError):
    code = "invalid_token"
    message = "Token inválido ou expirado."


class PlanNotFound(NotFoundError):
    code = "plan_not_found"
    message = "Plano não encontrado."


class PlanCodeAlreadyExists(ConflictError):
    code = "plan_code_already_exists"
    message = "Já existe um plano com este código."


class PlanUnavailable(ValidationError):
    code = "plan_unavailable"
    message = "Este plano não está disponível para contratação."


class SubscriptionNotFound(NotFoundError):
    code = "subscription_not_found"
    message = "Assinatura não encontrada."


class PlanLimitReached(PermissionDenied):
    code = "plan_limit_reached"
    message = "O limite do seu plano foi atingido."


class NoActiveSubscription(PermissionDenied):
    code = "no_active_subscription"
    message = "Você não tem uma assinatura ativa."


class FarmNotFound(NotFoundError):
    code = "farm_not_found"
    message = "Fazenda não encontrada."


class CameraNotFound(NotFoundError):
    code = "camera_not_found"
    message = "Câmera não encontrada."


class InvitationNotFound(NotFoundError):
    code = "invitation_not_found"
    message = "Convite não encontrado, expirado ou já usado."


class InvitationEmailMismatch(PermissionDenied):
    code = "invitation_email_mismatch"
    message = "Este convite foi enviado para outro e-mail."


class AlreadyCollaborator(ConflictError):
    code = "already_collaborator"
    message = "Esta pessoa já é sua colaboradora."


class InvitationAlreadyPending(ConflictError):
    code = "invitation_already_pending"
    message = "Já existe um convite pendente para este e-mail."


class CollaboratorNotFound(NotFoundError):
    code = "collaborator_not_found"
    message = "Colaborador não encontrado."
