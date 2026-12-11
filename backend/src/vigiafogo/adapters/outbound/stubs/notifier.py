import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class LoggingInvitationNotifier:
    """Stub: só registra no log. Substituir por SES/SNS quando houver envio real."""

    def send_invitation(
        self, *, email: str, owner_name: str, token: str, expires_at: datetime
    ) -> None:
        # O token não vai para o log: quem tiver acesso aos logs poderia aceitar o convite.
        logger.info(
            "Convite para %s (de %s), válido até %s", email, owner_name, expires_at.isoformat()
        )
