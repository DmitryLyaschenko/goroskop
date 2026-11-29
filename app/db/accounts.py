"""
Учёт пользователей: cookie-профили + задел под регистрацию.

Принцип приватности (152-ФЗ, ст. 18 ч. 5):
  Пока AUTH_ENABLED=false — персональные данные НА СЕРВЕРЕ НЕ ХРАНЯТСЯ.
  Профиль живёт в cookie браузера, сервер его не пишет на диск.

  Таблицы ниже создаются пустыми и заполняются только при включённой
  регистрации, на сервере в РФ. Поля с персональными данными имеют
  суффикс _enc и хранятся зашифрованными (ключ PROFILE_ENC_KEY в .env).
"""

import os
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "accounts.db"

AUTH_ENABLED = os.getenv("AUTH_ENABLED", "false").lower() in ("1", "true", "yes")

SCHEMA = """
-- Пользователь. auth_provider: cookie | email | google | yandex
CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid           TEXT NOT NULL UNIQUE,
    created_at     REAL NOT NULL,
    auth_provider  TEXT NOT NULL DEFAULT 'cookie',
    auth_subject   TEXT,               -- id у провайдера (email, sub из OAuth)
    email_enc      TEXT                -- зашифрованный email, NULL для cookie
);

-- Профиль рождения. Все поля с ПДн — зашифрованы.
CREATE TABLE IF NOT EXISTS profiles (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id            INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label              TEXT,           -- «Я», «Жена», произвольная метка
    name_enc           TEXT,
    birth_date_enc     TEXT,
    birth_time_enc     TEXT,
    birth_place_enc    TEXT,
    tz                 TEXT,
    lat                REAL,
    lon                REAL,
    created_at         REAL NOT NULL
);

-- История расчётов. result_text хранится только если пользователь
-- разрешил; иначе остаётся NULL и результат не воспроизводится.
CREATE TABLE IF NOT EXISTS calc_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id  INTEGER REFERENCES profiles(id) ON DELETE CASCADE,
    mode        TEXT NOT NULL,
    created_at  REAL NOT NULL,
    result_enc  TEXT
);

CREATE INDEX IF NOT EXISTS idx_users_uuid ON users(uuid);
CREATE INDEX IF NOT EXISTS idx_profiles_user ON profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_history_profile ON calc_history(profile_id);
"""


def init_accounts_db() -> None:
    """Создаёт пустые таблицы. Персональных данных не пишет."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(SCHEMA)
        conn.commit()


def ensure_cookie_user(conn: sqlite3.Connection, uuid: str) -> int:
    """
    Возвращает id пользователя по uuid, создавая запись при первом обращении.
    Пишет только uuid и время — никаких персональных данных.
    """
    import time
    row = conn.execute("SELECT id FROM users WHERE uuid = ?", (uuid,)).fetchone()
    if row:
        return row[0]
    cur = conn.execute(
        "INSERT INTO users (uuid, created_at, auth_provider) VALUES (?, ?, 'cookie')",
        (uuid, time.time()),
    )
    return cur.lastrowid
