"""SQLite: схема, подключение, seed."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .parsing import ParseError, ParsedWord, parse_raw

ROOT = Path(__file__).resolve().parent.parent
WORDS_TXT = Path(os.environ.get("PROVERYATOR_WORDS", str(ROOT / "words.txt")))
MAX_STARS = 3


def db_path() -> Path:
    override = os.environ.get("PROVERYATOR_DB")
    if override:
        return Path(override)
    return ROOT / "data" / "proveryator.db"


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect(path: Path | None = None) -> sqlite3.Connection:
    target = path or db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def get_conn(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL UNIQUE COLLATE NOCASE,
    stress_index INTEGER NOT NULL,
    raw TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS progress (
    word_id INTEGER PRIMARY KEY REFERENCES words(id) ON DELETE CASCADE,
    stars INTEGER NOT NULL DEFAULT 0,
    fails INTEGER NOT NULL DEFAULT 0,
    correct_count INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_seen_at TEXT,
    mastered_at TEXT
);

CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    correct INTEGER NOT NULL,
    chosen_index INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_attempts_created ON attempts(created_at);
CREATE INDEX IF NOT EXISTS idx_attempts_word ON attempts(word_id);
CREATE INDEX IF NOT EXISTS idx_progress_stars ON progress(stars);
"""


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


def _read_words_txt(path: Path) -> dict[str, ParsedWord]:
    """text → ParsedWord; при дубликатах в файле побеждает последняя строка."""
    desired: dict[str, ParsedWord] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            parsed = parse_raw(line)
        except ParseError:
            continue
        desired[parsed.text] = parsed
    return desired


def sync_from_txt(conn: sqlite3.Connection, path: Path | None = None) -> dict[str, int]:
    """Привести таблицу words к содержимому .txt (источник истины).

    - новые строки → INSERT (+ progress)
    - то же слово, другой удар/raw → UPDATE (progress сохраняется)
    - слова, которых нет в файле → DELETE (progress/attempts каскадом)
    """
    source = path or WORDS_TXT
    if not source.exists():
        return {"added": 0, "updated": 0, "removed": 0}

    desired = _read_words_txt(source)
    existing = {
        row["text"]: dict(row)
        for row in conn.execute(
            "SELECT id, text, stress_index, raw FROM words"
        ).fetchall()
    }

    now = utcnow()
    added = updated = 0

    for text, parsed in desired.items():
        row = existing.get(text)
        if row is None:
            cur = conn.execute(
                "INSERT INTO words (text, stress_index, raw, created_at) VALUES (?, ?, ?, ?)",
                (parsed.text, parsed.stress_index, parsed.raw, now),
            )
            conn.execute(
                "INSERT INTO progress (word_id) VALUES (?)",
                (cur.lastrowid,),
            )
            added += 1
        elif row["stress_index"] != parsed.stress_index or row["raw"] != parsed.raw:
            conn.execute(
                "UPDATE words SET stress_index = ?, raw = ? WHERE id = ?",
                (parsed.stress_index, parsed.raw, row["id"]),
            )
            updated += 1

    stale_ids = [row["id"] for text, row in existing.items() if text not in desired]
    removed = 0
    if stale_ids:
        placeholders = ",".join("?" * len(stale_ids))
        cur = conn.execute(
            f"DELETE FROM words WHERE id IN ({placeholders})",
            stale_ids,
        )
        removed = cur.rowcount

    return {"added": added, "updated": updated, "removed": removed}


def seed_from_txt(conn: sqlite3.Connection, path: Path | None = None) -> int:
    """Совместимость: возвращает число добавленных слов после sync."""
    return sync_from_txt(conn, path)["added"]


def ensure_progress_rows(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        INSERT INTO progress (word_id)
        SELECT id FROM words
        WHERE id NOT IN (SELECT word_id FROM progress)
        """
    )


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)
