"""Paper stocks, finishing options and the job specification customers order."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

SHEET_AREA_M2 = {"A4": Decimal("0.06237"), "A3": Decimal("0.12474"), "SRA3": Decimal("0.14400")}


@dataclass(frozen=True)
class Paper:
    """A paper stock. Prices are per press sheet."""

    code: str
    name: str
    size: str
    gsm: int
    price_per_sheet: Decimal


@dataclass(frozen=True)
class Finishing:
    """A finishing option.

    ``setup_fee`` is charged once per job, ``per_sheet`` on every press sheet that
    goes through the finishing machine, and ``per_copy`` on every finished copy.
    """

    code: str
    name: str
    setup_fee: Decimal = Decimal("0.00")
    per_sheet: Decimal = Decimal("0.00")
    per_copy: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class JobSpec:
    """What the customer wants printed.

    ``pages`` is the number of printed pages in one copy; a duplex job prints two
    pages on each sheet. ``up`` is how many copies of a sheet fit on one press sheet.
    """

    paper_code: str
    copies: int
    pages: int = 1
    duplex: bool = False
    colour: bool = True
    up: int = 1
    finishing: tuple[str, ...] = ()

    @property
    def leaves(self) -> int:
        """Sheets of paper in one finished copy."""
        return (self.pages + 1) // 2 if self.duplex else self.pages


PAPERS = {
    "silk-130": Paper("silk-130", "Silk 130gsm", "SRA3", 130, Decimal("0.09")),
    "silk-300": Paper("silk-300", "Silk 300gsm", "SRA3", 300, Decimal("0.21")),
    "bond-90": Paper("bond-90", "Bond 90gsm", "A4", 90, Decimal("0.02")),
    "uncoated-120": Paper("uncoated-120", "Uncoated 120gsm", "A3", 120, Decimal("0.06")),
}

FINISHINGS = {
    "gloss-lam": Finishing("gloss-lam", "Gloss lamination", Decimal("12.00"), Decimal("0.18")),
    "crease": Finishing("crease", "Creasing", Decimal("8.00"), Decimal("0.04")),
    "staple": Finishing("staple", "Saddle stitch", Decimal("10.00"), per_copy=Decimal("0.06")),
    "trim": Finishing("trim", "Guillotine trim", Decimal("6.00")),
    "perfect": Finishing("perfect", "Perfect binding", Decimal("25.00"), per_copy=Decimal("1.40")),
}


def paper(code: str) -> Paper:
    """Look up a paper stock by code."""
    try:
        return PAPERS[code]
    except KeyError:
        raise ValueError(f"unknown paper {code!r}") from None


def finishing(code: str) -> Finishing:
    """Look up a finishing option by code."""
    try:
        return FINISHINGS[code]
    except KeyError:
        raise ValueError(f"unknown finishing {code!r}") from None


def validate_spec(spec: JobSpec) -> None:
    """Raise ValueError when the specification cannot be printed."""
    paper(spec.paper_code)
    for code in spec.finishing:
        finishing(code)
    if spec.copies < 1 or spec.pages < 1 or spec.up < 1:
        raise ValueError("copies, pages and up must all be at least 1")
