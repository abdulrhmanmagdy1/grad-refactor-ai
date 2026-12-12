"""Short ticket holds that keep seats for a patron while they pay online."""

from __future__ import annotations

import random
import string
from dataclasses import dataclass
from datetime import datetime, timedelta

from theater.seatmap import SeatMap

HOLD_MINUTES = 15
TOKEN_ALPHABET = string.ascii_letters + string.digits


@dataclass
class Hold:
    """Seats kept for one checkout until ``expires_at``."""

    token: str
    performance: str
    seats: list[str]
    expires_at: datetime


def new_token(length: int = 20) -> str:
    """The token the patron's browser presents to complete the purchase of held seats."""
    return "".join(random.SystemRandom().choices(TOKEN_ALPHABET, k=length))


class HoldBook:
    """Open holds across performances, keyed by token."""

    def __init__(self, seatmaps: dict[str, SeatMap]) -> None:
        self._seatmaps = seatmaps
        self._holds: dict[str, Hold] = {}

    def place(self, performance: str, seats: list[str], now: datetime) -> Hold:
        """Hold ``seats`` for HOLD_MINUTES; ValueError when any of them is not free."""
        self._seatmaps[performance].take(seats)
        hold = Hold(new_token(), performance, list(seats), now + timedelta(minutes=HOLD_MINUTES))
        self._holds[hold.token] = hold
        return hold

    def get(self, token: str, now: datetime) -> Hold:
        """The live hold for ``token``; KeyError when it is unknown or has run out."""
        hold = self._holds.get(token)
        if hold is None or now >= hold.expires_at:
            raise KeyError("hold not found or expired")
        return hold

    def complete(self, token: str, now: datetime) -> Hold:
        """Close a hold after payment; its seats stay taken because they are now sold."""
        hold = self.get(token, now)
        del self._holds[token]
        return hold

    def cancel(self, token: str) -> None:
        """Drop a hold and free its seats."""
        hold = self._holds.pop(token)
        self._seatmaps[hold.performance].release(hold.seats)

    def expire(self, now: datetime) -> int:
        """Cancel every hold that has run out at ``now`` and return how many there were."""
        stale = [token for token, hold in self._holds.items() if now >= hold.expires_at]
        for token in stale:
            self.cancel(token)
        return len(stale)
