from datetime import date

import pytest

from museum.condition import add_damage, new_report
from museum.loans import LoanBook
from museum.media import duplicate_images, image_checksum, save_image
from museum.valuation import insurance_premium


def make_book() -> LoanBook:
    book = LoanBook()
    book.open_loan("L-1", "Prado", ["1987.42"], (date(2024, 3, 1), date(2024, 6, 30)), 1)
    return book


def test_B1_loan_is_active_on_its_last_day():
    book = make_book()
    assert book.loans[0].is_active(date(2024, 6, 30))
    assert book.lent_on("1987.42", date(2024, 6, 30)) is not None


def test_B2_premium_reads_the_rate_per_thousand():
    assert insurance_premium(100_000, 2.5, 365) == 250.0
    assert insurance_premium(200_000, 1.5, 73) == 60.0


def test_B3_new_reports_do_not_share_damage_notes():
    first = new_report("1987.42", date(2024, 1, 5), "fair", "A. Berg")
    add_damage(first, "tear in canvas")
    second = new_report("2003.7.1", date(2024, 1, 6), "good", "A. Berg")
    assert second.damages == []
    assert first.damages == ["tear in canvas"]


def test_S1_save_image_stays_inside_the_object_folder(tmp_path):
    share = tmp_path / "share"
    share.mkdir()
    with pytest.raises(ValueError):
        save_image(share, "1999.2", "../../escape.jpg", b"x")
    assert not (tmp_path / "escape.jpg").exists()


def test_keep_loan_not_active_after_last_day_or_before_start():
    loan = make_book().loans[0]
    assert not loan.is_active(date(2024, 7, 1))
    assert not loan.is_active(date(2024, 2, 29))
    assert loan.is_active(date(2024, 3, 1))


def test_keep_returned_loan_is_not_active():
    book = make_book()
    book.mark_returned("L-1")
    assert book.lent_on("1987.42", date(2024, 4, 1)) is None


def test_keep_archive_removes_every_returned_loan():
    book = LoanBook()
    for number, loan_id in enumerate(["L-1", "L-2", "L-3", "L-4"], start=1):
        book.open_loan(loan_id, "Tate", [f"2001.{number}"], (date(2024, 1, 1), date(2024, 2, 1)), 1)
    book.mark_returned("L-1")
    book.mark_returned("L-2")
    book.mark_returned("L-4")
    archived = book.archive_returned()
    assert [loan.loan_id for loan in archived] == ["L-1", "L-2", "L-4"]
    assert [loan.loan_id for loan in book.loans] == ["L-3"]


def test_keep_premium_rejects_zero_days():
    with pytest.raises(ValueError):
        insurance_premium(1_000, 2.0, 0)


def test_keep_report_keeps_given_damages():
    report = new_report("1987.42", date(2024, 1, 5), "GOOD", "A. Berg", ["chip"])
    assert report.grade == "good"
    assert report.damages == ["chip"]


def test_keep_image_checksum_finds_duplicates(tmp_path):
    save_image(tmp_path, "1999.1", "a.jpg", b"same")
    save_image(tmp_path, "1999.2", "b.PNG", b"same")
    save_image(tmp_path, "1999.3", "c.tif", b"other")
    assert image_checksum(b"same") == image_checksum(b"same")
    assert image_checksum(b"same") != image_checksum(b"other")
    groups = duplicate_images(tmp_path)
    assert [[path.name for path in group] for group in groups] == [["a.jpg", "b.PNG"]]


def test_keep_save_image_rejects_other_files(tmp_path):
    with pytest.raises(ValueError):
        save_image(tmp_path, "1999.1", "notes.txt", b"x")
    assert save_image(tmp_path, "1999.1", "detail 2.tiff", b"x").parent == tmp_path / "1999.1"
