"""Accession numbers and the register of objects held by the museum."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from museum import condition

ACCESSION_PATTERN = re.compile(r"^(\d{4})\.(\d{1,4})(?:\.(\d{1,3}))?$")


@dataclass(frozen=True)
class AccessionNumber:
    """An accession number such as ``1987.42`` or, for one part of a set, ``1987.42.3``."""

    year: int
    lot: int
    part: int | None = None

    def __str__(self) -> str:
        base = f"{self.year}.{self.lot}"
        return base if self.part is None else f"{base}.{self.part}"


def parse_accession(text: str) -> AccessionNumber:
    """Parse ``YYYY.N`` or ``YYYY.N.P``; leading zeros and surrounding spaces are dropped."""
    match = ACCESSION_PATTERN.match(text.strip())
    if match is None:
        raise ValueError(f"not an accession number: {text!r}")
    year, lot, part = match.groups()
    return AccessionNumber(int(year), int(lot), int(part) if part else None)


@dataclass
class CollectionObject:
    """One registered object with its physical size and current insurance valuation."""

    accession: AccessionNumber
    title: str
    material: str
    width_cm: float
    height_cm: float
    value: float
    status: str = "in_collection"


@dataclass
class Register:
    """The accession register, keyed by the canonical accession number."""

    objects: dict[str, CollectionObject] = field(default_factory=dict)

    def accession(
        self,
        number: str,
        title: str,
        material: str,
        size_cm: tuple[float, float],
        value: float,
    ) -> CollectionObject:
        """Register a new object; a number can only be used once."""
        parsed = parse_accession(number)
        key = str(parsed)
        if key in self.objects:
            raise ValueError(f"{key} is already registered")
        width, height = size_cm
        obj = CollectionObject(parsed, title, material, width, height, value)
        self.objects[key] = obj
        return obj

    def get(self, number: str) -> CollectionObject:
        """Look an object up by any spelling of its accession number."""
        return self.objects[str(parse_accession(number))]

    def next_lot(self, year: int) -> int:
        """The next free lot number for an acquisition year (1 for a new year)."""
        lots = [obj.accession.lot for obj in self.objects.values() if obj.accession.year == year]
        return max(lots, default=0) + 1

    def deaccession(self, number: str, reports: list[condition.ConditionReport]) -> None:
        """Remove an object from the collection; a condition report must be on file."""
        obj = self.get(number)
        if condition.latest_report(reports, str(obj.accession)) is None:
            raise ValueError(f"{obj.accession} has no condition report on file")
        obj.status = "deaccessioned"

    def in_collection(self) -> list[CollectionObject]:
        """Objects still held, in accession order."""
        held = [obj for obj in self.objects.values() if obj.status == "in_collection"]
        return sorted(held, key=lambda obj: (obj.accession.year, obj.accession.lot))
