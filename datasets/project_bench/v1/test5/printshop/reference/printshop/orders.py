"""Customer orders, kept in a SQLite database."""

from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime

from printshop.catalog import JobSpec, validate_spec

log = logging.getLogger(__name__)

STATUSES = ("received", "proofing", "printing", "finishing", "ready", "delivered")
SORTABLE_COLUMNS = ("created", "customer", "status", "order_id")

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer TEXT NOT NULL,
    email TEXT NOT NULL,
    spec TEXT NOT NULL,
    status TEXT NOT NULL,
    created TEXT NOT NULL
)
"""
COLUMNS = "order_id, customer, email, spec, status, created"


@dataclass(frozen=True)
class Order:
    """A customer's order for one print job."""

    order_id: str
    customer: str
    email: str
    spec: JobSpec
    status: str
    created: datetime


def spec_to_json(spec: JobSpec) -> str:
    """Serialise a job specification for the database."""
    return json.dumps(asdict(spec), sort_keys=True)


def spec_from_json(text: str) -> JobSpec:
    """Read back a specification written by ``spec_to_json``."""
    data = json.loads(text)
    data["finishing"] = tuple(data.get("finishing", ()))
    return JobSpec(**data)


def _row_to_order(row: tuple[str, str, str, str, str, str]) -> Order:
    order_id, customer, email, spec, status, created = row
    return Order(order_id, customer, email, spec_from_json(spec), status,
                 datetime.fromisoformat(created))


class OrderBook:
    """Read and write orders in an open SQLite connection."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.conn.execute(SCHEMA)

    def add(self, order: Order) -> None:
        """Store a new order; its specification must be printable."""
        validate_spec(order.spec)
        with self.conn:
            self.conn.execute(
                "INSERT INTO orders (order_id, customer, email, spec, status, created)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (order.order_id, order.customer, order.email, spec_to_json(order.spec),
                 order.status, order.created.isoformat()),
            )

    def get(self, order_id: str) -> Order:
        """Fetch one order; KeyError when there is none."""
        row = self.conn.execute(
            "SELECT order_id, customer, email, spec, status, created"
            " FROM orders WHERE order_id = ?",
            (order_id,),
        ).fetchone()
        if row is None:
            raise KeyError(order_id)
        return _row_to_order(row)

    def for_customer(self, customer: str) -> list[Order]:
        """All orders placed under the customer's name, oldest first."""
        rows = self.conn.execute(
            f"SELECT {COLUMNS} FROM orders WHERE customer = ? ORDER BY created", (customer,)
        ).fetchall()
        return [_row_to_order(row) for row in rows]

    def listing(self, sort_by: str = "created", descending: bool = False) -> list[Order]:
        """Every order, sorted by one of ``SORTABLE_COLUMNS``."""
        if sort_by not in SORTABLE_COLUMNS:
            raise ValueError(f"cannot sort by {sort_by!r}")
        direction = "DESC" if descending else "ASC"
        query = f"SELECT {COLUMNS} FROM orders ORDER BY {sort_by} {direction}, order_id"
        return [_row_to_order(row) for row in self.conn.execute(query).fetchall()]

    def advance(self, order_id: str) -> str:
        """Move the order to its next status and return the new status."""
        try:
            with self.conn:
                current = self.get(order_id).status
                position = STATUSES.index(current)
                if position == len(STATUSES) - 1:
                    raise ValueError(f"order {order_id} is already delivered")
                new_status = STATUSES[position + 1]
                self.conn.execute(
                    "UPDATE orders SET status = ? WHERE order_id = ?", (new_status, order_id)
                )
        except Exception:
            log.exception("could not advance order %s", order_id)
            raise
        return new_status
