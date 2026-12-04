"""Security helpers: bcrypt hashing, JWT tokens, AES-256 file encryption, password validation."""

import base64
import hashlib
import re
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os
from app.config import get_settings


PASSWORD_REGEX = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,64}$")


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Validate password rules from FR-1.2: 8-64 chars, upper, lower, and digit."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 64:
        return False, "Password must be at most 64 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must contain at least one digit."
    return True, ""


def hash_password(password: str) -> str:
    """Hash password with salted bcrypt (cost factor >= 12 per FR-1.4, NFR-S2)."""
    settings = get_settings()
    salt = bcrypt.gensalt(rounds=settings.bcrypt_rounds)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify plaintext password against bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: int, role: str, email: str) -> str:
    """Issue signed JWT with configurable expiry (default 60 minutes per FR-1.3)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "email": email,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode and validate a signed JWT token."""
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])


def _get_aes_key() -> bytes:
    """Return a 32-byte (256-bit) AES key for encrypting uploaded files at rest (NFR-S5)."""
    settings = get_settings()
    if settings.file_encryption_key:
        raw = base64.urlsafe_b64decode(settings.file_encryption_key.encode("utf-8"))
        if len(raw) == 32:
            return raw
    return hashlib.sha256(settings.jwt_secret_key.encode("utf-8")).digest()


def encrypt_bytes(data: bytes) -> bytes:
    """Encrypt bytes using AES-256-GCM (nonce + ciphertext)."""
    key = _get_aes_key()
    nonce = os.urandom(12)
    aesgcm = AESGCM(key)
    ct = aesgcm.encrypt(nonce, data, None)
    return nonce + ct


def decrypt_bytes(blob: bytes) -> bytes:
    """Decrypt bytes previously encrypted with encrypt_bytes."""
    key = _get_aes_key()
    nonce = blob[:12]
    ct = blob[12:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ct, None)
