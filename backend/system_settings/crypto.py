import base64
import hashlib
import logging
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

logger = logging.getLogger(__name__)


def _get_fernet() -> Fernet:
    """
    Возвращает экземпляр Fernet на базе SETTINGS_ENCRYPTION_KEY из .env.
    Если передан валидный 32-байтовый url-safe base64 Fernet-ключ — использует его напрямую,
    иначе безопасно выводит 32-байтовый ключ через SHA-256.
    """
    raw_key = (getattr(settings, 'SETTINGS_ENCRYPTION_KEY', '') or '').strip()
    if not raw_key:
        raw_key = settings.SECRET_KEY

    try:
        key_bytes = raw_key.encode('utf-8')
        return Fernet(key_bytes)
    except (ValueError, TypeError):
        derived = base64.urlsafe_b64encode(hashlib.sha256(raw_key.encode('utf-8')).digest())
        return Fernet(derived)


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ''
    token = _get_fernet().encrypt(plaintext.encode('utf-8'))
    return token.decode('utf-8')


def decrypt_secret(ciphertext: str) -> str:
    if not ciphertext:
        return ''
    try:
        return _get_fernet().decrypt(ciphertext.encode('utf-8')).decode('utf-8')
    except InvalidToken:
        logger.error("Failed to decrypt stored secret — check SETTINGS_ENCRYPTION_KEY in .env")
        return ''


def mask_secret(plaintext: str) -> str:
    if not plaintext:
        return ''
    if len(plaintext) <= 10:
        return '••••••••'
    return f"{plaintext[:6]}••••••{plaintext[-4:]}"
