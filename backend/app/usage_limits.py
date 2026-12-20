"""Small SQLite-backed fixed-window counters for login and hosted API limits."""
from __future__ import annotations

import hashlib
import sqlite3
import time

from app.config import settings


def consume(scope: str, limit: int, window_seconds: int) -> tuple[bool, int]:
    """Count one request atomically and return (allowed, retry_after_seconds)."""
    now = int(time.time())
    window = max(1, int(window_seconds))
    start = now - (now % window)
    key = hashlib.sha256(f"{scope}\0{window}".encode()).hexdigest()
    with sqlite3.connect(settings.database_path, timeout=5) as conn:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS usage_limits (scope TEXT NOT NULL, window_start INTEGER NOT NULL, hits INTEGER NOT NULL, PRIMARY KEY(scope, window_start))"
        )
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "DELETE FROM usage_limits WHERE scope=? AND window_start < ?",
            (key, start - (2 * window)),
        )
        row = conn.execute(
            "SELECT hits FROM usage_limits WHERE scope=? AND window_start=?", (key, start)
        ).fetchone()
        hits = int(row[0]) if row else 0
        retry_after = max(1, window - (now - start))
        if hits >= limit:
            conn.commit()
            return False, retry_after
        if row:
            conn.execute(
                "UPDATE usage_limits SET hits=? WHERE scope=? AND window_start=?",
                (hits + 1, key, start),
            )
        else:
            conn.execute(
                "INSERT INTO usage_limits(scope, window_start, hits) VALUES(?,?,1)",
                (key, start),
            )
        conn.commit()
        return True, 0
