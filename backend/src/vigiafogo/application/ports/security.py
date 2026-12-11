from datetime import datetime
from typing import Protocol
from uuid import UUID


class Clock(Protocol):
    def now(self) -> datetime:
        """Data e hora atual, sempre em UTC e com fuso."""
        ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password_hash: str, password: str) -> bool: ...

    def needs_rehash(self, password_hash: str) -> bool: ...


class AccessTokenService(Protocol):
    @property
    def ttl_seconds(self) -> int: ...

    def issue(self, user_id: UUID, now: datetime) -> str: ...

    def verify(self, token: str, now: datetime) -> UUID:
        """Retorna o id do usuário ou levanta InvalidToken."""
        ...


class RefreshTokenGenerator(Protocol):
    def generate(self) -> str:
        """Gera um token opaco e aleatório para entregar ao cliente."""
        ...

    def hash(self, token: str) -> str:
        """Hash determinístico usado para guardar e procurar o token no banco."""
        ...


class SecretCipher(Protocol):
    """Criptografia reversível para segredos que o sistema precisa reler (ex.: senha de câmera)."""

    def encrypt(self, plaintext: str) -> str: ...

    def decrypt(self, ciphertext: str) -> str: ...
