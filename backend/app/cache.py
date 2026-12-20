import hashlib
import json
import sqlite3
from datetime import datetime, timezone, timedelta

from app.config import settings


def _connect():
    conn = sqlite3.connect(settings.database_path)
    conn.execute("CREATE TABLE IF NOT EXISTS checks (id TEXT PRIMARY KEY, cache_key TEXT, created_at TEXT, input_type TEXT, input_summary TEXT, result TEXT)")
    conn.execute("CREATE INDEX IF NOT EXISTS checks_cache_key ON checks(cache_key)")
    return conn


def cache_key(input_type: str, content: str, max_claims: int) -> str:
    return hashlib.sha256(f"{input_type}\0{' '.join(content.split())}\0{max_claims}".encode()).hexdigest()


def get_cached(key: str):
    with _connect() as conn:
        row = conn.execute("SELECT result FROM checks WHERE cache_key=? ORDER BY created_at DESC LIMIT 1", (key,)).fetchone()
    if not row: return None
    result = json.loads(row[0])
    try:
        created = datetime.fromisoformat(result["created_at"].replace("Z", "+00:00"))
    except (KeyError, ValueError):
        return None
    if datetime.now(timezone.utc) - created > timedelta(seconds=max(0, settings.cache_ttl_seconds)):
        return None
    return result


def save(result: dict, key: str, input_type: str):
    with _connect() as conn:
        conn.execute("INSERT INTO checks VALUES (?, ?, ?, ?, ?, ?)", (result["id"], key, result["created_at"], input_type, result["input_summary"], json.dumps(result)))


def history(limit: int):
    with _connect() as conn:
        rows = conn.execute("SELECT id, created_at, input_type, input_summary, json_extract(result, '$.overall_verdict'), json_extract(result, '$.overall_confidence'), json_array_length(json_extract(result, '$.claims')) FROM checks ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(zip(("id", "created_at", "input_type", "input_summary", "overall_verdict", "overall_confidence", "claim_count"), row)) for row in rows]


def get_check(check_id: str):
    with _connect() as conn:
        row = conn.execute("SELECT result FROM checks WHERE id=?", (check_id,)).fetchone()
    return json.loads(row[0]) if row else None
