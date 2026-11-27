"""Бизнес-логика тренажёра, словаря и аналитики."""

from __future__ import annotations

import random
import sqlite3
from typing import Any

from .db import MAX_STARS, ensure_progress_rows, utcnow
from .parsing import ParseError, parse_raw


def list_words(conn: sqlite3.Connection, q: str | None = None) -> list[dict[str, Any]]:
    ensure_progress_rows(conn)
    if q:
        escaped = (
            q.strip()
            .lower()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        like = f"%{escaped}%"
        rows = conn.execute(
            """
            SELECT w.id, w.text, w.stress_index, w.raw, w.created_at,
                   p.stars, p.fails, p.correct_count, p.attempts,
                   p.last_seen_at, p.mastered_at
            FROM words w
            LEFT JOIN progress p ON p.word_id = w.id
            WHERE lower(w.text) LIKE ? ESCAPE '\\'
               OR lower(w.raw) LIKE ? ESCAPE '\\'
            ORDER BY w.text COLLATE NOCASE
            """,
            (like, like),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT w.id, w.text, w.stress_index, w.raw, w.created_at,
                   p.stars, p.fails, p.correct_count, p.attempts,
                   p.last_seen_at, p.mastered_at
            FROM words w
            LEFT JOIN progress p ON p.word_id = w.id
            ORDER BY w.text COLLATE NOCASE
            """
        ).fetchall()
    return [dict(r) for r in rows]


def add_word(conn: sqlite3.Connection, raw: str) -> dict[str, Any]:
    parsed = parse_raw(raw)
    now = utcnow()
    try:
        cur = conn.execute(
            "INSERT INTO words (text, stress_index, raw, created_at) VALUES (?, ?, ?, ?)",
            (parsed.text, parsed.stress_index, parsed.raw, now),
        )
    except sqlite3.IntegrityError as exc:
        raise ParseError(f"Слово «{parsed.text}» уже есть в базе") from exc

    word_id = cur.lastrowid
    conn.execute("INSERT INTO progress (word_id) VALUES (?)", (word_id,))
    row = conn.execute(
        """
        SELECT w.id, w.text, w.stress_index, w.raw, w.created_at,
               p.stars, p.fails, p.correct_count, p.attempts
        FROM words w JOIN progress p ON p.word_id = w.id
        WHERE w.id = ?
        """,
        (word_id,),
    ).fetchone()
    return dict(row)


def delete_word(conn: sqlite3.Connection, word_id: int) -> bool:
    cur = conn.execute("DELETE FROM words WHERE id = ?", (word_id,))
    return cur.rowcount > 0


def reset_progress(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM attempts")
    conn.execute(
        """
        UPDATE progress
        SET stars = 0, fails = 0, correct_count = 0, attempts = 0,
            last_seen_at = NULL, mastered_at = NULL
        """
    )


def _active_pool(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    ensure_progress_rows(conn)
    return conn.execute(
        """
        SELECT w.id, w.text, w.stress_index, w.raw,
               p.stars, p.fails, p.correct_count, p.attempts
        FROM words w
        JOIN progress p ON p.word_id = w.id
        WHERE p.stars < ?
        """,
        (MAX_STARS,),
    ).fetchall()


def pick_next_word(conn: sqlite3.Connection) -> dict[str, Any] | None:
    pool = _active_pool(conn)
    if not pool:
        return None

    weights = []
    for row in pool:
        fails = row["fails"] or 0
        stars = row["stars"] or 0
        # Ошибки и недоученные слова попадаются чаще
        weights.append(1 + fails * 3 + (MAX_STARS - stars))

    chosen = random.choices(pool, weights=weights, k=1)[0]
    return {
        "id": chosen["id"],
        "text": chosen["text"],
        "stress_index": chosen["stress_index"],
        "raw": chosen["raw"],
        "stars": chosen["stars"],
        "fails": chosen["fails"],
    }


def answer_word(conn: sqlite3.Connection, word_id: int, chosen_index: int) -> dict[str, Any]:
    word = conn.execute(
        "SELECT id, text, stress_index, raw FROM words WHERE id = ?",
        (word_id,),
    ).fetchone()
    if not word:
        raise LookupError("Слово не найдено")

    ensure_progress_rows(conn)
    prog = conn.execute(
        "SELECT * FROM progress WHERE word_id = ?",
        (word_id,),
    ).fetchone()
    if not prog:
        conn.execute("INSERT INTO progress (word_id) VALUES (?)", (word_id,))
        prog = conn.execute(
            "SELECT * FROM progress WHERE word_id = ?",
            (word_id,),
        ).fetchone()

    correct = int(chosen_index == word["stress_index"])
    now = utcnow()
    stars = prog["stars"]
    fails = prog["fails"]
    correct_count = prog["correct_count"]
    attempts = prog["attempts"] + 1
    mastered_at = prog["mastered_at"]

    if correct:
        stars = min(MAX_STARS, stars + 1)
        correct_count += 1
        if stars >= MAX_STARS and not mastered_at:
            mastered_at = now
    else:
        stars = max(0, stars - 1)
        fails += 1
        mastered_at = None

    conn.execute(
        """
        UPDATE progress
        SET stars = ?, fails = ?, correct_count = ?, attempts = ?,
            last_seen_at = ?, mastered_at = ?
        WHERE word_id = ?
        """,
        (stars, fails, correct_count, attempts, now, mastered_at, word_id),
    )
    conn.execute(
        """
        INSERT INTO attempts (word_id, correct, chosen_index, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (word_id, correct, chosen_index, now),
    )

    return {
        "correct": bool(correct),
        "stress_index": word["stress_index"],
        "chosen_index": chosen_index,
        "text": word["text"],
        "stars": stars,
        "mastered": stars >= MAX_STARS,
        "message": (
            "Верно! Слово выучено ★★★"
            if correct and stars >= MAX_STARS
            else "Верно!"
            if correct
            else f"Неверно. Ударение: позиция {word['stress_index'] + 1}"
        ),
    }


def progress_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    ensure_progress_rows(conn)
    total = conn.execute("SELECT COUNT(*) AS c FROM words").fetchone()["c"]
    mastered = conn.execute(
        "SELECT COUNT(*) AS c FROM progress WHERE stars >= ?",
        (MAX_STARS,),
    ).fetchone()["c"]
    started = conn.execute(
        "SELECT COUNT(*) AS c FROM progress WHERE attempts > 0"
    ).fetchone()["c"]
    return {
        "total": total,
        "mastered": mastered,
        "started": started,
        "remaining": max(0, total - mastered),
        "percent": round((mastered / total) * 100, 1) if total else 0.0,
        "max_stars": MAX_STARS,
    }


def analytics(conn: sqlite3.Connection) -> dict[str, Any]:
    summary = progress_summary(conn)

    totals = conn.execute(
        """
        SELECT
            COUNT(*) AS total_attempts,
            COALESCE(SUM(correct), 0) AS correct_attempts,
            COALESCE(SUM(1 - correct), 0) AS wrong_attempts
        FROM attempts
        """
    ).fetchone()

    total_attempts = totals["total_attempts"] or 0
    correct_attempts = totals["correct_attempts"] or 0
    accuracy = (
        round((correct_attempts / total_attempts) * 100, 1) if total_attempts else 0.0
    )

    star_dist = {
        str(i): conn.execute(
            "SELECT COUNT(*) AS c FROM progress WHERE stars = ?", (i,)
        ).fetchone()["c"]
        for i in range(MAX_STARS + 1)
    }

    hard_words = [
        dict(r)
        for r in conn.execute(
            """
            SELECT w.id, w.text, w.raw, p.stars, p.fails, p.attempts, p.correct_count
            FROM progress p
            JOIN words w ON w.id = p.word_id
            WHERE p.fails > 0
            ORDER BY p.fails DESC, p.attempts DESC
            LIMIT 15
            """
        ).fetchall()
    ]

    recent = [
        dict(r)
        for r in conn.execute(
            """
            SELECT a.id, a.correct, a.chosen_index, a.created_at,
                   w.text, w.stress_index, w.raw
            FROM attempts a
            JOIN words w ON w.id = a.word_id
            ORDER BY a.id DESC
            LIMIT 20
            """
        ).fetchall()
    ]

    by_day = [
        dict(r)
        for r in conn.execute(
            """
            SELECT substr(created_at, 1, 10) AS day,
                   COUNT(*) AS attempts,
                   SUM(correct) AS correct
            FROM attempts
            GROUP BY day
            ORDER BY day DESC
            LIMIT 14
            """
        ).fetchall()
    ]
    by_day.reverse()

    return {
        "summary": summary,
        "total_attempts": total_attempts,
        "correct_attempts": correct_attempts,
        "wrong_attempts": totals["wrong_attempts"] or 0,
        "accuracy": accuracy,
        "star_distribution": star_dist,
        "hard_words": hard_words,
        "recent_attempts": recent,
        "by_day": by_day,
    }
