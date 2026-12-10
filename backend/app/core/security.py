import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

pwd_context = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password_plano: str, password_hasheado: str) -> bool:
    try:
        if password_hasheado.startswith("$2"):
            import bcrypt

            return bcrypt.checkpw(password_plano.encode(), password_hasheado.encode())
        return pwd_context.verify(password_plano, password_hasheado)
    except (ValueError, TypeError):
        return False


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expira = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    to_encode.update({"exp": expira})
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


# Sin 0/O ni 1/I/L para que se pueda dictar por teléfono sin confusiones.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_MINUTES = 30
CODE_ATTEMPTS = 5


def new_reset_code() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(10))
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def hash_reset_code(code: str) -> str:
    clean = "".join(c for c in code.upper() if c.isalnum())
    return hmac.new(settings.secret_key.encode(), clean.encode(), hashlib.sha256).hexdigest()
