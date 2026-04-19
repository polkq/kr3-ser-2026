"""SQLite: пользователи (8.1) и Todo (8.2)."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator, Iterable, Optional

from config import get_settings


def _db_path() -> Path:
    p = Path(get_settings().database_path)
    if not p.is_absolute():
        p = Path(__file__).resolve().parent / p
    return p


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def get_db_connection() -> Generator[sqlite3.Connection, None, None]:
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'guest'
        );

        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            completed INTEGER NOT NULL DEFAULT 0
        );
        """
    )
    conn.commit()


def row_to_user_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "username": row["username"],
        "hashed_password": row["password"],
        "role": row["role"] or "guest",
    }


def iter_users(conn: sqlite3.Connection) -> Iterable[sqlite3.Row]:
    return conn.execute("SELECT id, username, password, role FROM users").fetchall()


def find_user_by_username_digest(
    conn: sqlite3.Connection, username: str
) -> Optional[dict[str, Any]]:
    from secrets import compare_digest

    for row in iter_users(conn):
        if compare_digest(username.encode("utf-8"), row["username"].encode("utf-8")):
            return row_to_user_dict(row)
    return None


def get_user_by_exact_username(conn: sqlite3.Connection, username: str) -> Optional[dict[str, Any]]:
    row = conn.execute(
        "SELECT id, username, password, role FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    return row_to_user_dict(row) if row else None


def insert_user(
    conn: sqlite3.Connection,
    *,
    username: str,
    password_hash: str,
    role: str = "guest",
) -> None:
    conn.execute(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        (username, password_hash, role),
    )
    conn.commit()


def create_todo(conn: sqlite3.Connection, title: str, description: str) -> dict[str, Any]:
    cur = conn.execute(
        "INSERT INTO todos (title, description, completed) VALUES (?, ?, 0)",
        (title, description),
    )
    conn.commit()
    tid = int(cur.lastrowid)
    return get_todo(conn, tid)  # type: ignore[return-value]


def get_todo(conn: sqlite3.Connection, todo_id: int) -> Optional[dict[str, Any]]:
    row = conn.execute(
        "SELECT id, title, description, completed FROM todos WHERE id = ?",
        (todo_id,),
    ).fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "completed": bool(row["completed"]),
    }


def update_todo(
    conn: sqlite3.Connection,
    todo_id: int,
    *,
    title: str,
    description: str,
    completed: bool,
) -> Optional[dict[str, Any]]:
    cur = conn.execute(
        """
        UPDATE todos SET title = ?, description = ?, completed = ?
        WHERE id = ?
        """,
        (title, description, 1 if completed else 0, todo_id),
    )
    conn.commit()
    if cur.rowcount == 0:
        return None
    return get_todo(conn, todo_id)


def delete_todo(conn: sqlite3.Connection, todo_id: int) -> bool:
    cur = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    conn.commit()
    return cur.rowcount > 0


def list_todos(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, title, description, completed FROM todos ORDER BY id"
    ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "description": r["description"],
            "completed": bool(r["completed"]),
        }
        for r in rows
    ]
