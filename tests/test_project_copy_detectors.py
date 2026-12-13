"""Project review mode: arguments passed in the wrong order to a project callable and lookup
tables copied from another module, each with the cases that must not be reported."""

from __future__ import annotations

import ast
import io
import textwrap
import zipfile

from refactor_ai.project import rules, static
from refactor_ai.project.index import build_index
from refactor_ai.project.models import Category, Finding, Severity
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


# --- arguments out of order ------------------------------------------------------------------


def misplaced(tmp_path, files: dict[str, str]) -> list[Finding]:
    workspace, index = workspace_of(tmp_path, files)
    return [
        f
        for f in static.rule_findings(workspace, index)
        if f.source == "static:rule:arguments-out-of-order"
    ]


RENTAL = {
    "rental/__init__.py": "",
    "rental/contracts.py": """
        from dataclasses import dataclass, field
        from datetime import datetime


        def late_days(due_at: datetime, returned_at: datetime) -> int:
            return max((returned_at - due_at).days, 0)


        def scaled(amount, servings, wanted):
            return amount * wanted / servings


        @dataclass
        class StageChange:
            deal_id: str
            from_stage: str
            to_stage: str
            note: str = field(default="", init=False)


        class Desk:
            def __init__(self, owner, branch):
                self.owner = owner
                self.branch = branch

            def book(self, room_id, organizer, title, interval):
                return (room_id, organizer, title, interval)

            def book_series(self, room_id, organizer, title, slots):
                checked = [slot for slot in slots if slot]
                return [self.book(room_id, title, organizer, slot) for slot in checked]

            @staticmethod
            def fee(base_rate, late_rate):
                return base_rate + late_rate
        """,
    "rental/invoice.py": """
        from rental import contracts
        from rental.contracts import Desk, StageChange, scaled
        from .contracts import late_days as days_between


        def charge(contract, returned_at):
            return contracts.late_days(returned_at, contract.due_at)


        def portions(item, recipe, wanted):
            return scaled(item.amount, wanted, recipe.servings)


        def move(deal, stage):
            previous = deal.stage
            return StageChange(deal.deal_id, stage, previous)


        def open_desk(branch, owner, desk: Desk, late_rate, base_rate):
            desk.book("r1", desk.title, desk.organizer_name, None)
            Desk.fee(late_rate, base_rate)
            return Desk(branch, owner), days_between(returned_at=1, due_at=2)
        """,
}


def test_swapped_arguments_are_found_across_modules(tmp_path):
    found = sorted(misplaced(tmp_path, RENTAL), key=lambda f: (f.file, f.line_start))
    assert [(f.file, f.line_start, f.title) for f in found] == [
        (
            "rental/contracts.py",
            31,
            "`Desk.book` is called with `title` and `organizer` in the wrong order (its "
            "parameters are `room_id, organizer, title, interval`)",
        ),
        (
            "rental/invoice.py",
            7,
            "`late_days` is called with `returned_at` and `due_at` in the wrong order (its "
            "parameters are `due_at, returned_at`)",
        ),
        (
            "rental/invoice.py",
            11,
            "`scaled` is called with `wanted` and `servings` in the wrong order (its "
            "parameters are `amount, servings, wanted`)",
        ),
        (
            "rental/invoice.py",
            16,
            "`StageChange` is called with `stage` and `previous` in the wrong order (its "
            "parameters are `deal_id, from_stage, to_stage`)",
        ),
        (
            "rental/invoice.py",
            20,
            "`Desk.book` is called with `title` and `organizer_name` in the wrong order (its "
            "parameters are `room_id, organizer, title, interval`)",
        ),
        (
            "rental/invoice.py",
            21,
            "`Desk.fee` is called with `late_rate` and `base_rate` in the wrong order (its "
            "parameters are `base_rate, late_rate`)",
        ),
        (
            "rental/invoice.py",
            22,
            "`Desk` is called with `branch` and `owner` in the wrong order (its parameters "
            "are `owner, branch`)",
        ),
    ]
    first = found[1]
    assert first.category is Category.BUG and first.severity is Severity.HIGH
    assert first.fixable and first.symbol == "charge"
    assert "`returned_at` fills `due_at`" in first.explanation
    assert "differ only by their direction" in found[3].explanation


def test_calls_in_the_right_order_or_unclear_are_not_reported(tmp_path):
    files = {
        "shop/__init__.py": "",
        "shop/core.py": """
            from dataclasses import dataclass


            def late_days(due_at, returned_at):
                return returned_at - due_at


            def spread(*values):
                return values


            def combine(base, extra, **options):
                return base + extra


            def logged(function):
                return function


            @logged
            def wrapped(start_day, end_day):
                return end_day - start_day


            def point(x, y):
                return (x, y)


            def replace_state(new, old):
                return new, old


            def twice(total, rate):
                return total * rate


            def twice(rate, total):
                return total * rate


            @dataclass
            class Base:
                first_name: str


            @dataclass
            class Person(Base):
                last_name: str
                first_name: str


            def compare(older, newer):
                if older is None:
                    return 0
                return -compare(newer, older)


            def is_after(due_at, returned_at):
                return late_days(returned_at, due_at) < 0
            """,
        "shop/use.py": """
            from shop.core import (
                Person, combine, late_days, point, replace_state, spread, twice, wrapped,
            )


            def run(due_at, returned_at, returned, due, extra, base, item, end_day, start_day):
                late_days(due_at, returned_at)
                late_days(returned, due)
                late_days(due_at=returned_at, returned_at=due_at)
                spread(returned_at, due_at)
                combine(extra, base)
                wrapped(end_day, start_day)
                item.late_days(returned_at, due_at)
                x, y = 1, 2
                point(y, x)
                twice(1, 2)
                result = item.copy()
                new = item.fresh()
                replace_state(result, new)
                return Person("Lovelace", "Ada")


            def late_days_local(due_at, returned_at):
                def late_days(a, b):
                    return a - b

                return late_days(returned_at, due_at)
            """,
        "tests/test_use.py": """
            from shop.core import late_days


            def test_swap(due_at, returned_at):
                assert late_days(returned_at, due_at) == 0
            """,
    }
    assert misplaced(tmp_path, files) == []


def test_the_rule_rechecks_one_module_with_the_project_facts(tmp_path):
    workspace, index = workspace_of(tmp_path, RENTAL)
    facts = static.project_facts(workspace, index)
    source = workspace.read("rental/invoice.py")
    hits = [h for h in rules.check(ast.parse(source), facts, "rental/invoice.py")]
    assert [h.line for h in hits if h.rule == "arguments-out-of-order"] == [7, 11, 16, 20, 21, 22]
    fixed = source.replace("(returned_at, contract.due_at)", "(contract.due_at, returned_at)")
    hits = rules.check(ast.parse(fixed), facts, "rental/invoice.py")
    assert 7 not in [h.line for h in hits if h.rule == "arguments-out-of-order"]


# --- copied tables ---------------------------------------------------------------------------


def copied(tmp_path, files: dict[str, str]) -> list[Finding]:
    workspace, index = workspace_of(tmp_path, files)
    return static.copied_table_findings(workspace, index)


def test_tables_written_again_in_another_module(tmp_path):
    found = copied(
        tmp_path,
        {
            "crm/__init__.py": "",
            "crm/models.py": """
                import enum


                class Priority(enum.Enum):
                    HIGH = 1
                    NORMAL = 2
                    LOW = 3
                """,
            "crm/pipeline.py": """
                from datetime import timedelta
                from decimal import Decimal

                from crm.models import Priority

                STAGE_PROBABILITY = {
                    "lead": Decimal("0.10"),
                    "qualified": Decimal("0.25"),
                    "proposal": Decimal("0.50"),
                    "negotiation": Decimal("0.75"),
                    "won": Decimal("1.00"),
                    "lost": Decimal("0.00"),
                }


                class Policy:
                    TARGETS = {
                        Priority.HIGH: timedelta(hours=4),
                        Priority.NORMAL: timedelta(hours=24),
                        Priority.LOW: timedelta(hours=72),
                    }
                """,
            "crm/forecast.py": """
                from crm.models import Priority

                STAGE_ODDS = {
                    "lead": 0.1,
                    "qualified": 0.25,
                    "proposal": 0.5,
                    "negotiation": 0.75,
                }
                _HOURS = {Priority.HIGH: 4, Priority.NORMAL: 24, Priority.LOW: 72}


                def odds(stage):
                    table = {"lead": 0.1, "qualified": 0.25, "proposal": 0.5, "won": 1}
                    return table[stage]
                """,
        },
    )
    assert [(f.line_start, f.title) for f in found] == [
        (
            3,
            "`forecast.STAGE_ODDS` in crm/forecast.py copies the table "
            "`pipeline.STAGE_PROBABILITY` from crm/pipeline.py",
        ),
        (
            9,
            "`forecast._HOURS` in crm/forecast.py copies the table `pipeline.Policy.TARGETS` "
            "from crm/pipeline.py",
        ),
        (
            13,
            "`odds` in crm/forecast.py copies the table `pipeline.STAGE_PROBABILITY` from "
            "crm/pipeline.py",
        ),
    ]
    first = found[0]
    assert first.source == "static:index:copied-table" and first.file == "crm/forecast.py"
    assert first.category is Category.ARCHITECTURE and first.severity is Severity.MEDIUM
    assert not first.fixable and first.line_end == 8
    assert "4 of the 6 entries of `STAGE_PROBABILITY`" in first.explanation
    assert "timedelta(hours=" in found[1].explanation


def test_shared_or_coincidental_tables_are_not_copies(tmp_path):
    found = copied(
        tmp_path,
        {
            "app/__init__.py": "",
            "app/models.py": """
                import ast
                import enum


                class Summary:
                    count: int
                    total: float
                    mean: float
                    minimum: float
                    maximum: float


                class Color(enum.Enum):
                    RED = "red"
                    GREEN = "green"
                    BLUE = "blue"


                RATES = {"basic": 0.15, "plus": 0.25, "gold": 0.35}
                DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday")
                SORTABLE = frozenset({"count", "total", "mean", "minimum", "maximum"})
                SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                SUFFIXES = frozenset({".py", ".toml", ".cfg", ".ini", ".txt", ".md"})
                PAIR = {"a": 0.5, "b": 0.7}
                """,
            "app/report.py": """
                import ast

                from app import models
                from app.models import RATES

                # Uses the table it repeats; a colour enum's values, weekdays, a class's
                # field names, isinstance groups, a few items picked from a longer list
                # and a two-entry table.
                LOCAL_RATES = {"basic": 0.15, "plus": 0.25, "gold": 0.35}
                COLORS = ("red", "green", "blue")
                WORKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday"]
                COLUMNS = ("key", "count", "total", "mean", "minimum", "maximum")
                CONFIG = (".toml", ".cfg", ".ini")
                SMALL = {"a": 0.5, "b": 0.7}


                def visit(node):
                    return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))


                def price(plan):
                    return RATES[plan], models
                """,
            # Same values in a module of another package that does not import the table.
            "other/__init__.py": "",
            "other/pricing.py": """
                PLAN_RATES = {"basic": 0.15, "plus": 0.25, "gold": 0.35}
                """,
            "app/again.py": """
                SAME = {"x": 1.5, "y": 2.5, "z": 3.5}
                TWICE = {"x": 1.5, "y": 2.5, "z": 3.5}
                """,
            "tests/test_rates.py": """
                EXPECTED = {"basic": 0.15, "plus": 0.25, "gold": 0.35}
                """,
        },
    )
    assert found == []


def test_record_fields_copied_as_tuples(tmp_path):
    (finding,) = copied(
        tmp_path,
        {
            "cold/__init__.py": "",
            "cold/products.py": """
                from dataclasses import dataclass


                @dataclass
                class ProductClass:
                    name: str
                    min_c: float
                    max_c: float
                    minutes: int


                PRODUCT_CLASSES = {
                    "frozen": ProductClass("frozen", -60.0, -18.0, 30),
                    "chilled": ProductClass("chilled", 0.0, 5.0, 60),
                    "pharma": ProductClass("pharma", 2.0, 8.0, 15),
                }
                """,
            "cold/manifests.py": """
                from cold.products import ProductClass

                LIMITS = {"frozen": (-60.0, -18.0), "chilled": (0.0, 5.0), "pharma": (2.0, 8.0)}
                # Other numbers of the records, or numbers out of order, are not the fields.
                OTHER = {"frozen": (-18.0, -60.0), "chilled": (5.0, 60.0), "pharma": (8.0, 9.0)}
                """,
        },
    )
    assert finding.title.startswith("`manifests.LIMITS` in cold/manifests.py copies the table")
    assert finding.line_start == 3


# --- the same rule in two places (reimplemented and clones) ----------------------------------


def rules_found(tmp_path, files: dict[str, str]) -> list[Finding]:
    workspace, index = workspace_of(tmp_path, files)
    return static.reimplemented_findings(workspace, index)


def test_one_setting_under_two_names_with_units(tmp_path):
    found = rules_found(
        tmp_path,
        {
            "stage/__init__.py": "",
            "stage/boxoffice.py": """
                from datetime import timedelta

                CHANGES_CLOSE = timedelta(hours=48)
                REFUND_FEE_PERCENT = 15


                def can_refund(hours_left):
                    return timedelta(hours=hours_left) >= CHANGES_CLOSE
                """,
            "stage/subscriptions.py": """
                CHANGES_CLOSE_HOURS = 48
                REFUND_FEE_RATE = 0.15
                # The same value with an unrelated name, and a related name with another value.
                SEATS_PER_ROW = 48
                CHANGES_OPEN_HOURS = 72


                def can_exchange(hours_left):
                    return hours_left >= CHANGES_CLOSE_HOURS
                """,
        },
    )
    assert sorted((f.title, f.line_start) for f in found) == [
        (
            "`subscriptions.CHANGES_CLOSE_HOURS` is the same setting as "
            "`boxoffice.CHANGES_CLOSE` under another name",
            9,
        ),
        (
            "`subscriptions.REFUND_FEE_RATE` is the same setting as "
            "`boxoffice.REFUND_FEE_PERCENT` under another name",
            2,
        ),
    ]


def test_one_format_parsed_with_two_copies_of_a_pattern(tmp_path):
    (finding,) = rules_found(
        tmp_path,
        {
            "museum/__init__.py": "",
            "museum/accessions.py": r"""
                import re

                ACCESSION_PATTERN = re.compile(r"^(\d{4})\.(\d{1,4})$")
                WORD = re.compile(r"[a-z]+")
                """,
            "museum/loans.py": r"""
                import re

                _NUMBER = re.compile(r"^(\d{4})\.(\d{1,4})$")
                # Short or plain patterns are shared by chance.
                _WORD = re.compile(r"[a-z]+")


                def canonical(text):
                    match = _NUMBER.match(text)
                    return match.group(0) if match else _WORD.sub("", text)
                """,
        },
    )
    assert finding.title == (
        "`loans.canonical` parses the same format as `accessions.ACCESSION_PATTERN` with its "
        "own copy of the pattern"
    )
    assert (finding.file, finding.line_start) == ("museum/loans.py", 9)


def test_helper_body_written_out_instead_of_called(tmp_path):
    workspace, index = workspace_of(
        tmp_path,
        {
            "shop/__init__.py": "",
            "shop/invoices.py": """
                def totals(invoice, rate):
                    net = sum(line.cents for line in invoice.lines) + invoice.fee
                    vat = round(net * rate)
                    return net, vat


                def render(invoice, rate):
                    rows = [invoice.number]
                    net = sum(line.cents for line in invoice.lines) + invoice.fee
                    vat = round(net * rate)
                    rows.append(f"{net} {vat}")
                    return rows


                def statement(invoice, rate):
                    net, vat = totals(invoice, rate)
                    net = sum(line.cents for line in invoice.lines) + invoice.fee
                    vat = round(net * rate)
                    return net + vat
                """,
        },
    )
    found = [f for f in static.clone_findings(workspace, index) if "writes out" in f.title]
    # `statement` calls the helper, so its copy is not a forgotten call.
    assert [(f.title, f.line_start, f.line_end) for f in found] == [
        (
            "`render` in shop/invoices.py writes out the body of `totals` instead of calling it",
            9,
            10,
        )
    ]
