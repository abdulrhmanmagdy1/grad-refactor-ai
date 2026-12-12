"""Chain of custody: which carrier held a shipment at any moment."""

from __future__ import annotations

import bisect
import itertools
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Handover:
    """A shipment passed from one carrier to the next at ``at`` (UTC).

    ``probe_c`` is the product temperature measured at the dock, when one was taken.
    """

    shipment_id: str
    from_carrier: str
    to_carrier: str
    at: datetime
    signed_by: str
    probe_c: float | None = None


class CustodyChain:
    """The handovers of one shipment, kept in time order.

    A handover at time T gives custody to the receiving carrier from T itself, so a
    reading taken exactly at T is the receiving carrier's responsibility. Handovers
    may be recorded in any order.
    """

    def __init__(self, shipment_id: str) -> None:
        self.shipment_id = shipment_id
        self._times: list[datetime] = []
        self._handovers: list[Handover] = []

    @property
    def handovers(self) -> list[Handover]:
        """The handovers in time order."""
        return list(self._handovers)

    def record(self, handover: Handover) -> None:
        """Add a handover of this shipment."""
        if handover.shipment_id != self.shipment_id:
            raise ValueError(f"handover belongs to {handover.shipment_id}")
        index = bisect.bisect_right(self._times, handover.at)
        self._times.insert(index, handover.at)
        self._handovers.insert(index, handover)

    def custodian_at(self, moment: datetime) -> str | None:
        """The carrier holding the shipment at ``moment``; None before the first handover."""
        index = bisect.bisect_right(self._times, moment)
        if index == 0:
            return None
        return self._handovers[index - 1].to_carrier

    def gaps(self) -> list[tuple[Handover, Handover]]:
        """Consecutive handovers where the receiver of one is not the giver of the next."""
        pairs = itertools.pairwise(self._handovers)
        return [(first, second) for first, second in pairs
                if first.to_carrier != second.from_carrier]
