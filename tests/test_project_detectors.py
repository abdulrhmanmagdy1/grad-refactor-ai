"""Project review mode, the detectors for dead code, copy-pasted code, path traversal and
unescaped HTML, each with the cases that must not be reported."""

from __future__ import annotations

import ast
import io
import textwrap
import zipfile

from refactor_ai.project import clones, deadcode, fixes, rules, static
from refactor_ai.project.index import build_index
from refactor_ai.project.models import Category, Finding, Severity
from refactor_ai.project.workspace import extract_project


def code(text: str) -> str:
    return textwrap.dedent(text).lstrip("\n")


def hits(source: str, rule: str, facts: rules.ProjectFacts | None = None) -> list[rules.RuleHit]:
    return [hit for hit in rules.check(ast.parse(code(source)), facts) if hit.rule == rule]


def lines(source: str, rule: str) -> list[tuple[int, int]]:
    return [(hit.line, hit.end_line) for hit in hits(source, rule)]


def workspace_of(tmp_path, files: dict[str, str]):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, code(content))
    workspace = extract_project(buffer.getvalue(), tmp_path / "ws")
    return workspace, build_index(workspace)


# --- unreachable code -------------------------------------------------------------------


def test_unreachable_code_after_leaving_statements():
    source = """
    def after_return(x):
        return x
        print(x)
        x += 1

    def after_raise(x):
        raise ValueError(x)
        return x

    def in_loop(items):
        for item in items:
            continue
            print(item)

    def after_full_if(x):
        if x:
            return 1
        else:
            raise ValueError(x)
        return 2

    def after_endless_loop():
        while True:
            pass
        return 1
    """
    assert lines(source, "unreachable-code") == [(3, 4), (8, 8), (13, 13), (20, 20), (25, 25)]
    first = hits(source, "unreachable-code")[0]
    assert first.title == "Unreachable code in `after_return`"
    assert "the `return` at line 2" in first.message


def test_reachable_code_is_not_reported():
    source = """
    import contextlib

    def empty_generator():
        return
        yield

    def half_if(x):
        if x:
            return 1
        return 2

    def suppressed():
        with contextlib.suppress(ValueError):
            raise ValueError()
        return 1

    def handled():
        try:
            return int("x")
        except ValueError:
            pass
        return 0

    def loop_with_break(items):
        while True:
            if items:
                break
        return 1
    """
    assert lines(source, "unreachable-code") == []


# --- branches that never run -------------------------------------------------------------


def test_constant_conditions():
    source = """
    def f(x):
        if False:
            x += 1
        if True:
            x += 2
        else:
            x += 3
        while 0:
            x += 4
        if not True:
            x += 5
        return x
    """
    assert lines(source, "constant-condition") == [(2, 3), (7, 7), (8, 9), (10, 11)]
    assert "the `else` branch of `if True:`" in hits(source, "constant-condition")[1].message


def test_constant_condition_ignores_named_flags_and_endless_loops():
    source = """
    from typing import TYPE_CHECKING
    DEBUG = False
    if TYPE_CHECKING:
        import os

    def f(x):
        if DEBUG:
            x += 1
        while True:
            if x:
                break
        if True:
            x += 2
        return x
    """
    assert lines(source, "constant-condition") == []


def test_shadowed_elif_and_except_branches():
    source = """
    def grade(score):
        if score >= 50:
            return "pass"
        elif score >= 90:
            return "distinction"
        elif score >= 50:
            return "again"
        return "fail"

    def bucket(x):
        if x < 10:
            return 1
        elif x >= 10:
            return 2
        elif x == 5:
            return 3
        elif 0 <= x < 4:
            return 4

    def parse(text):
        try:
            return int(text)
        except Exception:
            return None
        except ValueError:
            return 0
    """
    found = hits(source, "shadowed-branch")
    assert [(h.line, h.end_line) for h in found] == [(4, 5), (6, 7), (15, 16), (17, 18), (25, 26)]
    assert "`score >= 50` at line 2" in found[0].message
    assert found[-1].title == "Exception handler that never runs in `parse`"


def test_branches_that_can_run_are_not_reported():
    source = """
    class ProjectError(Exception):
        pass

    def grade(score):
        if score >= 90:
            return "distinction"
        elif score >= 50:
            return "pass"
        elif score > 49.5:
            return "close"
        return "fail"

    def draws(items):
        if next(items):
            return 1
        elif next(items):
            return 2

    def other_subject(a, b):
        if a > 5:
            return 1
        elif b > 5:
            return 2

    def parse(text):
        try:
            return int(text)
        except ValueError:
            return 0
        except Exception:
            return None
        except ProjectError:
            return -1
    """
    assert lines(source, "shadowed-branch") == []


# --- path traversal ------------------------------------------------------------------------


def test_path_traversal_from_parameters():
    source = """
    import os
    import shutil
    from pathlib import Path

    class Store:
        def __init__(self, folder: Path) -> None:
            self.folder = folder

        def export_path(self, name: str) -> Path:
            return self.folder / f"{name}.json"

        def read(self, name: str) -> str:
            return (self.folder / name).read_text(encoding="utf-8")

    def remove(base_dir, user_name):
        target = os.path.join(base_dir, user_name)
        shutil.rmtree(target)

    def write(root: Path, name: str, data: bytes) -> None:
        path = Path(root, "uploads", name).with_suffix(".bin")
        path.write_bytes(data)

    def legacy(name: str) -> str:
        with open(f"exports/{name}.txt") as handle:
            return handle.read()
    """
    found = hits(source, "path-traversal")
    assert [h.line for h in found] == [10, 13, 16, 20, 24]
    assert found[0].title == "Path built from `name` can leave its folder in `export_path`"
    assert "`self.folder`" in found[0].message and "returned to the caller" in found[0].message
    assert "`shutil.rmtree()`" in found[2].message


def test_checked_or_trusted_paths_are_not_reported():
    source = """
    import os
    import re
    from pathlib import Path

    ALLOWED = {"daily", "weekly"}

    def contained(root: Path, name: str) -> str:
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError(name)
        return path.read_text()

    def common(root: str, name: str) -> str:
        path = os.path.realpath(os.path.join(root, name))
        if os.path.commonpath([path, root]) != root:
            raise ValueError(name)
        return open(path).read()

    def base_name_only(root: Path, name: str) -> str:
        return (root / Path(name).name).read_text()

    def base_name_call(root: str, name: str) -> str:
        return open(os.path.join(root, os.path.basename(name))).read()

    def dots_refused(root: Path, name: str) -> Path:
        if ".." in name or "/" in name:
            raise ValueError(name)
        return root / name

    def allow_listed(root: Path, name: str) -> Path:
        if name not in ALLOWED:
            raise ValueError(name)
        return root / name

    def pattern(root: Path, name: str) -> Path:
        if not re.fullmatch(r"[a-z]+", name):
            raise ValueError(name)
        return root / name

    def default_name(folder: Path, name: str = "daily.csv") -> Path:
        return folder / name

    def number(root: Path, entry: int) -> Path:
        return root / str(entry)

    def ratio(total, count):
        return total / count

    def only_logged(root: Path, name: str) -> None:
        print(root / name)

    def relative_path(root: Path, sub: Path) -> Path:
        return root / sub
    """
    assert hits(source, "path-traversal") == []


# --- unescaped HTML ------------------------------------------------------------------------


def test_unescaped_html_from_parameters_and_text_fields():
    source = """
    from dataclasses import dataclass

    @dataclass
    class User:
        display_name: str
        user_id: int

    def card(user: User, title: str) -> str:
        return (
            f'<div id="u{user.user_id}">'
            f"<span>{user.display_name}</span>"
            "</div>"
        )

    def heading(title):
        return "<h1>" + title + "</h1>"

    def item(label: str) -> str:
        return "<li>{}</li>".format(label)

    def cell(text: str) -> str:
        return "<td>%s</td>" % text

    class Badge:
        def __init__(self, label: str) -> None:
            self.label = label

        def html(self) -> str:
            return f"<b>{self.label}</b>"
    """
    found = hits(source, "unescaped-html")
    assert [(h.line, h.end_line) for h in found] == [
        (11, 11),
        (16, 16),
        (19, 19),
        (22, 22),
        (29, 29),
    ]
    assert found[0].title == "Unescaped `user.display_name` in HTML built by `card`"
    assert "user_id" not in found[0].message


def test_escaped_or_non_text_values_are_not_reported():
    source = """
    import html
    from datetime import date

    def page(title: str, when: date, count: int, rows: list[str]) -> str:
        safe = html.escape(title)
        manual = title.replace("&", "&amp;").replace("<", "&lt;")
        return (
            f"<h1>{safe}</h1><p>{when}</p><p>{count}</p><p>{len(rows)}</p>"
            f"<p>{manual}</p><p>{html.escape(title)}</p>"
        )

    def message(line: str) -> str:
        raise ValueError(f"expected '<quantity> [unit] | <name>', got {line!r}")

    def compare(a: str, b: str) -> str:
        return f"{a} < {b}"
    """
    assert hits(source, "unescaped-html") == []


def test_text_fields_come_from_other_modules(tmp_path):
    workspace, index = workspace_of(
        tmp_path,
        {
            "app/__init__.py": "",
            "app/users.py": """
                from dataclasses import dataclass

                @dataclass
                class User:
                    name: str
                    age: int
                """,
            "app/pages.py": """
                from app.users import User

                def profile(user: User) -> str:
                    return f"<p>{user.age}</p><h2>{user.name}</h2>"
                """,
            "tests/test_pages.py": """
                from pathlib import Path

                def write(tmp: Path, name: str) -> None:
                    (tmp / name).write_text("<b>x</b>")
                """,
        },
    )
    found = [f for f in static.rule_findings(workspace, index) if f.category is Category.SECURITY]
    assert [(f.source, f.file, f.line_start) for f in found] == [
        ("static:rule:unescaped-html", "app/pages.py", 4)
    ]
    assert found[0].severity is Severity.HIGH and found[0].fixable
    assert found[0].symbol == "profile"


def test_recheck_uses_the_project_facts():
    facts = rules.ProjectFacts({"User": frozenset({"name"})})
    header = "import html\n\nfrom users import User\n\n\n"
    before = header + 'def profile(user: User) -> str:\n    return f"<b>{user.name}</b>"\n'
    after = 'def profile(user: User) -> str:\n    return f"<b>{html.escape(user.name)}</b>"\n'
    finding = Finding(
        id="F001",
        category=Category.SECURITY,
        severity=Severity.HIGH,
        source="static:rule:unescaped-html",
        file="m.py",
        line_start=7,
        line_end=7,
        symbol="profile",
        title="t",
        explanation="e",
    )
    span = fixes.function_span(before, "profile", 7)
    same = fixes.apply_fix(before, "m.py", span, fixes.function_text(before, span))
    escaped = fixes.apply_fix(before, "m.py", span, after)
    assert fixes.static_recheck([finding], "m.py", before, span, same, facts).status == "fail"
    assert fixes.static_recheck([finding], "m.py", before, span, escaped, facts).status == "pass"


# --- unused definitions --------------------------------------------------------------------


def unused_names(files: dict[str, str], tests: set[str] = frozenset(), texts=()) -> list[str]:
    trees = {name: ast.parse(code(text)) for name, text in files.items()}
    return [u.qualname for u in deadcode.find_unused(trees, skip=tests, texts=texts)]


def test_unused_private_definitions_are_found():
    files = {
        "shop/report.py": """
            class _Row:
                pass

            class Report:
                def __init__(self, rows):
                    self._rows = rows
                    self._cache = {}

                def total(self):
                    return sum(self._rows)

                def _format(self):
                    return str(self.total())

            def _money(value):
                return f"{value:.2f}"

            def _countdown(n):
                return _countdown(n - 1) if n else 0

            def public_but_unused():
                return 1
            """,
    }
    assert unused_names(files) == [
        "_Row",
        "Report._format",
        "Report._cache",
        "_money",
        "_countdown",
    ]


def test_names_used_in_other_ways_are_not_reported():
    files = {
        "pkg/__init__.py": """
            from pkg.impl import _exported
            __all__ = ["_listed"]

            def _listed():
                return 1
            """,
        "pkg/impl.py": """
            import argparse
            from app import route

            def _exported():
                return 1

            def _by_name():
                return 2

            def _only_tested():
                return 3

            def _entry_point():
                return 4

            @route("/x")
            def _registered():
                return 5

            def _used_later():
                return 6

            class Handler:
                def __repr__(self):
                    return "h"

                def _missing_(self):
                    return None

                def dispatch(self, kind):
                    return getattr(self, f"_on_{kind}")()

                def _on_start(self):
                    return 1

                def call(self):
                    return getattr(self, "_by_name")

            class Formatter(argparse.HelpFormatter):
                def _split_lines(self, text, width):
                    return [text]

            if __name__ == "__main__":
                _used_later()
            """,
        "tests/test_impl.py": """
            from pkg import impl

            def _helper_in_tests():
                return impl._only_tested()
            """,
    }
    texts = ['[project.scripts]\nrun = "pkg.impl:_entry_point"\n']
    assert unused_names(files, tests={"tests/test_impl.py"}, texts=texts) == []


def test_unused_findings_name_the_symbol(tmp_path):
    workspace, index = workspace_of(
        tmp_path,
        {
            "billing.py": """
                def _money(value):
                    return f"{value:.2f}"

                def invoice(total):
                    return str(total)
                """,
        },
    )
    (finding,) = static.unused_findings(workspace, index)
    assert (
        finding.title == "Function `_money` in billing.py is never called anywhere in the project"
    )
    assert (finding.line_start, finding.line_end, finding.symbol) == (1, 2, "_money")
    assert finding.category is Category.QUALITY and not finding.fixable
    assert finding.source == "static:index:unused-definition"


# --- copy-pasted code ----------------------------------------------------------------------

DISCOUNT = """
def {name}(order, {rate}):
    subtotal = 0
    for line in order.lines:
        subtotal += line.price * line.quantity
    if subtotal > {limit}:
        {rate} = {rate} * 2
    discount = subtotal * {rate}
    if discount > order.cap:
        discount = order.cap
    total = subtotal - discount
    order.total = total
    return round(total, 2)
"""


def test_clone_across_modules_with_renamed_locals_and_literals(tmp_path):
    workspace, index = workspace_of(
        tmp_path,
        {
            "cart.py": DISCOUNT.format(name="apply_discount", rate="rate", limit=100),
            "invoice.py": "import math\n\n"
            + DISCOUNT.format(name="discounted_price", rate="share", limit=250),
        },
    )
    (finding,) = static.clone_findings(workspace, index)
    assert finding.title == (
        "`apply_discount` in cart.py and `discounted_price` in invoice.py have the same body"
    )
    assert (finding.file, finding.line_start, finding.line_end) == ("cart.py", 2, 12)
    assert "lines 5-15 of invoice.py" in finding.explanation
    assert finding.category is Category.QUALITY and not finding.fixable


def test_clone_inside_larger_functions_and_one_module():
    body = code(DISCOUNT.format(name="x", rate="rate", limit=1)).splitlines()[1:]
    block = "\n".join(body[:-1])
    source = (
        f"def first(order, rate):\n    print('a')\n{block}\n    return 1\n\n\n"
        f"def second(order, rate):\n    log = []\n    log.append(order)\n{block}\n    return log\n"
    )
    (clone,) = clones.find_clones({"m.py": source})
    assert (clone.first.symbol, clone.second.symbol) == ("first", "second")
    assert (clone.first.line_start, clone.first.line_end) == (3, 12)
    assert (clone.second.line_start, clone.second.line_end) == (19, 28)
    assert not clone.whole and clone.statements >= clones.MIN_STATEMENTS


def test_short_whole_function_clone():
    one = code(
        """
        import calendar
        from datetime import date

        def month_range(year, month):
            last_day = calendar.monthrange(year, month)[1]
            return date(year, month, 1), date(year, month, last_day)
        """
    )
    two = one.replace("month_range", "_bounds").replace("last_day", "days")
    (clone,) = clones.find_clones({"a.py": one, "b.py": two})
    assert clone.whole and clone.statements == 2


READER = """def {0}(path):
    rows = []
    with open(path) as handle:
        for line in handle:
            parts = line.split(",")
            if len(parts) != 3:
                continue
            rows.append((parts[0], float(parts[1]), int(parts[2])))
    rows.sort()
    return rows
"""


def test_small_test_async_and_identical_copies_are_not_clones(tmp_path):
    small = "def {0}(a):\n    b = a + 1\n    c = b * 2\n    return c\n"
    twin = code(DISCOUNT.format(name="price", rate="rate", limit=1))
    files = {
        "small.py": small.format("one") + "\n\n" + small.format("two"),
        "tests/test_a.py": DISCOUNT.format(name="test_one", rate="r", limit=1),
        "tests/test_b.py": DISCOUNT.format(name="test_two", rate="r", limit=1),
        "sync.py": twin,
        "aio.py": twin.replace("def price", "async def price"),
        "same.py": READER.format("a") + "\n\n" + READER.format("b"),
    }
    workspace, index = workspace_of(tmp_path, files)
    found = static.clone_findings(workspace, index)
    # Only same.py's copies, already reported as one duplicate-function finding.
    assert found == []
    assert any(f.source == "static:index:duplicate-function" for f in static.index_findings(index))


def test_three_copies_give_two_clones():
    files = {f"m{n}.py": DISCOUNT.format(name=f"f{n}", rate="rate", limit=n) for n in range(3)}
    assert len(clones.find_clones(files)) == 2


# --- the scan ------------------------------------------------------------------------------


def test_scan_reports_the_new_detectors(tmp_path):
    workspace, index = workspace_of(
        tmp_path,
        {
            "app.py": """
                from pathlib import Path

                def export_path(folder: Path, name: str) -> Path:
                    return folder / f"{name}.json"

                def _unused():
                    return 1

                def total(items):
                    return sum(items)
                    print(items)
                """,
        },
    )
    findings, _ = static.scan(workspace, index)
    by_source = {f.source: f for f in findings}
    assert by_source["static:rule:path-traversal"].category is Category.SECURITY
    assert by_source["static:rule:path-traversal"].fixable
    assert by_source["static:rule:unreachable-code"].line_start == 11
    assert by_source["static:rule:unreachable-code"].fixable
    assert by_source["static:index:unused-definition"].symbol == "_unused"


# --- business rules written twice ----------------------------------------------------------

DRIVERS = '''
from datetime import date


class Driver:
    def __init__(self, name: str, license_expires: date) -> None:
        self.name = name
        self.license_expires = license_expires

    def can_drive(self, day: date) -> bool:
        """Whether the licence is still valid on `day`."""
        return self.license_expires >= day
'''


def copied_rules(tmp_path, files: dict[str, str]) -> list[Finding]:
    workspace, index = workspace_of(tmp_path, files)
    return static.reimplemented_findings(workspace, index)


def test_method_rule_rewritten_with_a_flipped_or_negated_comparison(tmp_path):
    found = copied_rules(
        tmp_path,
        {
            "fleet/__init__.py": "",
            "fleet/drivers.py": DRIVERS,
            "fleet/trips.py": """
                from fleet.drivers import Driver


                class TripLog:
                    def __init__(self):
                        self.trips = []

                    def record(self, driver: Driver, day):
                        if day <= driver.license_expires:
                            self.trips.append((driver.name, day))

                    def check(self, driver, day):
                        if day > driver.license_expires:
                            raise ValueError("expired")
                """,
        },
    )
    assert [(f.title, f.line_start) for f in found] == [
        (
            "`TripLog.record` in fleet/trips.py re-implements `Driver.can_drive` from "
            "fleet/drivers.py",
            9,
        ),
        (
            "`TripLog.check` in fleet/trips.py re-implements `Driver.can_drive` from "
            "fleet/drivers.py",
            13,
        ),
    ]
    first, second = found
    assert first.source == "static:index:reimplemented-rule"
    assert first.category is Category.ARCHITECTURE and first.severity is Severity.MEDIUM
    assert not first.fixable and first.symbol == "TripLog.record"
    assert "drift apart" in first.explanation and "fleet/drivers.py" in first.recommendation
    assert "the opposite of" in second.explanation
    assert second.recommendation.startswith("Call `not Driver.can_drive(...)`")


def test_function_rule_with_constants_locals_and_de_morgan(tmp_path):
    found = copied_rules(
        tmp_path,
        {
            "school/__init__.py": "",
            "school/quizzes.py": """
                PASS_PERCENT = 70


                def is_passing(score, total):
                    needed = PASS_PERCENT * total
                    return score * 100 >= needed


                def in_range(low, high, first, second):
                    return low <= first.points and second.points <= high
                """,
            "school/certificates.py": """
                from school import quizzes


                def grade(correct, questions):
                    limit = quizzes.PASS_PERCENT * len(questions)
                    if correct * 100 < limit:
                        return "fail"
                    return "pass"


                def issue(correct, questions):
                    return correct * 100 >= 70 * len(questions)


                def review(attempt, low, high):
                    if attempt.first.points < low or attempt.second.points > high:
                        raise ValueError("out of range")
                """,
        },
    )
    assert [(f.symbol, f.line_start) for f in found] == [
        ("grade", 6),
        ("issue", 12),
        ("review", 16),
    ]
    assert found[0].title == (
        "`grade` in school/certificates.py re-implements `quizzes.is_passing` from "
        "school/quizzes.py"
    )
    # The literal 70 inside the copied rule is not reported a second time.
    assert all("literal" not in f.title for f in found)
    assert "`quizzes.in_range`" in found[2].title


def test_literal_instead_of_a_constant(tmp_path):
    found = copied_rules(
        tmp_path,
        {
            "school/__init__.py": "",
            "school/models.py": "class Student:\n    pass\n",
            "school/quizzes.py": "PASS_PERCENT = 70\n",
            "school/fees.py": """
                from decimal import Decimal

                LATE_FEE = Decimal("2.50")
                """,
            "school/certificates.py": """
                from school import quizzes


                def issue(student, percent):
                    if percent >= 70:
                        return f"certificate for {student}"
                    return quizzes
                """,
            "school/library.py": """
                from decimal import Decimal

                from school.models import Student


                def late_fee_for(student: Student, days: int) -> Decimal:
                    return days * Decimal("2.5")
                """,
        },
    )
    assert [f.title for f in found] == [
        "`certificates.issue` uses the literal 70 instead of `quizzes.PASS_PERCENT`",
        "`library.late_fee_for` uses the literal Decimal('2.5') instead of `fees.LATE_FEE`",
    ]
    assert found[0].line_start == 5 and found[0].category is Category.ARCHITECTURE
    assert "school/quizzes.py" in found[0].recommendation


def test_second_constant_for_the_same_value(tmp_path):
    (finding,) = copied_rules(
        tmp_path,
        {
            "gym/__init__.py": "",
            "gym/membership.py": """
                TRIAL_PERIOD = 14


                def billable(days):
                    return max(days - TRIAL_PERIOD, 0)
                """,
            # The names share no word, but both constants are taken from a number of days.
            "gym/invoices.py": """
                from gym.membership import billable

                GRACE = 14


                def charged(days):
                    return days - GRACE if days > GRACE else billable(0)
                """,
        },
    )
    assert finding.title == "`invoices.GRACE` repeats the value of `membership.TRIAL_PERIOD` (14)"
    assert (finding.file, finding.line_start) == ("gym/invoices.py", 3)


def test_other_objects_and_callers_of_the_rule_are_not_copies(tmp_path):
    found = copied_rules(
        tmp_path,
        {
            "fleet/__init__.py": "",
            "fleet/drivers.py": DRIVERS,
            "fleet/permits.py": """
                from fleet.drivers import Driver


                class Permit:
                    def valid(self, day):
                        return self.license_expires >= day


                def assign(driver: Driver, day):
                    if driver.can_drive(day) and day <= driver.license_expires:
                        return driver
                    return None


                def stale(token, day):
                    return day > token.license_expires
                """,
        },
    )
    assert found == []


def test_everyday_code_is_not_a_reimplemented_rule(tmp_path):
    found = copied_rules(
        tmp_path,
        {
            "shop/__init__.py": "",
            "shop/rules.py": """
                import enum

                MAX_ITEMS = 5
                PERCENT = 100
                DAYS_IN_WEEK = 7
                RETRY_SECONDS = 45
                LIMIT_A = 70
                TAG_FIRST = 50
                TAG_SECOND = 51
                TIMEOUT = 30
                HTTP_418_TEAPOT = 418


                class Role(enum.Enum):
                    ADMIN = 1
                    CLERK = 77


                class Order:
                    def is_open(self):
                        return self.closed is None

                    def is_empty(self):
                        return len(self.items) == 0

                    def customer_name(self):
                        return self.customer.name

                    def by_admin(self):
                        return self.user.role == Role.ADMIN

                    def same_customer(self, other):
                        return self.customer == other.customer

                    def is_late(self, day):
                        return self.due < day

                    def internal(self):
                        return self.total * 45 > RETRY_SECONDS
                """,
            # A second LIMIT_A and a second is_late: neither has a single owner.
            "shop/twin.py": """
                LIMIT_A = 70


                class Cart:
                    def is_late(self, day):
                        return self.due < day
                """,
            "shop/checkout.py": """
                from shop import rules
                from shop.rules import Order, Role


                def check(order: Order, other: Order, day, count, code):
                    # Trivial rules: a None test, an empty test, lookups of one value.
                    if order.closed is None or len(order.items) == 0:
                        return False
                    if order.user.role == Role.ADMIN or order.customer == other.customer:
                        return True
                    # A small count without a shared word, common numbers, a constant
                    # defined twice, codes numbered in sequence, an enum member and a
                    # constant whose name spells its value.
                    if count > 5 or count * 100 > 7 or order.total == 70 + 50 + 51:
                        return False
                    if code == 418 or order.total * 77 > 3:
                        return False
                    return order.due < day


                # An override, another class's `self`, and code that already calls the rule.
                class Ledger:
                    def by_admin(self):
                        return self.user.role == Role.ADMIN

                    def overdue(self, day):
                        return self.due < day

                    def reminder(self, order, day):
                        return order.internal() or order.total * 45 > rules.RETRY_SECONDS
                """,
            # Literals in tests, and in a module that does not import the owner.
            "tests/test_rules.py": """
                from shop.rules import RETRY_SECONDS


                def test_retry():
                    assert RETRY_SECONDS * 45 == 45 * 45
                """,
            "standalone.py": """
                def wait(seconds):
                    return seconds * 45 + 30
                """,
        },
    )
    assert found == []
