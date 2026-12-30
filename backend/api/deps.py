"""FastAPI ortak bağımlılıkları (kimlik doğrulama)."""

from typing import Any

from fastapi import HTTPException, Request, status

from backend.config import settings
from backend.db import get_user_by_id
from backend.services.auth_service import decode_access_token


def get_current_user(request: Request) -> dict[str, Any]:
  """Cookie (veya yedek Bearer header) üzerinden mevcut kullanıcıyı doğrular."""

  token = request.cookies.get(settings.auth_cookie_name)

  if not token:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
      token = auth_header.removeprefix("Bearer ").strip()

  if not token:
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Oturum açmanız gerekiyor.")

  user_id = decode_access_token(token)

  if user_id is None:
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED, detail="Oturum geçersiz veya süresi dolmuş."
    )

  user = get_user_by_id(user_id)

  if user is None:
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED, detail="Kullanıcı bulunamadı."
    )

  return user