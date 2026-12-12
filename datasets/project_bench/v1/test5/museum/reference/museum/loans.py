"""Outgoing loans of objects to other museums."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

_NUMBER_PATTERN = re.compile(r"^(\d{4})\.(\d{1,4})(?:\.(\d{1,3}))?$")


def _canonical_number(text: str) -> str:
    """Write an accession number the way the register stores it."""
    match = _NUMBER_PATTERN.match(text.strip())
    if match is None:
        raise ValueError(f"not an accession number: {text!r}")
    year, lot, part = match.groups()
    base = f"{int(year)}.{int(lot)}"
    return base if part is None else f"{base}.{int(part)}"


@dataclass
class Loan:
    """A loan agreement. ``end`` is the last day of the loan period."""

    loan_id: str
    borrower: str
    accession_numbers: list[str]
    start: date
    end: date
    agreed_value: float
    returned: bool = False

    def duration_days(self) -> int:
        """Length of the loan period, counting both the first and the last day."""
        return (self.end - self.start).days + 1

    def is_active(self, on: date) -> bool:
        """True while the objects are with the borrower: start to end inclusive, unless returned."""
        return not self.returned and self.start <= on <= self.end

    def overlaps(self, start: date, end: date) -> bool:
        """True when this unreturned loan shares at least one day with ``start``..``end``."""
        return not self.returned and self.start <= end and start <= self.end


class LoanBook:
    """All outgoing loans of the collection."""

    def __init__(self) -> None:
        self.loans: list[Loan] = []

    def open_loan(
        self,
        loan_id: str,
        borrower: str,
        numbers: list[str],
        period: tuple[date, date],
        agreed_value: float,
    ) -> Loan:
        """Record a loan; an object cannot be on two loans over the same days."""
        start, end = period
        if end < start:
            raise ValueError("a loan cannot end before it starts")
        canonical = [_canonical_number(number) for number in numbers]
        for loan in self.loans:
            shared = set(canonical) & set(loan.accession_numbers)
            if shared and loan.overlaps(start, end):
                raise ValueError(f"{sorted(shared)} already lent under {loan.loan_id}")
        loan = Loan(loan_id, borrower, canonical, start, end, agreed_value)
        self.loans.append(loan)
        return loan

    def lent_on(self, number: str, on: date) -> Loan | None:
        """The loan an object is out on at a given date, if any."""
        key = _canonical_number(number)
        for loan in self.loans:
            if key in loan.accession_numbers and loan.is_active(on):
                return loan
        return None

    def mark_returned(self, loan_id: str) -> None:
        """Record that the borrower sent the objects back."""
        for loan in self.loans:
            if loan.loan_id == loan_id:
                loan.returned = True
                return
        raise KeyError(loan_id)

    def overdue(self, today: date) -> list[Loan]:
        """Unreturned loans whose last day has passed."""
        return [loan for loan in self.loans if not loan.returned and today > loan.end]

    def archive_returned(self) -> list[Loan]:
        """Take returned loans out of the book and hand them back for the archive."""
        archived = []
        for loan in list(self.loans):
            if loan.returned:
                self.loans.remove(loan)
                archived.append(loan)
        return archived
