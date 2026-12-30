"""Parola hash'leme (Argon2) ve JWT üretme/doğrulama yardımcıları."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash

from backend.config import settings

_password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
  """Düz parolayı Argon2 ile güvenli biçimde hash'ler."""
  return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
  """Düz parolanın hash ile eşleşip eşleşmediğini doğrular."""
  return _password_hasher.verify(password, password_hash)


def create_access_token(user_id: UUID) -> str:
  """Kullanıcı kimliği (sub) içeren süreli JWT üretir."""

  now = datetime.now(timezone.utc)
  payload = {
    "sub": str(user_id),
    "iat": now,
    "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
  }

  return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> UUID | None:
  """JWT'yi doğrular; geçerliyse kullanıcı UUID'sini, değilse None döndürür."""

  try:
    payload = jwt.decode(
      token,
      settings.jwt_secret_key,
      algorithms=[settings.jwt_algorithm]
    )
    sub = payload.get("sub")
    return UUID(sub) if sub else None
  except (InvalidTokenError, ValueError, TypeError):
    return None