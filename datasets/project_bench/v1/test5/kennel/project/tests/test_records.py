from helpers import PILL, make_dog

from kennel.records import changed_records, load_dog, save_dog


def test_round_trip(tmp_path):
    dog = make_dog("D1", medications=[PILL], diet="grain free")
    save_dog(tmp_path, dog)
    assert load_dog(tmp_path, "D1") == dog


def test_changed_records_spots_edits_and_missing_files(tmp_path):
    known = {
        "D1": save_dog(tmp_path, make_dog("D1")),
        "D2": save_dog(tmp_path, make_dog("D2")),
        "D3": save_dog(tmp_path, make_dog("D3")),
    }
    (tmp_path / "D2.json").write_text("{}", encoding="utf-8")
    (tmp_path / "D3.json").unlink()
    assert changed_records(tmp_path, known) == ["D2", "D3"]
