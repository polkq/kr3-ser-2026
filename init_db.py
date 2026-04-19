"""
Создание таблиц (8.1, 8.2) и тестовых пользователей с ролями (7.1).

Запустите один раз: python init_db.py
"""

import database as db
import security


def main() -> None:
    conn = db.connect()
    db.ensure_schema(conn)
    n = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    if n > 0:
        print("Таблицы уже инициализированы, сид пропущен.")
        conn.close()
        return

    seed = [
        ("admin", "adminpass", "admin"),
        ("alice", "alicepass", "user"),
        ("gina", "ginapass", "guest"),
    ]
    for username, password, role in seed:
        db.insert_user(
            conn,
            username=username,
            password_hash=security.hash_password(password),
            role=role,
        )
    print(
        "Готово. Тестовые учётные записи:\n"
        "  admin / adminpass (роль admin)\n"
        "  alice / alicepass (роль user)\n"
        "  gina / ginapass (роль guest)"
    )
    conn.close()


if __name__ == "__main__":
    main()
