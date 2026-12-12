"""Parsing temperature logger uploads into readings."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


class ReadingError(ValueError):
    """Raised for a logger line that cannot be parsed."""


@dataclass(frozen=True)
class Reading:
    """One temperature sample of a trailer sensor, time in UTC, value in °C."""

    sensor_id: str
    taken_at: datetime
    celsius: float


def fahrenheit_to_celsius(fahrenheit: float) -> float:
    """Convert °F to °C, rounded to two decimals."""
    return round((fahrenheit - 32) * 5 / 9, 2)


def parse_line(line: str) -> Reading:
    """Parse one ``sensor_id,timestamp,value,unit`` line.

    The timestamp is ISO 8601 with a UTC offset and is converted to UTC; the unit is
    ``C`` or ``F`` and Fahrenheit values are converted to Celsius.
    """
    parts = [part.strip() for part in line.split(",")]
    if len(parts) != 4:
        raise ReadingError(f"expected 4 fields, got {len(parts)}: {line!r}")
    sensor_id, stamp, value, unit = parts
    try:
        taken_at = datetime.fromisoformat(stamp)
        number = float(value)
    except ValueError as exc:
        raise ReadingError(f"bad timestamp or value in {line!r}") from exc
    if taken_at.tzinfo is None:
        raise ReadingError(f"timestamp without offset in {line!r}")
    if unit.upper() == "F":
        number = fahrenheit_to_celsius(number)
    elif unit.upper() != "C":
        raise ReadingError(f"unknown unit {unit!r}")
    return Reading(sensor_id, taken_at.astimezone(UTC), number)


def ingest(lines: Iterable[str],
           seen: set[tuple[str, datetime]] | None = None) -> list[Reading]:
    """Parse a logger upload into readings sorted by time.

    Blank lines and ``#`` comments are skipped. Loggers resend their last block after
    a reconnect, so a reading whose sensor and time were already seen in the upload is
    dropped. Callers that want to drop readings repeated across several uploads pass
    the same ``seen`` set to each call.
    """
    if seen is None:
        seen = set()
    readings = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        reading = parse_line(line)
        key = (reading.sensor_id, reading.taken_at)
        if key in seen:
            continue
        seen.add(key)
        readings.append(reading)
    return sorted(readings, key=lambda reading: (reading.taken_at, reading.sensor_id))


def file_checksum(path: Path) -> str:
    """Fingerprint of an uploaded log file, used to notice the same file sent twice."""
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ingest_file(path: Path, seen: set[tuple[str, datetime]] | None = None) -> list[Reading]:
    """Read and parse a logger upload saved on disk."""
    with path.open(encoding="utf-8") as handle:
        return ingest(handle, set() if seen is None else seen)
