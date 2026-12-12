"""Building and electrical permits, tracked in the office SQLite database."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date

TRANSITIONS = {
    "draft": {"submitted"},
    "submitted": {"approved", "rejected"},
    "rejected": {"submitted"},
    "approved": {"inspected"},
    "inspected": set(),
}
SORTABLE_COLUMNS = ("permit_id", "jurisdiction", "status", "updated_on")

SCHEMA = """
CREATE TABLE IF NOT EXISTS permits (
    permit_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    status TEXT NOT NULL,
    updated_on TEXT NOT NULL
)
"""


@dataclass(frozen=True)
class Permit:
    """One permit application as stored."""

    permit_id: str
    job_id: str
    jurisdiction: str
    status: str
    updated_on: date


def _to_permit(row: tuple) -> Permit:
    permit_id, job_id, jurisdiction, status, updated_on = row
    return Permit(permit_id, job_id, jurisdiction, status, date.fromisoformat(updated_on))


class PermitStore:
    """Permit applications and their status, one row per permit."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.conn.execute(SCHEMA)

    def add(self, permit_id: str, job_id: str, jurisdiction: str, today: date) -> Permit:
        """Open a new application in draft."""
        self.conn.execute(
            "INSERT INTO permits VALUES (?, ?, ?, ?, ?)",
            (permit_id, job_id, jurisdiction, "draft", today.isoformat()),
        )
        return Permit(permit_id, job_id, jurisdiction, "draft", today)

    def get(self, permit_id: str) -> Permit | None:
        """One permit, or None when the id is unknown."""
        row = self.conn.execute(
            "SELECT permit_id, job_id, jurisdiction, status, updated_on FROM permits "
            "WHERE permit_id = ?",
            (permit_id,),
        ).fetchone()
        return None if row is None else _to_permit(row)

    def advance(self, permit_id: str, status: str, today: date) -> Permit:
        """Move a permit to its next status; only the transitions in TRANSITIONS are allowed."""
        permit = self.get(permit_id)
        if permit is None:
            raise KeyError(permit_id)
        if status not in TRANSITIONS[permit.status]:
            raise ValueError(f"cannot go from {permit.status} to {status}")
        self.conn.execute(
            "UPDATE permits SET status = ?, updated_on = ? WHERE permit_id = ?",
            (status, today.isoformat(), permit_id),
        )
        return Permit(permit_id, permit.job_id, permit.jurisdiction, status, today)

    def in_jurisdiction(self, jurisdiction: str) -> list[Permit]:
        """All permits filed with one city or county, as typed on the job form."""
        rows = self.conn.execute(
            "SELECT permit_id, job_id, jurisdiction, status, updated_on FROM permits "
            "WHERE jurisdiction = ? ORDER BY permit_id",
            (jurisdiction,),
        ).fetchall()
        return [_to_permit(row) for row in rows]

    def listing(self, order_by: str = "permit_id") -> list[Permit]:
        """Every permit, sorted by one of SORTABLE_COLUMNS for the office board."""
        if order_by not in SORTABLE_COLUMNS:
            raise ValueError(f"cannot sort by {order_by!r}")
        rows = self.conn.execute(
            "SELECT permit_id, job_id, jurisdiction, status, updated_on FROM permits "
            f"ORDER BY {order_by}, permit_id"
        ).fetchall()
        return [_to_permit(row) for row in rows]

    def waiting_longer_than(self, days: int, today: date) -> list[Permit]:
        """Submitted permits with no decision for more than ``days`` days."""
        return [
            permit
            for permit in self.listing("updated_on")
            if permit.status == "submitted" and (today - permit.updated_on).days > days
        ]
