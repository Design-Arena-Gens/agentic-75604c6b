"""SQLite helpers for MelodyForge bot."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .config import CONFIG


@dataclass
class UserRecord:
    user_id: int
    mode: str
    interactions: int
    preferences: dict[str, Any]


_DB_PATH = CONFIG.db_path
_DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def initialize_db() -> None:
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                mode TEXT NOT NULL DEFAULT 'basic',
                interactions INTEGER NOT NULL DEFAULT 0,
                preferences TEXT,
                last_ad_counter INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                track_title TEXT NOT NULL,
                artist TEXT,
                source_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
            """
        )
        conn.commit()


@contextmanager
def _get_conn() -> Iterable[sqlite3.Connection]:
    conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
    try:
        yield conn
    finally:
        conn.close()


def get_or_create_user(user_id: int) -> UserRecord:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT user_id, mode, interactions, preferences FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO users (user_id, mode, interactions, preferences, last_ad_counter) VALUES (?, 'basic', 0, ?, 0)",
                (user_id, json.dumps({"favorite_artists": []})),
            )
            conn.commit()
            return UserRecord(user_id=user_id, mode="basic", interactions=0, preferences={"favorite_artists": []})

        preferences = json.loads(row[3]) if row[3] else {}
        return UserRecord(user_id=row[0], mode=row[1], interactions=row[2], preferences=preferences)


def update_user_mode(user_id: int, mode: str) -> None:
    with _get_conn() as conn:
        conn.execute("UPDATE users SET mode = ? WHERE user_id = ?", (mode, user_id))
        conn.commit()


def update_preferences(user_id: int, preferences: dict[str, Any]) -> None:
    with _get_conn() as conn:
        conn.execute("UPDATE users SET preferences = ? WHERE user_id = ?", (json.dumps(preferences), user_id))
        conn.commit()


def increment_interactions(user_id: int) -> int:
    with _get_conn() as conn:
        conn.execute("UPDATE users SET interactions = interactions + 1, last_ad_counter = last_ad_counter + 1 WHERE user_id = ?", (user_id,))
        conn.commit()
        value = conn.execute("SELECT interactions FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return value[0] if value else 0


def should_show_ad(user_id: int, threshold: int) -> bool:
    with _get_conn() as conn:
        row = conn.execute("SELECT last_ad_counter FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if row and row[0] >= threshold:
            conn.execute("UPDATE users SET last_ad_counter = 0 WHERE user_id = ?", (user_id,))
            conn.commit()
            return True
        return False


def log_download(user_id: int, track_title: str, artist: str | None, source_url: str | None) -> None:
    with _get_conn() as conn:
        conn.execute(
            "INSERT INTO downloads (user_id, track_title, artist, source_url) VALUES (?, ?, ?, ?)",
            (user_id, track_title, artist, source_url),
        )
        conn.commit()


def get_recent_downloads(user_id: int, limit: int = 5) -> list[dict[str, Any]]:
    with _get_conn() as conn:
        cursor = conn.execute(
            "SELECT track_title, artist FROM downloads WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        )
        columns = [description[0] for description in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
