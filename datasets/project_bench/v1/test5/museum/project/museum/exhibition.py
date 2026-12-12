"""Exhibition layouts: which object hangs on which gallery wall, and light levels."""

from __future__ import annotations

from dataclasses import dataclass, field

from museum.accessions import CollectionObject

LIGHT_LIMITS_LUX = {
    "paper": 50,
    "textile": 50,
    "photograph": 50,
    "wood": 150,
    "oil": 200,
}
DEFAULT_LIGHT_LIMIT_LUX = 300


@dataclass
class Wall:
    """A hanging wall in a gallery."""

    name: str
    width_cm: float
    height_cm: float
    lux: int
    hung: list[str] = field(default_factory=list)


def light_limit(material: str) -> int:
    """Highest illuminance a material may be shown under; stone and metal are not limited."""
    return LIGHT_LIMITS_LUX.get(material.strip().lower(), DEFAULT_LIGHT_LIMIT_LUX)


def plan_walls(
    objects: list[CollectionObject], walls: list[Wall], spacing_cm: float
) -> list[str]:
    """Hang objects in the order given on the first wall that can take them.

    An object fits a wall when it is not taller than the wall, the wall is lit no brighter
    than the object's material allows, and the remaining width can take the object plus
    ``spacing_cm`` between neighbours. Returns the accession numbers left unplaced.
    """
    used = {wall.name: 0.0 for wall in walls}
    unplaced = []
    for obj in objects:
        placed = False
        for wall in walls:
            if obj.height_cm <= wall.height_cm:
                if wall.lux <= light_limit(obj.material):
                    gap = spacing_cm if wall.hung else 0.0
                    if used[wall.name] + gap + obj.width_cm <= wall.width_cm:
                        if not placed:
                            used[wall.name] += gap + obj.width_cm
                            wall.hung.append(str(obj.accession))
                            placed = True
        if not placed:
            unplaced.append(str(obj.accession))
    return unplaced


def wall_fill_ratio(wall: Wall, objects: dict[str, CollectionObject], spacing_cm: float) -> float:
    """Share of a wall's width taken by its hung objects and the gaps between them."""
    if not wall.hung:
        return 0.0
    widths = sum(objects[number].width_cm for number in wall.hung)
    gaps = spacing_cm * (len(wall.hung) - 1)
    return round((widths + gaps) / wall.width_cm, 3)


def object_list(walls: list[Wall]) -> list[tuple[str, str]]:
    """(wall, accession number) pairs in hanging order, for the exhibition checklist."""
    return [(wall.name, number) for wall in walls for number in wall.hung]
