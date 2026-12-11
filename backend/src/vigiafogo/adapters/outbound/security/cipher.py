import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


class FernetCipher:
    """AES-128-CBC + HMAC-SHA256 (Fernet). A chave vem de CAMERA_CREDENTIALS_KEY."""

    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key.encode())

    @staticmethod
    def derive_key(secret: str, purpose: str) -> str:
        """Deriva uma chave Fernet válida de um segredo qualquer (uso em desenvolvimento)."""
        digest = hashlib.sha256(f"{purpose}:{secret}".encode()).digest()
        return base64.urlsafe_b64encode(digest).decode()

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode()).decode()
        except InvalidToken as exc:
            raise ValueError("Não foi possível decifrar: chave errada ou dado corrompido.") from exc
