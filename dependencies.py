"""Зависимости FastAPI: Basic (6.2), JWT (6.4–6.5), RBAC (7.1), документация (6.3)."""

from secrets import compare_digest
from typing import Annotated, Optional

import sqlite3
from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBasic,
    HTTPBasicCredentials,
    HTTPBearer,
)

import database as db
import security
from config import Settings, get_settings
from models import TokenPayload, UserInDB

basic_security = HTTPBasic(auto_error=False)
docs_basic_security = HTTPBasic()
bearer_scheme = HTTPBearer(auto_error=False)


def auth_user(
    credentials: Annotated[Optional[HTTPBasicCredentials], Depends(basic_security)],
    conn: Annotated[sqlite3.Connection, Depends(db.get_db_connection)],
) -> UserInDB:
    """6.2: извлечь Basic, найти пользователя (compare_digest по логину), проверить пароль."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется аутентификация",
            headers={"WWW-Authenticate": "Basic"},
        )
    user_row = db.find_user_by_username_digest(conn, credentials.username)
    if user_row is None or not security.verify_password(
        credentials.password, user_row["hashed_password"]
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверное имя пользователя или пароль",
            headers={"WWW-Authenticate": "Basic"},
        )
    return UserInDB(username=user_row["username"], hashed_password=user_row["hashed_password"])


def verify_docs_credentials(
    credentials: Annotated[HTTPBasicCredentials, Depends(docs_basic_security)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    user_ok = compare_digest(
        credentials.username.encode("utf-8"),
        settings.docs_user.encode("utf-8"),
    )
    pass_ok = compare_digest(
        credentials.password.encode("utf-8"),
        settings.docs_password.encode("utf-8"),
    )
    if not (user_ok and pass_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверные учётные данные документации",
            headers={"WWW-Authenticate": "Basic"},
        )


def get_token_payload(
    creds: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenPayload:
    if creds is None or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется Bearer-токен",
        )
    payload = security.decode_access_token(
        creds.credentials,
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Недействительный или просроченный токен",
        )
    sub = payload.get("sub")
    if not isinstance(sub, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Некорректный токен",
        )
    role = payload.get("role", "guest")
    if role not in ("admin", "user", "guest"):
        role = "guest"
    return TokenPayload(sub=sub, role=role)  # type: ignore[arg-type]


def require_roles(*allowed: str):
    def _dep(user: Annotated[TokenPayload, Depends(get_token_payload)]) -> TokenPayload:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Недостаточно прав",
            )
        return user

    return _dep
