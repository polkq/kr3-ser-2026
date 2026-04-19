# Контрольная работа №3 — FastAPI (6.1–6.5, 7.1, 8.1–8.2)

Монолитное приложение: HTTP Basic и JWT, PassLib (bcrypt), SQLite, RBAC, режимы **DEV/PROD** для документации, rate limiting (**slowapi**).

## Быстрый старт

```powershell
cd c:\Users\Kuzki\OneDrive\Desktop\kr3
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python init_db.py
uvicorn main:app --reload
```

В `requirements.txt` зафиксирован диапазон **`bcrypt<4.1`**: так PassLib 1.7.x стабильно работает с библиотекой `bcrypt` (в 4.1+ изменились внутренние атрибуты модуля).

По умолчанию: `MODE=DEV`, API на http://127.0.0.1:8000

### Переменные окружения

Скопируйте `.env.example` в `.env` и при необходимости измените значения. Реальные секреты в репозиторий не коммитить; `.env` в `.gitignore`.

## Структура проекта

| Файл | Назначение |
|------|------------|
| `main.py` | Приложение FastAPI, маршруты |
| `config.py` | `pydantic-settings`, `MODE`, JWT, путь к БД |
| `database.py` | SQLite, `get_db_connection()`, схемы `users` и `todos` |
| `dependencies.py` | Basic `auth_user`, JWT, RBAC, Basic для `/docs` |
| `security.py` | bcrypt (PassLib), создание/разбор JWT |
| `models.py` | Pydantic: `UserBase`, `User`, `UserInDB`, Todo, логин |
| `init_db.py` | Однократное создание таблиц и тестовых пользователей |

**Примечание (8.1 + 7.1):** в таблице `users` кроме полей из задания 8.1 (`id`, `username`, `password`) добавлено поле **`role`** (`admin` / `user` / `guest`) для RBAC. В колонке `password` хранится **хеш bcrypt** (требования 6.2/6.5); в методичке для 8.1 допускается открытый пароль — здесь выбран единый безопасный вариант.

## Тестовые учётные записи (после `init_db.py`)

| Логин | Пароль | Роль |
|--------|--------|------|
| admin | adminpass | admin |
| alice | alicepass | user |
| gina | ginapass | guest |

Новые пользователи через `POST /register` получают роль **guest**.

## Соответствие заданиям

### 6.1–6.2

- `GET /login` — **HTTP Basic**, поиск пользователя с `secrets.compare_digest` по имени, проверка пароля через **PassLib/bcrypt**, ответ `{"message": "Welcome, <username>!"}`.
- Модели: `UserBase`, `User`, `UserInDB` (в БД только хеш).

### 6.3

- `MODE=DEV`: `/docs` и `/openapi.json` под **Basic** (`DOCS_USER`, `DOCS_PASSWORD`), `secrets.compare_digest`, `WWW-Authenticate: Basic`, `include_in_schema=False`. **`/redoc` скрыт** (маршрута нет).
- `MODE=PROD`: обращения к `/docs`, `/openapi.json`, `/redoc` → **404**.

### 6.4–6.5

- `POST /login` (JSON) → JWT (`access_token`, `token_type: bearer`), срок жизни из `ACCESS_TOKEN_EXPIRE_MINUTES`.
- Ошибки: **404** `User not found`, **401** `Authorization failed` (как в 6.5).
- `GET /protected_resource` — заголовок `Authorization: Bearer …`; для гостя — **403** (роли **admin** и **user**).
- `POST /register`: bcrypt, **409** `User already exists`, **201** и сообщение из 6.5.
- Rate limit (**slowapi**): регистрация **1/мин**, JWT-логин **5/мин**.

### 7.1 (RBAC)

Роли: **admin**, **user**, **guest**. Права на ресурсе **Todo** (8.2):

- **guest**: только чтение `GET /todos`, `GET /todos/{id}`.
- **user**: чтение + создание/изменение (`POST`, `PUT`).
- **admin**: всё выше + `DELETE`.

Дополнительно: `GET /rbac/guest/ping`, `POST /rbac/user/action`, `DELETE /rbac/admin/maintenance`.

### 8.1

- SQLite, `database.py`, `get_db_connection()`, таблица **`users`**, скрипт **`init_db.py`** (`CREATE TABLE IF NOT EXISTS`).

### 8.2

- Таблица **`todos`**, CRUD: `POST /todos`, `GET /todos/{id}`, `PUT /todos/{id}`, `DELETE /todos/{id}` (с JWT и RBAC как выше).

## Примеры `curl` (Windows можно использовать `Invoke-RestMethod`)

**Basic, задание 6.2:**

```bash
curl -u admin:adminpass http://127.0.0.1:8000/login
```

**JWT-логин:**

```bash
curl -X POST http://127.0.0.1:8000/login -H "Content-Type: application/json" -d "{\"username\":\"admin\",\"password\":\"adminpass\"}"
```

**Защищённый ресурс (подставьте токен):**

```bash
curl http://127.0.0.1:8000/protected_resource -H "Authorization: Bearer <access_token>"
```

**Регистрация:**

```bash
curl -X POST http://127.0.0.1:8000/register -H "Content-Type: application/json" -d "{\"username\":\"newuser\",\"password\":\"secret123\"}"
```

**Документация в DEV:**

```bash
curl -i -u docs:docssecret http://127.0.0.1:8000/docs
```

**PROD (должен быть 404):**

```bash
set MODE=PROD
uvicorn main:app --reload
curl -i http://127.0.0.1:8000/docs
```

## Недопустимый `MODE`

При значении не **DEV** и не **PROD** приложение падает при старте (`ValueError` из `normalize_mode`).

## Кэш настроек

`get_settings()` кэшируется (`lru_cache`). Меняйте `.env` и перезапускайте процесс `uvicorn`.
