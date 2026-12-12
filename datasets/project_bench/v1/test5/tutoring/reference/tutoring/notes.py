"""Progress notes written by tutors after sessions, and links that share them with guardians."""

from __future__ import annotations

import random
import sqlite3
import string
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

TOKEN_ALPHABET = string.ascii_letters + string.digits
TOKEN_LENGTH = 24

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL,
    tutor_id TEXT NOT NULL,
    subject_code TEXT NOT NULL,
    written_on TEXT NOT NULL,
    score INTEGER,
    body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS share_links (
    token TEXT PRIMARY KEY,
    student_id TEXT NOT NULL,
    expires_on TEXT NOT NULL
);
"""

COLUMNS = "student_id, tutor_id, subject_code, written_on, score, body"


@dataclass(frozen=True)
class Note:
    """A tutor's note on a student's progress; ``score`` is an optional 1 to 10 mark."""

    student_id: str
    tutor_id: str
    subject_code: str
    written_on: date
    body: str
    score: int | None = None


def _note(row: tuple) -> Note:
    student_id, tutor_id, subject_code, written_on, score, body = row
    return Note(student_id, tutor_id, subject_code, date.fromisoformat(written_on), body, score)


class NoteStore:
    """Notes and share links kept in an SQLite database."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._conn.executescript(SCHEMA)

    def add(self, note: Note) -> None:
        """Save a note."""
        if note.score is not None and not 1 <= note.score <= 10:
            raise ValueError("score must be between 1 and 10")
        self._conn.execute(
            "INSERT INTO notes (student_id, tutor_id, subject_code, written_on, score, body) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (note.student_id, note.tutor_id, note.subject_code,
             note.written_on.isoformat(), note.score, note.body),
        )

    def for_student(self, student_id: str) -> list[Note]:
        """The student's notes, newest first."""
        return self.for_students([student_id]).get(student_id, [])

    def for_students(self, student_ids: Sequence[str]) -> dict[str, list[Note]]:
        """Notes of several students at once, each list newest first."""
        if not student_ids:
            return {}
        placeholders = ", ".join("?" for _ in student_ids)
        rows = self._conn.execute(
            f"SELECT {COLUMNS} FROM notes WHERE student_id IN ({placeholders}) "
            "ORDER BY written_on DESC, id DESC",
            tuple(student_ids),
        ).fetchall()
        grouped: dict[str, list[Note]] = {}
        for row in rows:
            grouped.setdefault(row[0], []).append(_note(row))
        return grouped

    def create_share_link(self, student_id: str, expires_on: date) -> str:
        """Create a token that lets a guardian read the student's notes.

        Whoever holds the token can read the notes until the end of ``expires_on``.
        """
        token = "".join(random.SystemRandom().choices(TOKEN_ALPHABET, k=TOKEN_LENGTH))
        self._conn.execute(
            "INSERT INTO share_links (token, student_id, expires_on) VALUES (?, ?, ?)",
            (token, student_id, expires_on.isoformat()),
        )
        return token

    def notes_for_token(self, token: str, today: date) -> list[Note]:
        """The notes behind a share link; LookupError when it is unknown or expired."""
        row = self._conn.execute(
            "SELECT student_id, expires_on FROM share_links WHERE token = ?", (token,)
        ).fetchone()
        if row is None or date.fromisoformat(row[1]) < today:
            raise LookupError("this link is not valid")
        return self.for_student(row[0])
