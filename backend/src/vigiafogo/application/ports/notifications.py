from datetime import datetime
from typing import Protocol


class InvitationNotifier(Protocol):
    """Entrega o convite ao colaborador (e-mail, SMS...). Implementação real no futuro."""

    def send_invitation(
        self, *, email: str, owner_name: str, token: str, expires_at: datetime
    ) -> None: ...
