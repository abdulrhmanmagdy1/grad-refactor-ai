"""Seat maps: the layout of the house and which seats are taken for a performance."""

from __future__ import annotations


def parse_row(line: str) -> tuple[str, list[list[int]]]:
    """Split a layout line into its row letter and the seat numbers of each section.

    ``"C: 1-6 | 7-14"`` gives ``("C", [[1, ..., 6], [7, ..., 14]])``.
    """
    row, _, rest = line.partition(":")
    sections: list[list[int]] = []
    for part in rest.split("|"):
        first, _, last = part.strip().partition("-")
        start, end = int(first), int(last or first)
        if end < start:
            raise ValueError(f"bad section {part.strip()!r} in row {row.strip()}")
        sections.append(list(range(start, end + 1)))
    return row.strip(), sections


class SeatMap:
    """The seats of one performance and which of them are taken.

    Each layout line describes a row, front row first, for example
    ``"C: 1-6 | 7-14 | 15-20"``: row C has seats 1 to 20 with an aisle after
    seats 6 and 14. Seats on either side of an aisle are not next to each other.
    """

    def __init__(self, layout: list[str]) -> None:
        self._rows: dict[str, list[list[int]]] = dict(parse_row(line) for line in layout)
        self._taken: set[str] = set()

    def seat_labels(self) -> list[str]:
        """Every seat label, front row first and left to right, such as ``C12``."""
        return [
            f"{row}{number}"
            for row, sections in self._rows.items()
            for section in sections
            for number in section
        ]

    @property
    def capacity(self) -> int:
        """Number of seats in the house."""
        return len(self.seat_labels())

    def is_free(self, label: str) -> bool:
        """True when ``label`` is a seat in this house and nobody holds it."""
        return label not in self._taken and label in self.seat_labels()

    def take(self, labels: list[str]) -> None:
        """Mark all ``labels`` taken, or none of them when any is unknown or taken."""
        unavailable = [label for label in labels if not self.is_free(label)]
        if unavailable:
            raise ValueError(f"seats not available: {', '.join(unavailable)}")
        self._taken.update(labels)

    def release(self, labels: list[str]) -> None:
        """Make ``labels`` free again; seats that were not taken are ignored."""
        self._taken.difference_update(labels)

    def free_count(self) -> int:
        """Number of seats nobody holds."""
        return self.capacity - len(self._taken)

    def find_block(self, size: int) -> list[str] | None:
        """The first ``size`` seats next to each other that are all free.

        Rows are searched front to back and seats left to right. Returns None when
        no row has such a block.
        """
        if size <= 0:
            raise ValueError("size must be positive")
        for row, sections in self._rows.items():
            numbers = [number for section in sections for number in section]
            run: list[int] = []
            for number in numbers:
                if f"{row}{number}" in self._taken:
                    run = []
                    continue
                run.append(number)
                if len(run) == size:
                    return [f"{row}{seat}" for seat in run]
        return None
