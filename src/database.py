"""SQLite helpers for the Citizen Crime Reporter."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS tips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    details TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    is_anonymous INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    report_id INTEGER,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    severity TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (report_id) REFERENCES reports(id)
);

CREATE TABLE IF NOT EXISTS settings (
    user_id INTEGER PRIMARY KEY,
    alert_email INTEGER NOT NULL DEFAULT 1,
    alert_sms INTEGER NOT NULL DEFAULT 0,
    weekly_summary INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
"""


def connect(database: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize(database: str | Path) -> None:
    Path(database).parent.mkdir(parents=True, exist_ok=True)
    with connect(database) as connection:
        connection.executescript(SCHEMA)


def create_user(
    database: str | Path,
    username: str,
    password: str,
    full_name: str = "",
) -> int:
    with connect(database) as connection:
        cursor = connection.execute(
            "INSERT INTO users (username, password_hash, full_name) VALUES (?, ?, ?)",
            (username.strip(), generate_password_hash(password), full_name.strip()),
        )
        return int(cursor.lastrowid)


def authenticate(database: str | Path, username: str, password: str) -> sqlite3.Row | None:
    with connect(database) as connection:
        user = connection.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.strip(),),
        ).fetchone()
    if user is None or not check_password_hash(user["password_hash"], password):
        return None
    return user


def get_user(database: str | Path, user_id: int) -> sqlite3.Row | None:
    with connect(database) as connection:
        return connection.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()


def get_user_settings(database: str | Path, user_id: int) -> sqlite3.Row:
    with connect(database) as connection:
        settings = connection.execute(
            "SELECT * FROM settings WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if settings is None:
            connection.execute(
                "INSERT INTO settings (user_id) VALUES (?)",
                (user_id,),
            )
            settings = connection.execute(
                "SELECT * FROM settings WHERE user_id = ?",
                (user_id,),
            ).fetchone()
    return settings


def update_settings(
    database: str | Path,
    user_id: int,
    *,
    alert_email: bool,
    alert_sms: bool,
    weekly_summary: bool,
) -> None:
    with connect(database) as connection:
        connection.execute(
            """
            INSERT INTO settings (
                user_id, alert_email, alert_sms, weekly_summary, updated_at
            ) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                alert_email = excluded.alert_email,
                alert_sms = excluded.alert_sms,
                weekly_summary = excluded.weekly_summary,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                user_id,
                int(alert_email),
                int(alert_sms),
                int(weekly_summary),
            ),
        )
