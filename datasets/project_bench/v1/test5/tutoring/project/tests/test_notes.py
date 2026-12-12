import sqlite3
from datetime import date

import pytest

from tutoring.notes import Note, NoteStore


def filled_store():
    store = NoteStore(sqlite3.connect(":memory:"))
    store.add(Note("ST1", "T1", "MATH-GCSE", date(2026, 3, 2), "Fractions are solid.", 7))
    store.add(Note("ST1", "T1", "MATH-GCSE", date(2026, 3, 9), "Started algebra.", 8))
    store.add(Note("ST1", "T1", "PHYS-GCSE", date(2026, 3, 9), "Needs work on units."))
    return store


def test_notes_come_back_newest_first():
    notes = filled_store().for_student("ST1")
    assert [note.written_on for note in notes] == [date(2026, 3, 9), date(2026, 3, 9),
                                                    date(2026, 3, 2)]
    assert notes[0].body == "Needs work on units."


def test_score_outside_range_is_rejected():
    with pytest.raises(ValueError):
        store = NoteStore(sqlite3.connect(":memory:"))
        store.add(Note("ST1", "T1", "MATH-GCSE", date(2026, 3, 2), "x", 11))


def test_share_link_reads_the_notes_until_it_expires():
    store = filled_store()
    token = store.create_share_link("ST1", date(2026, 4, 1))
    assert len(store.notes_for_token(token, date(2026, 4, 1))) == 3
    with pytest.raises(LookupError):
        store.notes_for_token(token, date(2026, 4, 2))
