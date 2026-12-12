"""Project review mode: nesting depth, magic numbers repeated across functions and modules
doing several unrelated jobs, each with the cases that must not be reported; and the
dropping of model findings that call a defined name undefined."""

from __future__ import annotations

import ast
import io
import textwrap
import zipfile

from refactor_ai.project import agents, static
from refactor_ai.project.index import build_index, nesting_chain
from refactor_ai.project.models import Category, Finding, Severity
from refactor_ai.project.review import ProjectReviewer
from refactor_ai.project.workspace import extract_project


def code(text: str) -> str:
    return textwrap.dedent(text).lstrip("\n")


def workspace_of(tmp_path, files: dict[str, str]):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, code(content))
    workspace = extract_project(buffer.getvalue(), tmp_path / "ws")
    return workspace, build_index(workspace)


def chain(source: str) -> tuple[tuple[str, int], ...]:
    [function] = ast.parse(code(source)).body
    assert isinstance(function, ast.FunctionDef)
    return nesting_chain(function)


# --- nesting depth ---------------------------------------------------------------------------


def test_nesting_counts_decisions_and_reports_the_chain():
    assert chain(
        """
        def f(rows):
            for row in rows:
                if row:
                    while row:
                        if row > 1:
                            row -= 1
                        else:
                            if row < 0:
                                break
        """
    ) == (("for", 2), ("if", 3), ("while", 4), ("else", 8), ("if", 8))


def test_elif_with_try_body_and_nested_functions_add_no_level():
    assert chain(
        """
        def f(x, path):
            if x == 1:
                pass
            elif x == 2:
                pass
            elif x == 3:
                if x:
                    pass
            with open(path) as handle:
                try:
                    for line in handle:
                        pass
                except ValueError:
                    if x:
                        pass

            def inner():
                for a in x:
                    for b in a:
                        for c in b:
                            pass
        """
    ) == (("if", 6), ("if", 7))
    deeper = chain(
        """
        def f(x):
            try:
                pass
            except ValueError:
                match x:
                    case 1:
                        if x:
                            pass
        """
    )
    assert deeper == (("except", 4), ("case", 6), ("if", 7))


def test_deep_nesting_finding_names_function_file_and_depth(tmp_path):
    workspace, index = workspace_of(
        tmp_path,
        {
            "shop/report.py": """
                def deep(orders):
                    for order in orders:
                        if order.open:
                            for line in order.lines:
                                if line.qty:
                                    print(line)


                def shallow(orders):
                    with open("x") as handle:
                        try:
                            for order in orders:
                                if order:
                                    handle.write(order)
                        except OSError:
                            pass
                """,
        },
    )
    found = [f for f in static.index_findings(index) if f.source == "static:index:deep-nesting"]
    [finding] = found
    assert finding.title == "`deep` in shop/report.py nests control flow 4 levels deep"
    assert "for (line 2) > if (line 3) > for (line 4) > if (line 5)" in finding.explanation
    assert "else" not in finding.explanation
    assert (finding.line_start, finding.line_end) == (1, 6)


# --- magic numbers repeated across functions -------------------------------------------------


def repeated(tmp_path, files: dict[str, str]) -> list[Finding]:
    workspace, index = workspace_of(tmp_path, files)
    return static.repeated_literal_findings(workspace, index)


def test_number_repeated_in_functions_of_several_modules(tmp_path):
    found = repeated(
        tmp_path,
        {
            "shop/__init__.py": "",
            "shop/shipping.py": """
                from decimal import Decimal


                def shipping_cost(subtotal: Decimal) -> Decimal:
                    if subtotal >= Decimal("75.00"):
                        return Decimal("0")
                    return Decimal("4.90")
                """,
            "shop/cart.py": """
                from decimal import Decimal


                class Cart:
                    def free_shipping_gap(self) -> Decimal:
                        return max(Decimal("0"), Decimal("75.00") - self.subtotal)
                """,
            "shop/weights.py": """
                def tare_kg(crates: int) -> float:
                    return round(crates * 1.8, 2)


                def net_kg(entry) -> float:
                    return round(entry.gross_kg - entry.crates * 1.8, 2)


                def report(entry) -> str:
                    return f"{entry.crates * 1.8:.1f} kg of crates"
                """,
            "tests/test_cart.py": """
                def test_gap():
                    assert 75.00 - 70 == 5.00
                """,
        },
    )
    by_file = {f.file: f for f in found}
    assert set(by_file) == {"shop/cart.py", "shop/weights.py"}
    money = by_file["shop/cart.py"]
    assert money.category is Category.QUALITY and money.severity is Severity.MEDIUM
    assert money.title == (
        "The number 75.00 is written out in 2 functions in 2 modules instead of one named "
        "constant: `cart.Cart.free_shipping_gap`, `shipping.shipping_cost`"
    )
    assert money.line_start == 6 and "shop/shipping.py:5 (`shipping_cost`)" in money.explanation
    crates = by_file["shop/weights.py"]
    assert crates.severity is Severity.LOW and "3 functions in shop/weights.py" in crates.title
    assert crates.source == "static:index:repeated-literal" and not crates.fixable


def test_values_with_one_meaning_on_the_same_lines_are_reported_together(tmp_path):
    [found] = repeated(
        tmp_path,
        {
            "cards.py": """
                def brand(number: str) -> str:
                    if 51 <= int(number[:2]) <= 55:
                        return "mastercard"
                    return "other"


                def is_mastercard(number: str) -> bool:
                    return 51 <= int(number[:2]) <= 55
                """,
        },
    )
    assert found.title.startswith("The numbers 51 and 55 are written out in 2 functions")


def test_ordinary_named_or_unrelated_numbers_are_not_reported(tmp_path):
    found = repeated(
        tmp_path,
        {
            "app.py": """
                import os

                RATE = 0.19
                FORCED = None


                class Color:
                    hue: float = 0.25


                def first(values, path, handle):
                    # Common numbers, a named value, a value in one function only.
                    total = sum(values) * 100 + 7 + 0.19
                    if total > 42 and total < 42 * 3:
                        total = 0
                    # Tables, indexes, widths, digits, modes, masks and coordinates.
                    sizes = {"small": 37, "large": 64}
                    row = values[37]
                    text = str(total).ljust(37)
                    os.open(path, os.O_WRONLY, 420)
                    draw(handle, 16, 26)
                    return round(total, 13), sizes, row, text, total & 4095, values[:29]


                def second(values, path, handle):
                    sizes = {"small": 37, "large": 64}
                    row = values[37]
                    text = str(row).ljust(37)
                    os.open(path, os.O_WRONLY, 420)
                    draw(handle, 16, 26)
                    FORCED = 31
                    return round(row, 13), sizes, text, row & 4095, values[:29], FORCED


                def third(response, width=52):
                    # An HTTP status in code about a response, and a value used two ways.
                    if response.status_code == 418:
                        return width * 3.25
                    return width


                def fourth(response, retries=8):
                    if response.status_code == 418:
                        return retries
                    return response.elapsed > 3.25


                def draw(handle, x, y):
                    return x, y
                """,
        },
    )
    assert found == []


def test_class_attribute_default_is_listed_with_the_functions(tmp_path):
    [found] = repeated(
        tmp_path,
        {
            "people.py": """
                from dataclasses import dataclass


                @dataclass
                class Translator:
                    words_per_day: int = 2500
                """,
            "plan.py": """
                import math


                def days(words: int) -> int:
                    return math.ceil(words / 2500)


                def rush(words: int, days_available: int) -> bool:
                    return days_available < math.ceil(words / 2500)
                """,
        },
    )
    assert found.file == "plan.py" and "2 functions" in found.title
    assert "`words_per_day: int = 2500`" in found.explanation


# --- modules doing several unrelated jobs ----------------------------------------------------

GRAB_BAG = {
    "shop/__init__.py": "",
    "shop/utils.py": '''
        """Helpers used across the shop."""

        import csv
        from decimal import ROUND_HALF_UP, Decimal

        CENT = Decimal("0.01")
        ZONES = {"DE": "domestic", "FR": "eu"}
        FIELDS = ["order_id", "total"]


        def money(amount: Decimal) -> Decimal:
            return amount.quantize(CENT, rounding=ROUND_HALF_UP)


        def normalize_code(code: str) -> str:
            return code.strip().upper().replace("-", "")


        def zone_for_country(country: str) -> str:
            return ZONES.get(country.strip().upper(), "world")


        def export_orders(rows, path) -> int:
            with path.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=FIELDS)
                writer.writerows(rows)
            return len(rows)


        def confirmation_email(name: str, total: Decimal) -> str:
            return f"Hello {name}, you paid {total}."
        ''',
    "shop/mail.py": """
        from shop.utils import confirmation_email


        def send(name, total):
            return confirmation_email(name, total)
        """,
    "shop/coupons.py": """
        from shop.utils import money, normalize_code


        def discount(code, amount):
            return money(amount) if normalize_code(code) else amount
        """,
    "shop/shipping.py": """
        from shop import utils


        def cost(country, amount):
            return utils.money(amount) if utils.zone_for_country(country) else amount
        """,
    "shop/store.py": """
        from .utils import export_orders


        def save(rows, path):
            return export_orders(rows, path)
        """,
}


def grab_bags(tmp_path, files: dict[str, str]) -> list[Finding]:
    workspace, index = workspace_of(tmp_path, files)
    return static.unrelated_jobs_findings(workspace, index)


def test_module_of_unrelated_jobs_imported_one_piece_at_a_time(tmp_path):
    [found] = grab_bags(tmp_path, GRAB_BAG)
    assert found.category is Category.ARCHITECTURE and found.file == "shop/utils.py"
    assert found.line_start is None and found.source == "static:index:unrelated-jobs"
    assert found.title == (
        "`shop.utils` is a grab bag of 5 unrelated jobs that different modules import "
        "separately: `money`, `normalize_code`, `zone_for_country`, `export_orders`, "
        "`confirmation_email`"
    )
    assert "`money` (with CENT)" in found.explanation
    assert "shop.shipping uses money, zone_for_country" in found.explanation
    assert "`zone_for_country` to shop.shipping" in found.recommendation
    assert "`money` to a module of its own" in found.recommendation


def test_cohesive_or_shared_modules_are_not_grab_bags(tmp_path):
    # One importer uses half of the jobs or more: the module serves it as a whole.
    wide = dict(GRAB_BAG)
    wide["shop/store.py"] = """
        from shop.utils import export_orders, normalize_code, confirmation_email


        def save(rows, path):
            return export_orders(rows, path), normalize_code("x"), confirmation_email("a", 1)
        """
    assert grab_bags(tmp_path / "wide", wide) == []
    # A class in the module makes it a model or service module.
    with_class = dict(GRAB_BAG)
    with_class["shop/utils.py"] = GRAB_BAG["shop/utils.py"] + "\n\nclass Order:\n    pass\n"
    assert grab_bags(tmp_path / "class", with_class) == []
    # Jobs that share a theme (a word of their names or the module's name) are one job.
    themed = dict(GRAB_BAG)
    themed["shop/utils.py"] = (
        code(GRAB_BAG["shop/utils.py"])
        .replace("def normalize_code", "def normalize_zone_code")
        .replace("export_orders", "export_zone_orders")
    )
    for name in ("shop/coupons.py", "shop/store.py"):
        themed[name] = (
            code(GRAB_BAG[name])
            .replace("normalize_code", "normalize_zone_code")
            .replace("export_orders", "export_zone_orders")
        )
    assert grab_bags(tmp_path / "themed", themed) == []


# --- model findings that call a defined name undefined ---------------------------------------


def test_undefined_name_claims_are_recognized():
    claim = agents.undefined_name_claim
    assert claim("The function `active_days` is not defined, which raises a NameError.") == (
        True,
        ["active_days"],
    )
    assert claim("The variable `zone(country)` is used but not defined.") == (True, ["zone"])
    assert claim("The helper is not shown and its behavior is not defined.") == (True, [])
    assert claim("total is undefined when the list is empty.") == (False, [])
    assert claim("Division by zero when values is empty.") == (False, [])


def test_claims_about_names_the_file_defines_are_dropped(tmp_path):
    workspace, _ = workspace_of(
        tmp_path,
        {
            "fees.py": """
                from decimal import Decimal as D

                CENT = D("0.01")


                def fee(amount):
                    return (amount * RATE).quantize(CENT)
                """,
        },
    )
    reviewer = ProjectReviewer(workspace, provider=None)

    def finding(text: str) -> Finding:
        return Finding(
            id="", category=Category.BUG, severity=Severity.HIGH, source="agent:bug_finder",
            file="fees.py", line_start=7, title=text, explanation=text,
        )  # fmt: skip

    assert reviewer._false_undefined_claim(finding("`CENT` and `D` are not defined."))
    assert reviewer._false_undefined_claim(finding("The code shown does not have it: not defined."))
    assert not reviewer._false_undefined_claim(finding("`RATE` is not defined: NameError."))
    assert not reviewer._false_undefined_claim(finding("The fee rounds half down."))


def test_prompts_ask_for_documented_behavior_and_named_jobs():
    bug = agents.bug_messages("f", "def f():\n    return 1\n", 1, [])[-1].content
    assert "what should happen and what this line does instead" in bug
    assert "not a line near it" in bug
    architecture = agents.architecture_messages("map", [])[-1].content
    assert "name the module and each job with its functions" in architecture
