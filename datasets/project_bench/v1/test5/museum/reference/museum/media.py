"""Object photographs and condition report files kept on the collections file share."""

from __future__ import annotations

import hashlib
from pathlib import Path

from museum.accessions import parse_accession
from museum.condition import ConditionReport

IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".tif", ".tiff"})


def image_checksum(data: bytes) -> str:
    """Fingerprint of an image file, used to spot the same photograph uploaded twice."""
    return hashlib.md5(data, usedforsecurity=False).hexdigest()


def save_image(base_dir: Path, accession: str, filename: str, data: bytes) -> Path:
    """Store a photograph under ``base_dir/<accession>/`` using the photographer's file name."""
    if Path(filename).suffix.lower() not in IMAGE_SUFFIXES:
        raise ValueError(f"not an image file: {filename}")
    folder = base_dir / str(parse_accession(accession))
    target = folder / filename
    if target.resolve().parent != folder.resolve():
        raise ValueError(f"file name must stay inside the object folder: {filename}")
    folder.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return target


def duplicate_images(base_dir: Path) -> list[list[Path]]:
    """Groups of stored photographs with identical content, each group sorted."""
    by_checksum: dict[str, list[Path]] = {}
    for path in sorted(base_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
            by_checksum.setdefault(image_checksum(path.read_bytes()), []).append(path)
    return [paths for paths in by_checksum.values() if len(paths) > 1]


def report_text(report: ConditionReport) -> str:
    """Plain-text version of a condition report for the object file."""
    lines = [
        f"Object: {report.accession}",
        f"Examined: {report.examined_on.isoformat()} by {report.examiner}",
        f"Grade: {report.grade}",
    ]
    lines.extend(f"- {note}" for note in report.damages)
    return "\n".join(lines) + "\n"


def export_report(base_dir: Path, report: ConditionReport) -> Path:
    """Write a report as ``<accession>_<date>.txt`` in the object's folder."""
    folder = base_dir / report.accession
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{report.accession}_{report.examined_on.isoformat()}.txt"
    target.write_text(report_text(report), encoding="utf-8")
    return target
