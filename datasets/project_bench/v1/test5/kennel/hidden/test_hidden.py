import json
from datetime import date
from decimal import Decimal

import pytest

from kennel.billing import InvoiceLine, new_invoice, stay_lines
from kennel.bookings import BookingError, KennelBook
from kennel.models import Dog, Medication, Owner, Run, VaccineRecord
from kennel.records import changed_records, file_checksum, load_dog, record_path, save_dog
from kennel.rounds import RoundSheet, round_tasks
from kennel.vaccines import missing_vaccines

NAMES = ("rabies", "distemper", "parvovirus", "kennel cough")


def vaccinated(dog_id="H1", owner_id="O1", weight=6.0, expiries=None, **extra):
    expiries = expiries or {}
    records = [
        VaccineRecord(name, date(2025, 3, 1), expiries.get(name, date(2027, 3, 1)))
        for name in NAMES
    ]
    return Dog(dog_id, f"Dog {dog_id}", owner_id, weight, vaccines=records, **extra)


def book_with_runs():
    book = KennelBook()
    book.add_owner(Owner("O1", "Ana", "1"))
    book.add_owner(Owner("O2", "Ben", "2"))
    book.add_run(Run("R1", "small", max_dogs=4))
    book.add_run(Run("R2", "large", max_dogs=4))
    return book


# B1 -----------------------------------------------------------------------


def test_B1_vaccine_expiring_during_the_stay_is_missing():
    dog = vaccinated(expiries={"rabies": date(2026, 7, 2)})
    assert missing_vaccines(dog, date(2026, 7, 1), date(2026, 7, 5)) == ["rabies"]


def test_B1_booking_refused_when_vaccine_lapses_mid_stay():
    book = book_with_runs()
    book.add_dog(vaccinated(expiries={"kennel cough": date(2026, 7, 3)}))
    with pytest.raises(BookingError):
        book.book("H1", date(2026, 7, 1), date(2026, 7, 6))
    assert book.stays == []


def test_keep_vaccine_valid_on_the_check_out_day_covers_the_stay():
    dog = vaccinated(expiries={"rabies": date(2026, 7, 5)})
    assert missing_vaccines(dog, date(2026, 7, 1), date(2026, 7, 5)) == []


def test_keep_vaccine_expired_before_check_in_is_missing():
    dog = vaccinated(expiries={"distemper": date(2026, 6, 30)})
    assert missing_vaccines(dog, date(2026, 7, 1), date(2026, 7, 2)) == ["distemper"]


def test_keep_vaccine_given_on_the_check_in_day_does_not_count():
    dog = vaccinated()
    dog.vaccines.append(VaccineRecord("Parvovirus", date(2026, 7, 1), date(2028, 7, 1)))
    assert missing_vaccines(dog, date(2026, 7, 1), date(2026, 7, 3)) == ["parvovirus"]


# B2 -----------------------------------------------------------------------


def test_B2_invoices_started_empty_do_not_share_lines():
    first = new_invoice("INV-100", "O1")
    first.add_line(InvoiceLine("Bath", 1, Decimal("15.00")))
    second = new_invoice("INV-101", "O2")
    assert second.lines == []
    assert second.total == Decimal("0.00")


def test_keep_invoice_started_with_lines_keeps_them():
    line = InvoiceLine("Boarding", 2, Decimal("32.00"))
    invoice = new_invoice("INV-200", "O1", [line])
    assert invoice.lines == [line]
    assert invoice.total == Decimal("76.80")


def test_keep_stay_lines_price_by_run_size():
    book = book_with_runs()
    pill = Medication("Apoquel", "16 mg", (9,))
    book.add_dog(vaccinated("H2", weight=40.0, medications=[pill]))
    stay = book.book("H2", date(2026, 8, 1), date(2026, 8, 3))
    lines = stay_lines(stay, book.runs[stay.run_id], book.dogs["H2"])
    assert [line.amount for line in lines] == [Decimal("90.00"), Decimal("9.00")]


# B3 -----------------------------------------------------------------------


def residents_for_rounds():
    book = book_with_runs()
    book.add_dog(vaccinated("H1"))
    book.add_dog(vaccinated("H2", weight=40.0))
    book.book("H1", date(2026, 7, 1), date(2026, 7, 4))
    book.book("H2", date(2026, 7, 1), date(2026, 7, 4))
    return book.residents(date(2026, 7, 2))


def test_B3_new_round_starts_with_every_task_outstanding():
    residents = residents_for_rounds()
    sheet = RoundSheet()
    morning = round_tasks(residents, 8)
    sheet.start_round(8, morning)
    for task in morning:
        sheet.mark_done(task)
    assert sheet.is_complete()
    evening = round_tasks(residents, 17)
    sheet.start_round(17, evening)
    assert sheet.outstanding() == evening
    assert not sheet.is_complete()


def test_keep_round_sheet_ticks_within_one_round():
    residents = residents_for_rounds()
    sheet = RoundSheet()
    tasks = round_tasks(residents, 8)
    sheet.start_round(8, tasks)
    sheet.mark_done(tasks[1])
    assert sheet.outstanding() == [tasks[0]]


# S1 -----------------------------------------------------------------------


def test_S1_dog_id_cannot_read_outside_the_records_folder(tmp_path):
    base = tmp_path / "records"
    base.mkdir()
    outside = tmp_path / "secret.json"
    save_dog(tmp_path, vaccinated("secret"))
    assert outside.exists()
    with pytest.raises(Exception):
        load_dog(base, "../secret")


def test_S1_dog_id_cannot_write_outside_the_records_folder(tmp_path):
    base = tmp_path / "records"
    base.mkdir()
    try:
        save_dog(base, vaccinated("../evil"))
    except Exception:
        pass
    assert not (tmp_path / "evil.json").exists()


def test_keep_ordinary_dog_ids_stay_in_the_folder(tmp_path):
    assert record_path(tmp_path, "D-104_b") == tmp_path / "D-104_b.json"
    dog = vaccinated("D-104_b")
    save_dog(tmp_path, dog)
    assert load_dog(tmp_path, "D-104_b") == dog


# Decoys -------------------------------------------------------------------


def test_keep_cancel_removes_every_future_stay_of_the_owner():
    book = book_with_runs()
    book.add_dog(vaccinated("H1", owner_id="O1"))
    book.add_dog(vaccinated("H2", owner_id="O1"))
    book.add_dog(vaccinated("H3", owner_id="O2"))
    book.book("H1", date(2026, 7, 1), date(2026, 7, 9))
    book.book("H1", date(2026, 8, 1), date(2026, 8, 3))
    book.book("H2", date(2026, 8, 1), date(2026, 8, 3))
    book.book("H2", date(2026, 9, 1), date(2026, 9, 3))
    book.book("H3", date(2026, 8, 1), date(2026, 8, 3))
    removed = book.cancel_owner_stays("O1", date(2026, 7, 5))
    assert len(removed) == 3
    assert sorted((s.dog_id, s.check_in) for s in book.stays) == [
        ("H1", date(2026, 7, 1)),
        ("H3", date(2026, 8, 1)),
    ]


def test_keep_checksum_is_stable_and_notices_edits(tmp_path):
    dog = vaccinated("C1")
    first = save_dog(tmp_path, dog)
    assert first == file_checksum(tmp_path / "C1.json")
    assert save_dog(tmp_path, dog) == first
    assert changed_records(tmp_path, {"C1": first}) == []
    data = json.loads((tmp_path / "C1.json").read_text(encoding="utf-8"))
    data["weight_kg"] = 7.5
    (tmp_path / "C1.json").write_text(json.dumps(data), encoding="utf-8")
    assert changed_records(tmp_path, {"C1": first}) == ["C1"]
