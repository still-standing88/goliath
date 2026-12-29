"""SQLite-backed key/value store shared by Settings and KeyConfig.

The task brief calls for "configurable hotkeys and settings stored in
SQLite (same old system implemented there from xpad)" -- i.e. keep the
existing category/key -> value store *shape* (Settings.get(category, key,
default) / KeyConfig.get(category, action)) that the rest of the app
already expects, but back it with a SQLite database under ~/.goliath
instead of the JSON files XPad used.

One physical database (``goliath.db``) holds two tables so a single file
covers both settings and hotkeys (and anything else added later, e.g.
window layout) without multiplying connections/locks.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Optional

from core.util.functions import get_user_data_dir

_DB_FILENAME = "goliath.db"
_lock = threading.Lock()
_connection: Optional[sqlite3.Connection] = None


def get_db_path() -> Path:
    return get_user_data_dir() / _DB_FILENAME


def get_connection() -> sqlite3.Connection:
    global _connection
    with _lock:
        if _connection is None:
            _connection = sqlite3.connect(str(get_db_path()), check_same_thread=False)
            _connection.execute("PRAGMA journal_mode=WAL")
            _connection.execute(
                """
                CREATE TABLE IF NOT EXISTS kv_store (
                    store TEXT NOT NULL,
                    category TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT,
                    PRIMARY KEY (store, category, key)
                )
                """
            )
            _connection.commit()
        return _connection


def close_connection() -> None:
    global _connection
    with _lock:
        if _connection is not None:
            _connection.close()
            _connection = None


class SqliteKeyValueStore:
    """Namespaced (by `store` name) category/key -> JSON-value store.

    Two categories/keys with the same names in different `store` namespaces
    (e.g. "settings" vs "hotkeys") never collide -- each caller (Settings,
    KeyConfig, ...) passes its own `store` name.
    """

    def __init__(self, store: str):
        self.store = store

    def get_all(self) -> dict:
        conn = get_connection()
        with _lock:
            rows = conn.execute(
                "SELECT category, key, value FROM kv_store WHERE store = ?", (self.store,)
            ).fetchall()
        data: dict = {}
        for category, key, raw_value in rows:
            try:
                value = json.loads(raw_value) if raw_value is not None else None
            except (ValueError, TypeError):
                value = raw_value
            data.setdefault(category, {})[key] = value
        return data

    def set_all(self, data: dict) -> None:
        conn = get_connection()
        with _lock:
            conn.execute("DELETE FROM kv_store WHERE store = ?", (self.store,))
            rows = [
                (self.store, category, key, json.dumps(value))
                for category, kv in data.items()
                for key, value in kv.items()
            ]
            if rows:
                conn.executemany(
                    "INSERT INTO kv_store (store, category, key, value) VALUES (?, ?, ?, ?)",
                    rows,
                )
            conn.commit()

    def set_value(self, category: str, key: str, value: Any) -> None:
        conn = get_connection()
        with _lock:
            conn.execute(
                """
                INSERT INTO kv_store (store, category, key, value) VALUES (?, ?, ?, ?)
                ON CONFLICT(store, category, key) DO UPDATE SET value = excluded.value
                """,
                (self.store, category, key, json.dumps(value)),
            )
            conn.commit()

    def clear(self) -> None:
        conn = get_connection()
        with _lock:
            conn.execute("DELETE FROM kv_store WHERE store = ?", (self.store,))
            conn.commit()
