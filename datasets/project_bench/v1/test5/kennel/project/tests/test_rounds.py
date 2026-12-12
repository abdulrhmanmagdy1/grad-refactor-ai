from datetime import date

import pytest

from helpers import PILL, make_book, make_dog

from kennel.rounds import RoundSheet, RoundTask, feeding_tasks, medication_tasks, round_tasks


def residents():
    book = make_book()
    book.add_dog(make_dog("D2", weight=30.0, medications=[PILL]))
    book.add_dog(make_dog("D1", meals_per_day=3, diet="puppy"))
    book.book("D2", date(2026, 7, 1), date(2026, 7, 4))
    book.book("D1", date(2026, 7, 1), date(2026, 7, 4))
    return book.residents(date(2026, 7, 2))


def test_breakfast_feeds_everyone_with_their_diet():
    tasks = feeding_tasks(residents(), 7)
    assert [(t.dog_id, t.detail) for t in tasks] == [("D1", "puppy meal")]
    tasks = feeding_tasks(residents(), 8)
    assert [(t.dog_id, t.run_id) for t in tasks] == [("D2", "R3")]


def test_medication_with_food_is_noted():
    tasks = medication_tasks(residents(), 20)
    assert tasks == [RoundTask("D2", "R3", "medication", "Carprofen 25 mg with food")]


def test_round_lists_meals_before_medicines():
    tasks = round_tasks(residents(), 8)
    assert [t.kind for t in tasks] == ["meal", "medication"]


def test_round_sheet_tracks_outstanding_work():
    tasks = round_tasks(residents(), 8)
    sheet = RoundSheet()
    sheet.start_round(8, tasks)
    sheet.mark_done(tasks[0])
    assert sheet.outstanding() == tasks[1:]
    sheet.mark_done(tasks[1])
    assert sheet.is_complete()


def test_cannot_tick_a_task_from_elsewhere():
    sheet = RoundSheet()
    sheet.start_round(12, [])
    with pytest.raises(ValueError):
        sheet.mark_done(RoundTask("D9", "R1", "meal", "standard meal"))
