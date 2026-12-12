"""Box office: the sales ledger, refunds and the end-of-night cash count."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta

from theater.models import Performance, Sale
from theater.seatmap import SeatMap

CHANGES_CLOSE = timedelta(hours=48)
SORTABLE_COLUMNS = ("sold_at", "seat", "price_cents", "method")


class Ledger:
    """Ticket sales kept in SQLite; ``path`` may be ``":memory:"``."""

    def __init__(self, path: str = ":memory:") -> None:
        self._db = sqlite3.connect(path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS sales (id INTEGER PRIMARY KEY, performance TEXT,"
            " seat TEXT, price_cents INTEGER, method TEXT, sold_at TEXT, refunded INTEGER)"
        )

    def record(self, sale: Sale) -> None:
        """Store one sale."""
        self._db.execute(
            "INSERT INTO sales (performance, seat, price_cents, method, sold_at, refunded)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (sale.performance, sale.seat, sale.price_cents, sale.method,
             sale.sold_at.isoformat(), int(sale.refunded)),
        )
        self._db.commit()

    def sales_for(self, performance: str, order_by: str = "sold_at") -> list[Sale]:
        """Every sale for ``performance``, sorted by one of SORTABLE_COLUMNS."""
        if order_by not in SORTABLE_COLUMNS:
            raise ValueError(f"cannot sort sales by {order_by!r}")
        rows = self._db.execute(
            "SELECT performance, seat, price_cents, method, sold_at, refunded FROM sales"
            f" WHERE performance = ? ORDER BY {order_by}, id",
            (performance,),
        ).fetchall()
        return [
            Sale(perf, seat, price, method, datetime.fromisoformat(sold_at), bool(refunded))
            for perf, seat, price, method, sold_at, refunded in rows
        ]

    def mark_refunded(self, performance: str, seat: str) -> Sale:
        """Flag the live sale of ``seat`` as refunded and return it; KeyError if there is none."""
        live = [sale for sale in self.sales_for(performance) if sale.seat == seat and not sale.refunded]
        if not live:
            raise KeyError(f"no live sale for {seat} at {performance}")
        self._db.execute(
            "UPDATE sales SET refunded = 1 WHERE performance = ? AND seat = ? AND refunded = 0",
            (performance, seat),
        )
        self._db.commit()
        live[0].refunded = True
        return live[0]


def can_refund(performance: Performance, now: datetime) -> bool:
    """Ticket changes close 48 hours before curtain; refunds are allowed until then."""
    return performance.curtain - now >= CHANGES_CLOSE


def refund(ledger: Ledger, seatmap: SeatMap, performance: Performance, seat: str, now: datetime) -> Sale:
    """Refund the ticket for ``seat`` and put the seat back on sale."""
    if not can_refund(performance, now):
        raise ValueError("refunds have closed for this performance")
    sale = ledger.mark_refunded(performance.code, seat)
    seatmap.release([seat])
    return sale


@dataclass(frozen=True)
class DrawerCount:
    """What the box office manager counted in the cash drawer at the end of the night."""

    opening_float_cents: int
    counted_cents: int


def reconcile(sales: list[Sale], refunds: list[Sale], drawer: DrawerCount) -> int:
    """Counted cash minus the cash that should be in the drawer, in cents.

    The drawer should hold the opening float plus tonight's cash sales, less the
    cash handed back for refunds. Card payments never pass through the drawer.
    A negative result means money is missing.
    """
    cash_in = sum(sale.price_cents for sale in sales if sale.method == "cash")
    cash_out = sum(sale.price_cents for sale in refunds if sale.method == "cash")
    expected = drawer.opening_float_cents + cash_in - cash_out
    return drawer.counted_cents - expected


def night_summary(sales: list[Sale]) -> dict[str, int]:
    """Tickets still sold and takings by payment method, ignoring refunded sales."""
    summary = {"tickets": 0, "cash": 0, "card": 0}
    for sale in sales:
        if sale.refunded:
            continue
        summary["tickets"] += 1
        summary[sale.method] += sale.price_cents
    return summary
