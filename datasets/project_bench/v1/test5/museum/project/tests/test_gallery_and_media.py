from datetime import date

from museum.accessions import Register
from museum.condition import new_report
from museum.exhibition import Wall, light_limit, object_list, plan_walls, wall_fill_ratio
from museum.media import export_report, save_image


def objects():
    register = Register()
    register.accession("1999.1", "Etching", "paper", (40, 50), 3_000)
    register.accession("1999.2", "Portrait", "oil", (90, 120), 50_000)
    register.accession("1999.3", "Altarpiece", "wood", (150, 220), 400_000)
    return register


def test_light_limit_is_case_insensitive():
    assert light_limit(" Paper ") == 50
    assert light_limit("bronze") == 300


def test_plan_walls_respects_light_and_height():
    register = objects()
    walls = [Wall("north", 300, 250, 150), Wall("cabinet", 200, 150, 50)]
    unplaced = plan_walls(list(register.objects.values()), walls, 20)
    assert unplaced == []
    assert walls[0].hung == ["1999.2", "1999.3"]
    assert walls[1].hung == ["1999.1"]
    assert object_list(walls)[-1] == ("cabinet", "1999.1")
    assert wall_fill_ratio(walls[0], register.objects, 20) == round(260 / 300, 3)


def test_plan_walls_reports_what_does_not_fit():
    register = objects()
    walls = [Wall("corridor", 100, 130, 150)]
    assert plan_walls(list(register.objects.values()), walls, 20) == ["1999.1", "1999.3"]


def test_save_image_and_export_report(tmp_path):
    path = save_image(tmp_path, "1999.002", "front.jpg", b"jpegdata")
    assert path == tmp_path / "1999.2" / "front.jpg"
    report = new_report("1999.2", date(2024, 2, 1), "good", "K. Ito", ["varnish bloom"])
    written = export_report(tmp_path, report)
    assert written.name == "1999.2_2024-02-01.txt"
    assert "- varnish bloom" in written.read_text(encoding="utf-8")
