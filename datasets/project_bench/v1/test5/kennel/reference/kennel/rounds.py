"""Feeding and medication rounds for the dogs in residence."""

from __future__ import annotations

from dataclasses import dataclass

from kennel.models import Dog

MEAL_HOURS = {1: (8,), 2: (8, 17), 3: (7, 12, 17)}


@dataclass(frozen=True)
class RoundTask:
    """One thing a carer has to do for one dog during a round."""

    dog_id: str
    run_id: str
    kind: str
    detail: str


def meal_hours(dog: Dog) -> tuple[int, ...]:
    """Hours at which the dog is fed; unknown meal counts fall back to two meals."""
    return MEAL_HOURS.get(dog.meals_per_day, MEAL_HOURS[2])


def feeding_tasks(residents: dict[str, list[Dog]], hour: int) -> list[RoundTask]:
    """Meals due at ``hour``, ordered by run id and then dog id."""
    return [
        RoundTask(dog.dog_id, run_id, "meal", f"{dog.diet} meal")
        for run_id in sorted(residents)
        for dog in sorted(residents[run_id], key=lambda d: d.dog_id)
        if hour in meal_hours(dog)
    ]


def medication_tasks(residents: dict[str, list[Dog]], hour: int) -> list[RoundTask]:
    """Medicines due at ``hour``, ordered by run id and then dog id."""
    tasks = []
    for run_id in sorted(residents):
        for dog in sorted(residents[run_id], key=lambda d: d.dog_id):
            for medication in dog.medications:
                if hour in medication.hours:
                    if medication.with_food:
                        detail = f"{medication.name} {medication.dose} with food"
                    else:
                        detail = f"{medication.name} {medication.dose}"
                    tasks.append(RoundTask(dog.dog_id, run_id, "medication", detail))
    return tasks


def round_tasks(residents: dict[str, list[Dog]], hour: int) -> list[RoundTask]:
    """All tasks of the round at ``hour``: meals first, then medicines."""
    return feeding_tasks(residents, hour) + medication_tasks(residents, hour)


class RoundSheet:
    """The carers' checklist for the current round.

    ``start_round`` begins a new round: from then on only work done during the
    new round counts, so every task of the new round starts out outstanding.
    """

    def __init__(self) -> None:
        self.hour: int | None = None
        self.tasks: list[RoundTask] = []
        self.done: set[RoundTask] = set()

    def start_round(self, hour: int, tasks: list[RoundTask]) -> None:
        """Begin the round at ``hour`` with these tasks."""
        if not 0 <= hour <= 23:
            raise ValueError(f"hour out of range: {hour}")
        self.hour = hour
        self.tasks = list(tasks)
        self.done = set()

    def mark_done(self, task: RoundTask) -> None:
        """Tick off a task of the current round."""
        if task not in self.tasks:
            raise ValueError(f"not part of this round: {task}")
        self.done.add(task)

    def outstanding(self) -> list[RoundTask]:
        """Tasks of the current round that are not ticked off yet, in round order."""
        return [task for task in self.tasks if task not in self.done]

    def is_complete(self) -> bool:
        """True when every task of the current round is done."""
        return not self.outstanding()
