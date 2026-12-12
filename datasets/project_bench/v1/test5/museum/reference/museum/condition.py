"""Condition reports written by conservators when an object is examined."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from museum import accessions

GRADES = ("excellent", "good", "fair", "poor", "unstable")
CONSERVATION_GRADES = frozenset({"poor", "unstable"})


@dataclass
class ConditionReport:
    """The state of one object on one examination date."""

    accession: str
    examined_on: date
    grade: str
    examiner: str
    damages: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.grade not in GRADES:
            raise ValueError(f"unknown grade {self.grade!r}")
        self.accession = str(accessions.parse_accession(self.accession))


def new_report(
    accession: str,
    examined_on: date,
    grade: str,
    examiner: str,
    damages: list[str] | None = None,
) -> ConditionReport:
    """Start a report; ``damages`` are notes carried over from an earlier examination."""
    notes = list(damages) if damages else []
    return ConditionReport(accession, examined_on, grade.lower(), examiner, notes)


def add_damage(report: ConditionReport, note: str) -> None:
    """Record one more damage note on a report."""
    note = note.strip()
    if not note:
        raise ValueError("a damage note cannot be empty")
    report.damages.append(note)


def latest_report(reports: list[ConditionReport], accession: str) -> ConditionReport | None:
    """The most recent report for one object, or None when it was never examined."""
    key = str(accessions.parse_accession(accession))
    matching = [report for report in reports if report.accession == key]
    if not matching:
        return None
    return max(matching, key=lambda report: report.examined_on)


def has_worsened(previous: ConditionReport, current: ConditionReport) -> bool:
    """True when the current grade is worse than the previous one."""
    return GRADES.index(current.grade) > GRADES.index(previous.grade)


def needs_conservation(report: ConditionReport) -> bool:
    """Objects graded poor or unstable go on the conservation list."""
    return report.grade in CONSERVATION_GRADES


def examinations_due(
    reports: list[ConditionReport],
    accession_numbers: list[str],
    today: date,
    interval_days: int = 730,
) -> list[str]:
    """Objects never examined or last examined ``interval_days`` or more days ago."""
    due = []
    for number in accession_numbers:
        latest = latest_report(reports, number)
        if latest is None or today - latest.examined_on >= timedelta(days=interval_days):
            due.append(str(accessions.parse_accession(number)))
    return due
