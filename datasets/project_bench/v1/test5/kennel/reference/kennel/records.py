"""Dog record files: one JSON file per dog, kept in the records folder."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

from kennel.models import Dog, Medication, VaccineRecord


def record_path(base_dir: Path, dog_id: str) -> Path:
    """Return the file that holds the record of ``dog_id`` in ``base_dir``.

    Dog ids are typed in by owners on the online booking form.
    """
    if not dog_id or dog_id in {".", ".."} or Path(dog_id).name != dog_id:
        raise ValueError(f"invalid dog id: {dog_id!r}")
    return Path(base_dir) / f"{dog_id}.json"


def dog_to_dict(dog: Dog) -> dict[str, Any]:
    """Turn a dog into JSON-ready data."""
    return {
        "dog_id": dog.dog_id,
        "name": dog.name,
        "owner_id": dog.owner_id,
        "weight_kg": dog.weight_kg,
        "diet": dog.diet,
        "meals_per_day": dog.meals_per_day,
        "vaccines": [
            {
                "vaccine": v.vaccine,
                "given_on": v.given_on.isoformat(),
                "expires_on": v.expires_on.isoformat(),
            }
            for v in dog.vaccines
        ],
        "medications": [
            {"name": m.name, "dose": m.dose, "hours": list(m.hours), "with_food": m.with_food}
            for m in dog.medications
        ],
    }


def dog_from_dict(data: dict[str, Any]) -> Dog:
    """Build a dog from data written by ``dog_to_dict``."""
    vaccines = [
        VaccineRecord(
            v["vaccine"], date.fromisoformat(v["given_on"]), date.fromisoformat(v["expires_on"])
        )
        for v in data.get("vaccines", [])
    ]
    medications = [
        Medication(m["name"], m["dose"], tuple(m["hours"]), bool(m.get("with_food", False)))
        for m in data.get("medications", [])
    ]
    return Dog(
        dog_id=data["dog_id"],
        name=data["name"],
        owner_id=data["owner_id"],
        weight_kg=float(data["weight_kg"]),
        diet=data.get("diet", "standard"),
        meals_per_day=int(data.get("meals_per_day", 2)),
        vaccines=vaccines,
        medications=medications,
    )


def file_checksum(path: Path) -> str:
    """Checksum of a record file, used to notice files edited outside the system."""
    return hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()


def save_dog(base_dir: Path, dog: Dog) -> str:
    """Write the dog's record and return the checksum of the written file."""
    path = record_path(base_dir, dog.dog_id)
    path.write_text(json.dumps(dog_to_dict(dog), indent=2, sort_keys=True), encoding="utf-8")
    return file_checksum(path)


def load_dog(base_dir: Path, dog_id: str) -> Dog:
    """Read the record of ``dog_id``."""
    path = record_path(base_dir, dog_id)
    return dog_from_dict(json.loads(path.read_text(encoding="utf-8")))


def changed_records(base_dir: Path, known: dict[str, str]) -> list[str]:
    """Dog ids whose record file no longer matches the checksum in ``known``.

    A record whose file has gone missing counts as changed.
    """
    changed = []
    for dog_id, checksum in sorted(known.items()):
        path = record_path(base_dir, dog_id)
        if not path.exists() or file_checksum(path) != checksum:
            changed.append(dog_id)
    return changed
