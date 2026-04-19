"""
Контрольная работа №3: задания 6.1–6.5, 7.1, 8.1–8.2.
"""

from contextlib import asynccontextmanager
from typing import Annotated

import sqlite3
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

import database as db
import security
from config import get_settings, normalize_mode
from dependencies import (
    auth_user,
    require_roles,
    verify_docs_credentials,
)
from models import (
    LoginJSON,
    TodoCreate,
    TodoOut,
    TodoUpdate,
    TokenPayload,
    TokenResponse,
    User,
    UserInDB,
)

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.mode = normalize_mode(settings.mode)
    conn = db.connect()
    try:
        db.ensure_schema(conn)
    finally:
        conn.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    mode = normalize_mode(settings.mode)

    app = FastAPI(
        title="KR3 — серверные приложения",
        lifespan=lifespan,
        docs_url=None,
        openapi_url=None,
        redoc_url=None,
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # --- 6.2: GET /login (Basic + PassLib через auth_user) ---
    @app.get("/login", tags=["auth"])
    def login_basic(user: Annotated[UserInDB, Depends(auth_user)]):
        return {"message": f"Welcome, {user.username}!"}

    # --- 6.5 + 8.1: POST /register (SQLite, bcrypt, rate limit) ---
    @app.post("/register", status_code=status.HTTP_201_CREATED, tags=["auth"])
    @limiter.limit("1/minute")
    def register_user(
        request: Request,
        body: User,
        conn: Annotated[sqlite3.Connection, Depends(db.get_db_connection)],
    ):
        if db.get_user_by_exact_username(conn, body.username):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User already exists",
            )
        hashed = security.hash_password(body.password)
        db.insert_user(conn, username=body.username, password_hash=hashed, role="guest")
        return {"message": "New user created"}

    # --- 6.4 + 6.5: POST /login (JSON → JWT, rate limit) ---
    @app.post("/login", response_model=TokenResponse, tags=["auth"])
    @limiter.limit("5/minute")
    def login_jwt(
        request: Request,
        body: LoginJSON,
        conn: Annotated[sqlite3.Connection, Depends(db.get_db_connection)],
    ):
        settings_inner = get_settings()
        user = db.find_user_by_username_digest(conn, body.username)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )
        if not security.verify_password(body.password, user["hashed_password"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authorization failed",
            )
        token = security.create_access_token(
            {"sub": user["username"], "role": user["role"]},
            secret=settings_inner.jwt_secret,
            algorithm=settings_inner.jwt_algorithm,
            expires_minutes=settings_inner.access_token_expire_minutes,
        )
        return TokenResponse(access_token=token)

    # --- 6.5 / 7.1: JWT-ресурс (admin и user) ---
    @app.get("/protected_resource", tags=["auth"])
    def protected_resource(
        _: Annotated[TokenPayload, Depends(require_roles("admin", "user"))],
    ):
        return {"message": "Access granted"}

    # --- 8.2 Todo + 7.1 RBAC ---
    @app.get("/todos", response_model=list[TodoOut], tags=["todos"])
    def list_todos_ep(
        __: Annotated[TokenPayload, Depends(require_roles("admin", "user", "guest"))],
        conn: Annotated[sqlite3.Connection, Depends(db.get_db_connection)],
    ):
        return db.list_todos(conn)

    @app.post(
        "/todos",
        response_model=TodoOut,
        status_code=status.HTTP_201_CREATED,
        tags=["todos"],
    )
    def create_todo_ep(
        body: TodoCreate,
        __: Annotated[TokenPayload, Depends(require_roles("admin", "user"))],
        conn: Annotated[sqlite3.Connection, Depends(db.get_db_connection)],
    ):
        return db.create_todo(conn, body.title, body.description)

    @app.get("/todos/{todo_id}", response_model=TodoOut, tags=["todos"])
    def read_todo_ep(
        todo_id: int,
        __: Annotated[TokenPayload, Depends(require_roles("admin", "user", "guest"))],
        conn: Annotated[sqlite3.Connection, Depends(db.get_db_connection)],
    ):
        row = db.get_todo(conn, todo_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        return row

    @app.put("/todos/{todo_id}", response_model=TodoOut, tags=["todos"])
    def update_todo_ep(
        todo_id: int,
        body: TodoUpdate,
        __: Annotated[TokenPayload, Depends(require_roles("admin", "user"))],
        conn: Annotated[sqlite3.Connection, Depends(db.get_db_connection)],
    ):
        row = db.update_todo(
            conn,
            todo_id,
            title=body.title,
            description=body.description,
            completed=body.completed,
        )
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        return row

    @app.delete("/todos/{todo_id}", tags=["todos"])
    def delete_todo_ep(
        todo_id: int,
        __: Annotated[TokenPayload, Depends(require_roles("admin"))],
        conn: Annotated[sqlite3.Connection, Depends(db.get_db_connection)],
    ):
        if not db.delete_todo(conn, todo_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        return {"message": "Todo deleted"}

    # --- 7.1 демо по ролям ---
    @app.get("/rbac/guest/ping", tags=["rbac"])
    def rbac_guest(
        __: Annotated[TokenPayload, Depends(require_roles("admin", "user", "guest"))],
    ):
        return {"scope": "guest+", "message": "read-level"}

    @app.post("/rbac/user/action", tags=["rbac"])
    def rbac_user(
        __: Annotated[TokenPayload, Depends(require_roles("admin", "user"))],
    ):
        return {"scope": "user+", "message": "write-level"}

    @app.delete("/rbac/admin/maintenance", tags=["rbac"])
    def rbac_admin(
        __: Annotated[TokenPayload, Depends(require_roles("admin"))],
    ):
        return {"scope": "admin", "message": "full-control demo"}

    _mount_docs_routes(app, mode)
    return app


def _mount_docs_routes(app: FastAPI, mode: str) -> None:
    """6.3 DEV: Basic на /docs и /openapi.json; /redoc скрыт. PROD: 404 на все три."""

    async def doc_not_found():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)

    if mode == "PROD":
        for path in ("/docs", "/openapi.json", "/redoc"):
            app.add_api_route(
                path,
                doc_not_found,
                methods=["GET"],
                include_in_schema=False,
            )
        return

    @app.get("/docs", include_in_schema=False, dependencies=[Depends(verify_docs_credentials)])
    async def swagger_ui():
        return get_swagger_ui_html(
            openapi_url="/openapi.json",
            title=app.title + " — Swagger UI",
        )

    @app.get(
        "/openapi.json",
        include_in_schema=False,
        dependencies=[Depends(verify_docs_credentials)],
    )
    async def openapi_json():
        return JSONResponse(app.openapi())


app = create_app()
