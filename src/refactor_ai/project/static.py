"""Deterministic findings: ruff, mypy, the project rules, the index metrics, unused private
definitions, copy-pasted code and the guard-clause task.

ruff runs as a separate process on the workspace with a fixed rule selection and no
configuration from the project (`--isolated`); it parses files and never executes them.
Each finding gets a category, a severity and whether it can be fixed inside one function.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from refactor_ai.project import (
    clones,
    cohesion,
    deadcode,
    magic,
    reimplemented,
    rules,
    tables,
)
from refactor_ai.project.index import FunctionInfo, ProjectIndex
from refactor_ai.project.models import Category, Finding, Severity
from refactor_ai.project.workspace import Workspace
from refactor_ai.tasks import guard_clauses

RUFF_TIMEOUT_S = 120
RUFF_SELECT = (
    "F",
    "E711",
    "E712",
    "E721",
    "E722",
    "B",
    "S",
    "PLE",
    "PLW",
    "ARG",
    "SIM",
    "PERF",
    "RET",
    "PLR0911",
    "PLR0912",
    "PLR0913",
    "PLR0915",
)
# assert is normal in tests; an unused loop variable and missing zip(strict=) are noise here.
RUFF_IGNORE = ("S101", "B905", "B007", "RET505", "RET506", "SIM108")

BUG_RULES = frozenset(
    {
        "F402", "F502", "F503", "F504", "F505", "F506", "F507", "F508", "F509", "F521",
        "F522", "F523", "F524", "F525", "F601", "F602", "F631", "F632", "F701", "F702",
        "F704", "F706", "F707", "F811", "F821", "F822", "F823", "F901",
        "B002", "B006", "B008", "B011", "B012", "B015", "B016", "B018", "B020", "B023",
        "B025", "B026", "B029", "B030", "B032", "B033", "B035",
        "PLW0120", "PLW0127", "PLW0128", "PLW0129", "PLW0131", "PLW0177", "PLW0211",
        "PLW0711", "PLW1501", "PLW1508", "PLW2101", "PLW3301",
    }
)  # fmt: skip
HIGH_RULES = frozenset(
    {
        "F821", "F822", "F823", "F632", "F811", "B012", "B020", "B023", "B006",
        "S102", "S307", "S301", "S506", "S602", "S605", "S608", "S701",
    }
)  # fmt: skip
LOW_SECURITY_RULES = frozenset({"S110", "S112", "S311", "S105", "S106", "S107"})
MEDIUM_QUALITY_RULES = frozenset({"E722", "PLR0912", "PLR0915", "PLW0603", "B904"})

# Index thresholds.
LONG_FUNCTION_LINES = 60
HIGH_COMPLEXITY = 10
VERY_HIGH_COMPLEXITY = 20
DEEP_NESTING = 4
MANY_PARAMETERS = 6
LARGE_MODULE_LINES = 400
LARGE_MODULE_FUNCTIONS = 30
HUB_FAN_OUT = 8


def classify_ruff(code: str | None) -> tuple[Category, Severity]:
    if code is None:
        return Category.BUG, Severity.HIGH  # a syntax error
    if code[:1] == "S" and code[1:2].isdigit():  # bandit (S101...), not simplify (SIM...)
        if code in HIGH_RULES:
            return Category.SECURITY, Severity.HIGH
        if code in LOW_SECURITY_RULES:
            return Category.SECURITY, Severity.LOW
        return Category.SECURITY, Severity.MEDIUM
    if code in BUG_RULES or code.startswith("PLE") or code.startswith("E9"):
        return Category.BUG, Severity.HIGH if code in HIGH_RULES or code.startswith(
            "PLE"
        ) else Severity.MEDIUM
    if code in MEDIUM_QUALITY_RULES:
        return Category.QUALITY, Severity.MEDIUM
    return Category.QUALITY, Severity.LOW


def run_ruff(workspace: Workspace) -> tuple[list[dict], str | None]:
    """ruff's JSON diagnostics for the workspace, or ([], reason) when ruff cannot run."""
    command = [
        sys.executable,
        "-I",  # isolated: the project folder is never on the import path
        "-m",
        "ruff",
        "check",
        "--isolated",
        "--no-cache",
        "--exit-zero",
        "--output-format",
        "json",
        "--target-version",
        "py311",
        "--line-length",
        "100",
        "--select",
        ",".join(RUFF_SELECT),
        "--ignore",
        ",".join(RUFF_IGNORE),
        ".",
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=workspace.root,
            capture_output=True,
            timeout=RUFF_TIMEOUT_S,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [], f"ruff could not run: {type(exc).__name__}"
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip().splitlines()
        return [], f"ruff failed: {detail[-1] if detail else completed.returncode}"
    try:
        diagnostics = json.loads(completed.stdout.decode("utf-8") or "[]")
    except json.JSONDecodeError:
        return [], "ruff returned output that is not JSON"
    root = workspace.root
    for item in diagnostics:
        try:
            item["file"] = Path(item["filename"]).resolve().relative_to(root).as_posix()
        except (KeyError, ValueError):
            item["file"] = None
    return [item for item in diagnostics if item.get("file")], None


def enclosing_function(index: ProjectIndex, file: str, line: int) -> FunctionInfo | None:
    """The innermost function of `file` whose lines contain `line`."""
    module = index.by_file.get(file)
    if module is None:
        return None
    holding = [f for f in module.functions if f.line_start <= line <= f.line_end]
    return min(holding, key=lambda f: f.lines) if holding else None


def _symbol(index: ProjectIndex, file: str, line: int) -> str | None:
    function = enclosing_function(index, file, line)
    if function is not None:
        return function.qualname
    module = index.by_file.get(file)
    return module.name if module else None


def ruff_findings(diagnostics: list[dict], index: ProjectIndex) -> list[Finding]:
    found = []
    for item in diagnostics:
        code = item.get("code")
        category, severity = classify_ruff(code)
        line = item.get("location", {}).get("row") or 1
        end = item.get("end_location", {}).get("row") or line
        file = item["file"]
        in_function = enclosing_function(index, file, line) is not None
        title = item.get("message", "").split("\n")[0].strip() or "Syntax error"
        found.append(
            Finding(
                id="",
                category=category,
                severity=severity,
                source=f"static:ruff:{code or 'syntax-error'}",
                file=file,
                line_start=line,
                line_end=max(line, end),
                symbol=_symbol(index, file, line),
                title=title,
                explanation=item.get("message", title),
                evidence=f"ruff {code}" + (f" ({item['url']})" if item.get("url") else "")
                if code
                else "Python could not parse this file.",
                fixable=in_function and code is not None and category is not Category.ARCHITECTURE,
            )
        )
    return found


RULE_INFO = {
    "iterated-list-mutated": (
        Category.BUG,
        Severity.HIGH,
        "A list is changed while it is iterated",
    ),
    "identity-comparison-of-computed-value": (
        Category.BUG,
        Severity.MEDIUM,
        "Identity comparison of a computed value",
    ),
    "value-never-used": (Category.QUALITY, Severity.LOW, "A value is computed but never used"),
    "unreachable-code": (Category.QUALITY, Severity.MEDIUM, "Unreachable code"),
    "constant-condition": (Category.QUALITY, Severity.LOW, "Branch that never runs"),
    "shadowed-branch": (Category.BUG, Severity.MEDIUM, "Branch that never runs"),
    # Medium: the rule sees one function, not whether its callers pass trusted values.
    "path-traversal": (
        Category.SECURITY,
        Severity.MEDIUM,
        "File path built from input can leave its folder",
    ),
    "unescaped-html": (Category.SECURITY, Severity.HIGH, "Unescaped input in HTML"),
    "arguments-out-of-order": (
        Category.BUG,
        Severity.HIGH,
        "Arguments passed in the wrong order",
    ),
}
# Rules that test files are not checked for: tests build paths and markup from their own
# literals, and call code with arguments chosen for the test.
SKIPPED_IN_TESTS = frozenset({"arguments-out-of-order"})
CONFIG_SUFFIXES = (".toml", ".cfg", ".ini")


def module_trees(workspace: Workspace, index: ProjectIndex) -> dict[str, ast.Module]:
    """The syntax tree of every module that parses, by file."""
    return {
        module.file: ast.parse(workspace.read(module.file))
        for module in index.modules.values()
        if not module.parse_error
    }


def _facts(index: ProjectIndex, trees: dict[str, ast.Module]) -> rules.ProjectFacts:
    modules = [
        rules.SourceModule(
            file=file,
            name=index.by_file[file].name,
            is_package=index.by_file[file].is_package,
            tree=tree,
            is_test=index.by_file[file].is_test,
        )
        for file, tree in trees.items()
    ]
    return rules.project_facts(trees.values(), modules)


def project_facts(workspace: Workspace, index: ProjectIndex) -> rules.ProjectFacts:
    """What the project rules need to know about the whole project: the text fields of its
    classes and the signatures of its functions, methods and classes."""
    return _facts(index, module_trees(workspace, index))


def rule_findings(
    workspace: Workspace, index: ProjectIndex, facts: rules.ProjectFacts | None = None
) -> list[Finding]:
    trees = module_trees(workspace, index)
    facts = facts or _facts(index, trees)
    found = []
    for file, tree in trees.items():
        test = index.by_file[file].is_test
        for hit in rules.check(tree, facts, file):
            category, severity, title = RULE_INFO[hit.rule]
            if test and (category is Category.SECURITY or hit.rule in SKIPPED_IN_TESTS):
                continue
            found.append(
                Finding(
                    id="",
                    category=category,
                    severity=severity,
                    source=f"static:rule:{hit.rule}",
                    file=file,
                    line_start=hit.line,
                    line_end=hit.end_line,
                    symbol=_symbol(index, file, hit.line),
                    title=hit.title or title,
                    explanation=hit.message,
                    evidence=f"project rule {hit.rule}",
                    fixable=enclosing_function(index, file, hit.line) is not None,
                )
            )
    return found


UNUSED_WORDS = {
    "function": ("Function", "is never called anywhere in the project"),
    "method": ("Method", "is never called anywhere in the project"),
    "class": ("Class", "is never used anywhere in the project"),
    "attribute": ("Attribute", "is assigned but never read anywhere in the project"),
}


def unused_findings(workspace: Workspace, index: ProjectIndex) -> list[Finding]:
    """Private functions, methods, classes and attributes that nothing uses."""
    trees = module_trees(workspace, index)
    tests = {module.file for module in index.modules.values() if module.is_test}
    texts = [workspace.read(f) for f in workspace.files if f.endswith(CONFIG_SUFFIXES)]
    found = []
    for unused in deadcode.find_unused(trees, skip=tests, texts=texts):
        kind, verdict = UNUSED_WORDS[unused.kind]
        name = f"self.{unused.name}" if unused.kind == "attribute" else unused.qualname
        if unused.line_start == unused.line_end:
            place = f"line {unused.line_start}"
        else:
            place = f"lines {unused.line_start}-{unused.line_end}"
        if unused.kind == "attribute":
            explanation = (
                f"`{name}` is set at {place} of {unused.file} ({unused.qualname}), but no "
                "module, test or configuration file reads it, so the value is computed and "
                "stored for nothing."
            )
            recommendation = "Remove the attribute and the code that computes it, or use it."
        else:
            explanation = (
                f"`{name}` is defined at {place} of {unused.file}, but no module, test or "
                "configuration file of the project refers to it (by name, attribute or "
                "string), so it is dead code that still has to be read and kept working."
            )
            recommendation = "Delete it, or call it from the place that repeats its logic."
        found.append(
            Finding(
                id="",
                category=Category.QUALITY,
                severity=Severity.LOW,
                source="static:index:unused-definition",
                file=unused.file,
                line_start=unused.line_start,
                line_end=unused.line_end,
                symbol=unused.qualname,
                title=f"{kind} `{name}` in {unused.file} {verdict}",
                explanation=explanation,
                evidence="no use of the name outside its definition (names, attributes, "
                "imports, strings and configuration files)",
                recommendation=recommendation,
            )
        )
    return found


def clone_findings(workspace: Workspace, index: ProjectIndex) -> list[Finding]:
    """Statement sequences repeated in two functions (or twice in one)."""
    sources = {
        module.file: workspace.read(module.file)
        for module in index.modules.values()
        if not module.parse_error
    }
    tests = {module.file for module in index.modules.values() if module.is_test}
    # Identical whole functions are already reported as duplicate-function.
    identical = {
        frozenset({(f.file, f.qualname), (g.file, g.qualname)})
        for group in index.duplicates
        for f in group
        for g in group
        if f is not g
    }
    found = []
    for clone in clones.find_clones(sources, skip=tests):
        first, second = clone.first, clone.second
        places = frozenset({(first.file, first.symbol), (second.file, second.symbol)})
        if clone.whole and places in identical:
            continue
        lines = first.line_end - first.line_start + 1
        if clone.inlined:
            helper = second.symbol.rsplit(".", 1)[-1]
            found.append(
                Finding(
                    id="",
                    category=Category.QUALITY,
                    severity=Severity.MEDIUM,
                    source="static:index:duplicated-code",
                    file=first.file,
                    line_start=first.line_start,
                    line_end=first.line_end,
                    symbol=first.symbol,
                    title=f"`{first.symbol}` in {first.file} writes out the body of "
                    f"`{second.symbol}` instead of calling it",
                    explanation=f"Lines {first.line_start}-{first.line_end} of {first.file} "
                    f"repeat the {clone.statements} assignments of `{second.symbol}` "
                    f"({second.file}, lines {second.line_start}-{second.line_end}) and do not "
                    f"call `{helper}`. The rule now lives in two places: a change to "
                    f"`{helper}` does not reach `{first.symbol}`, and the two give different "
                    "results.",
                    evidence=f"{clone.statements} statements, {clone.tokens} tokens, equal "
                    "syntax trees after renaming",
                    recommendation=f"Call `{helper}` here and use what it returns.",
                )
            )
            continue
        if (first.file, first.symbol) == (second.file, second.symbol):
            title = f"`{first.symbol}` in {first.file} repeats the same {lines}-line block twice"
        else:
            if first.file == second.file:
                pair = f"`{first.symbol}` and `{second.symbol}` in {first.file}"
            else:
                pair = f"`{first.symbol}` in {first.file} and `{second.symbol}` in {second.file}"
            if clone.whole:
                title = f"{pair} have the same body"
            else:
                title = f"{pair} repeat the same {lines}-line block"
        found.append(
            Finding(
                id="",
                category=Category.QUALITY,
                severity=Severity.MEDIUM,
                source="static:index:duplicated-code",
                file=first.file,
                line_start=first.line_start,
                line_end=first.line_end,
                symbol=first.symbol,
                title=title,
                explanation=f"Lines {first.line_start}-{first.line_end} of {first.file} "
                f"(`{first.symbol}`) and lines {second.line_start}-{second.line_end} of "
                f"{second.file} (`{second.symbol}`) hold the same {clone.statements} "
                "statements once local names and literal values are set aside, so a change "
                "to this logic has to be made in both places and the copies can drift apart.",
                evidence=f"{clone.statements} statements, {clone.tokens} tokens, equal "
                "syntax trees after renaming",
                recommendation="Move the shared steps into one function and call it from both "
                "places, passing what differs as arguments.",
            )
        )
    return found


def _source_modules(workspace: Workspace, index: ProjectIndex) -> list[reimplemented.Module]:
    """The modules that parse, without the test files, as the cross-module detectors see them."""
    trees = module_trees(workspace, index)
    return [
        reimplemented.Module(
            file=info.file, name=info.name, tree=trees[info.file], imports=frozenset(info.imports)
        )
        for info in index.modules.values()
        if info.file in trees and not info.is_test
    ]


def reimplemented_findings(workspace: Workspace, index: ProjectIndex) -> list[Finding]:
    """Constants and short rules of one module written out again in another module."""
    found = []
    for copy in reimplemented.find_copies(_source_modules(workspace, index)):
        owner_module = copy.owner_module.rsplit(".", 1)[-1]
        module = copy.module.rsplit(".", 1)[-1]
        # A method is named by its class; a module-level name by its module.
        owner = copy.owner if "." in copy.owner else f"{owner_module}.{copy.owner}"
        drift = "The rule now lives in two places, so a change to one copy does not reach the "
        if copy.kind == "literal":
            user = f"{module}.{copy.symbol}" if copy.symbol else module
            title = f"`{user}` uses the literal {copy.text} instead of `{owner}`"
            explanation = (
                f"Line {copy.line_start} of {copy.file} writes {copy.text}, the value of "
                f"`{copy.owner} = {copy.rule}` that {copy.owner_file} defines at line "
                f"{copy.owner_line}. {drift}other: when the constant changes, {copy.file} keeps "
                "the old value and the two modules drift apart."
            )
            evidence = f"the literal {copy.text} equals {copy.owner} = {copy.rule}"
            recommendation = f"Import `{copy.owner}` from {copy.owner_file} and use it here."
        elif copy.kind == "constant":
            title = f"`{module}.{copy.text}` repeats the value of `{owner}` ({copy.rule})"
            explanation = (
                f"{copy.file} imports {copy.owner_file} but defines its own `{copy.text}` at "
                f"line {copy.line_start} with the value of `{copy.owner} = {copy.rule}` "
                f"({copy.owner_file}, line {copy.owner_line}). {drift}other, and the two "
                "modules drift apart."
            )
            evidence = f"{copy.text} and {copy.owner} are both {copy.rule}"
            recommendation = (
                f"Use `{copy.owner}` from {copy.owner_file} instead of a second constant."
            )
        elif copy.kind == "pattern":
            where = f"`{module}.{copy.symbol}`" if copy.symbol else f"`{module}`"
            title = f"{where} parses the same format as `{owner}` with its own copy of the pattern"
            explanation = (
                f"Line {copy.line_start} of {copy.file} uses the regular expression "
                f"{copy.rule}, which {copy.owner_file} already uses at line {copy.owner_line} "
                f"(`{copy.owner}`). The format is parsed in two places: {drift}other, and "
                "the two modules accept or write different values."
            )
            evidence = f"both modules give {copy.rule} to re"
            recommendation = (
                f"Use the parsing of {copy.owner_file} (`{copy.owner}` or the function built on "
                "it) instead of a second pattern."
            )
        elif copy.kind == "renamed":
            name = copy.text.split(" = ")[0]
            title = f"`{module}.{name}` is the same setting as `{owner}` under another name"
            explanation = (
                f"{copy.file} defines `{copy.text}` at line {copy.line_start}, and "
                f"{copy.owner_file} defines `{copy.owner} = {copy.rule}` at line "
                f"{copy.owner_line}: the names describe the same rule and the values are "
                f"equal once their units are applied. {drift}other, and the two modules "
                "apply different rules."
            )
            evidence = f"{copy.text} and {copy.owner} = {copy.rule} hold the same value"
            recommendation = (
                f"Keep the rule in one place: import `{copy.owner}` from {copy.owner_file} "
                "(or a function that applies it) instead of a second constant."
            )
        else:
            where = f"`{copy.symbol}` in {copy.file}" if copy.symbol else copy.file
            title = f"{where} re-implements `{owner}` from {copy.owner_file}"
            what = "the opposite of what" if copy.negated else "what"
            explanation = (
                f"`{copy.text}` at line {copy.line_start} of {copy.file} computes {what} "
                f"`{copy.owner}` ({copy.owner_file}, line {copy.owner_line}) returns: "
                f"`{copy.rule}`. {drift}other, and the two copies drift apart."
            )
            evidence = (
                f"`{copy.text}` is {'the opposite of ' if copy.negated else ''}`{copy.rule}` "
                "with the parameters replaced by the values used here"
            )
            call = f"not {copy.owner}(...)" if copy.negated else f"{copy.owner}(...)"
            recommendation = f"Call `{call}` from {copy.owner_file} instead of repeating it."
        found.append(
            Finding(
                id="",
                category=Category.ARCHITECTURE,
                severity=Severity.MEDIUM,
                source="static:index:reimplemented-rule",
                file=copy.file,
                line_start=copy.line_start,
                line_end=copy.line_end,
                symbol=copy.symbol or copy.module,
                title=title,
                explanation=explanation,
                evidence=evidence,
                recommendation=recommendation,
            )
        )
    return found


def copied_table_findings(workspace: Workspace, index: ProjectIndex) -> list[Finding]:
    """Lookup tables of one module written out again in another module."""
    found = []
    for copied in tables.find_copies(_source_modules(workspace, index)):
        copy, owner = copied.copy, copied.owner
        owner_name = f"{owner.module.rsplit('.', 1)[-1]}.{owner.name}"
        if copy.constant:
            where = f"`{copy.module.rsplit('.', 1)[-1]}.{copy.name}` in {copy.file}"
            what = f"its own table `{copy.name}`"
            symbol = copy.name
        else:
            where = f"`{copy.name}` in {copy.file}"
            what = "a table literal"
            symbol = copy.name
        size = len(owner.entries)
        part = "all" if copied.shared == size else f"{copied.shared}"
        kind = "entries" if owner.mapping else "items"
        unit = (
            f" (as bare numbers: the original wraps each in `{copied.unit}...)`)"
            if copied.unit
            else ""
        )
        found.append(
            Finding(
                id="",
                category=Category.ARCHITECTURE,
                severity=Severity.MEDIUM,
                source="static:index:copied-table",
                file=copy.file,
                line_start=copy.line_start,
                line_end=copy.line_end,
                symbol=symbol,
                title=f"{where} copies the table `{owner_name}` from {owner.file}",
                explanation=f"Lines {copy.line_start}-{copy.line_end} of {copy.file} write "
                f"{what} with {part} of the {size} {kind} of `{owner.name}` "
                f"({owner.file}, lines {owner.line_start}-{owner.line_end}){unit}, and "
                f"{copy.file} does not use `{owner.name}`. The table now lives in two places: "
                "a key or value changed or added in one copy does not reach the other, and "
                "the two modules silently disagree.",
                evidence=f"{copied.shared} equal {kind} out of {len(copy.entries)} in the "
                f"copy and {size} in `{owner.name}`",
                recommendation=f"Import `{owner.name}` from {owner.file} (or call the function "
                "that uses it) instead of keeping a second copy.",
            )
        )
    return found


MAX_NAMED_PLACES = 4  # functions named in the title of a repeated literal


def repeated_literal_findings(workspace: Workspace, index: ProjectIndex) -> list[Finding]:
    """Distinctive numbers written as bare literals in two or more functions."""
    found = []
    for repeated in magic.find_repeated(_source_modules(workspace, index)):
        first = repeated.functions[0]  # a copy in a function body, not a default
        literals = repeated.literals
        if len(literals) == 1:
            what = f"The number {literals[0]} is"
        else:
            what = f"The numbers {', '.join(literals[:-1])} and {literals[-1]} are"
        functions = repeated.functions
        named = ", ".join(
            f"`{p.module.rsplit('.', 1)[-1]}.{p.symbol}`" for p in functions[:MAX_NAMED_PLACES]
        )
        if len(functions) > MAX_NAMED_PLACES:
            named += f" and {len(functions) - MAX_NAMED_PLACES} more"
        files = repeated.files
        spread = f"{len(files)} modules" if len(files) > 1 else files[0]
        places = "; ".join(f"{p.file}:{p.line} (`{p.symbol}`): `{p.text}`" for p in repeated.places)
        found.append(
            Finding(
                id="",
                category=Category.QUALITY,
                severity=Severity.MEDIUM if len(files) > 1 else Severity.LOW,
                source="static:index:repeated-literal",
                file=first.file,
                line_start=first.line,
                line_end=first.end_line,
                symbol=first.symbol,
                title=f"{what} written out in {len(functions)} functions in {spread} instead of "
                f"one named constant: {named}",
                explanation=f"{what} repeated as a bare literal with the same use in "
                f"{len(functions)} functions and no constant of the project names it: "
                f"{places}. When the rule behind it changes, every copy has to be found and "
                "changed, and a copy that is missed silently keeps the old value.",
                evidence=f"{len(repeated.places)} literals of the same value in "
                f"{len(functions)} functions of {len(files)} module(s); no constant has it",
                recommendation="Define one named constant for the value, next to the code that "
                "owns the rule, and use it in every place.",
            )
        )
    return found


def _job_text(job: cohesion.Job) -> str:
    functions = ", ".join(f"`{name}`" for name in job.functions)
    others = [name for name in job.names if name not in job.functions]
    return functions + (f" (with {', '.join(others)})" if others else "")


def unrelated_jobs_findings(workspace: Workspace, index: ProjectIndex) -> list[Finding]:
    """Modules of unrelated function groups that other modules import one piece at a time."""
    found = []
    for bag in cohesion.find_grab_bags(_source_modules(workspace, index)):
        jobs = bag.jobs
        users = "; ".join(f"{user} uses {', '.join(names)}" for user, names in bag.users)
        moves = []
        for job in jobs:
            takers = [user for user, names in bag.users if set(names) & set(job.names)]
            target = takers[0] if len(takers) == 1 else "a module of its own"
            moves.append(f"`{job.functions[0]}` to {target}")
        found.append(
            Finding(
                id="",
                category=Category.ARCHITECTURE,
                severity=Severity.MEDIUM,
                source="static:index:unrelated-jobs",
                file=bag.file,
                symbol=bag.module,
                title=f"`{bag.module}` is a grab bag of {len(jobs)} unrelated jobs that "
                "different modules import separately: "
                + ", ".join(f"`{job.functions[0]}`" for job in jobs),
                explanation=f"{bag.file} holds {len(jobs)} groups of functions that share no "
                "calls, constants or project types with each other: "
                + "; ".join(_job_text(job) for job in jobs)
                + f". Each importing module takes its own piece: {users}. A module of "
                "unrelated jobs grows with every new helper, ties its importers to changes "
                "they do not need, and keeps each rule away from the code it belongs to.",
                evidence=f"{len(jobs)} unconnected groups of functions; "
                f"{len(bag.users)} importing modules, none using half of them",
                recommendation="Move each job next to the code that uses it or into a module "
                "named for it: " + ", ".join(moves) + ".",
            )
        )
    return found


def index_findings(index: ProjectIndex) -> list[Finding]:
    found = []

    def add(**fields) -> None:
        found.append(Finding(id="", **fields))

    for cycle in index.cycles:
        first = index.modules[cycle[0]]
        add(
            category=Category.ARCHITECTURE,
            severity=Severity.HIGH,
            source="static:index:import-cycle",
            file=first.file,
            symbol=cycle[0],
            title="Import cycle between modules",
            explanation="These modules import each other, directly or through others: "
            + " -> ".join([*cycle, cycle[0]])
            + ". Cycles make import order fragile and the modules impossible to use alone.",
            evidence="internal import graph",
            recommendation="Move the shared code into a module that the others import, or "
            "invert one dependency so the graph has no cycle.",
        )
    for module in index.modules.values():
        if module.parse_error:
            add(
                category=Category.BUG,
                severity=Severity.HIGH,
                source="static:index:parse-error",
                file=module.file,
                symbol=module.name,
                title="The file is not valid Python",
                explanation=module.parse_error,
                evidence="ast.parse",
            )
            continue
        if module.is_test:
            continue
        functions = len(module.functions)
        if module.code_lines > LARGE_MODULE_LINES or functions > LARGE_MODULE_FUNCTIONS:
            add(
                category=Category.ARCHITECTURE,
                severity=Severity.MEDIUM,
                source="static:index:large-module",
                file=module.file,
                symbol=module.name,
                title="Large module with many responsibilities",
                explanation=f"{module.name} has {module.code_lines} code lines and {functions} "
                "functions, which usually means several responsibilities in one place.",
                evidence=f"{module.code_lines} code lines, {functions} functions",
                recommendation="Split it by responsibility into smaller modules.",
            )
        if index.fan_out[module.name] >= HUB_FAN_OUT:
            add(
                category=Category.ARCHITECTURE,
                severity=Severity.LOW,
                source="static:index:high-fan-out",
                file=module.file,
                symbol=module.name,
                title="Module depends on many other modules",
                explanation=f"{module.name} imports {index.fan_out[module.name]} project modules, "
                "so a change in any of them can affect it.",
                evidence=", ".join(sorted(module.imports)),
                recommendation="Check whether it mixes coordination with details that belong in "
                "the modules it imports.",
            )
        for function in module.functions:
            add_function_metrics(add, function)
    for group in index.duplicates:
        first = group[0]
        places = ", ".join(f"{f.file}:{f.line_start} {f.qualname}" for f in group)
        add(
            category=Category.QUALITY,
            severity=Severity.MEDIUM,
            source="static:index:duplicate-function",
            file=first.file,
            line_start=first.line_start,
            line_end=first.line_end,
            symbol=first.qualname,
            title="Duplicated function body",
            explanation=f"{len(group)} functions have the same body: {places}.",
            evidence="identical syntax trees",
            recommendation="Keep one implementation and call it from the other places.",
        )
    if not index.has_tests and index.functions:
        add(
            category=Category.QUALITY,
            severity=Severity.LOW,
            source="static:index:no-tests",
            title="No tests found",
            explanation="The project has no test files, so no change to it can be checked by "
            "running tests.",
            evidence="no test_*.py, *_test.py or tests/ folder",
            recommendation="Add pytest tests for the main functions.",
        )
    return found


def add_function_metrics(add, function: FunctionInfo) -> None:
    common = {
        "file": function.file,
        "line_start": function.line_start,
        "line_end": function.line_end,
        "symbol": function.qualname,
    }
    if function.complexity > HIGH_COMPLEXITY:
        add(
            category=Category.QUALITY,
            severity=Severity.HIGH
            if function.complexity > VERY_HIGH_COMPLEXITY
            else Severity.MEDIUM,
            source="static:index:high-complexity",
            title="Function is hard to follow",
            explanation=f"{function.qualname} has a cyclomatic complexity of "
            f"{function.complexity} (more than {HIGH_COMPLEXITY} paths through it).",
            evidence=f"complexity {function.complexity}",
            recommendation="Extract parts into helper functions or return early.",
            **common,
        )
    if function.lines > LONG_FUNCTION_LINES:
        add(
            category=Category.QUALITY,
            severity=Severity.MEDIUM,
            source="static:index:long-function",
            title="Long function",
            explanation=f"{function.qualname} spans {function.lines} lines.",
            evidence=f"{function.lines} lines",
            recommendation="Split it into smaller functions with one job each.",
            **common,
        )
    if function.nesting >= DEEP_NESTING:
        chain = " > ".join(f"{keyword} (line {line})" for keyword, line in function.nesting_chain)
        add(
            category=Category.QUALITY,
            severity=Severity.MEDIUM,
            source="static:index:deep-nesting",
            title=f"`{function.qualname}` in {function.file} nests control flow "
            f"{function.nesting} levels deep",
            explanation=f"The innermost statements of `{function.qualname}` sit inside "
            f"{function.nesting} nested control blocks: {chain}. Each level adds a condition "
            "the reader has to keep in mind"
            + (
                ", and an else branch ends far from its test."
                if any(keyword == "else" for keyword, _ in function.nesting_chain)
                else "."
            ),
            evidence=f"nesting depth {function.nesting}: {chain}",
            recommendation="Return or continue early (guard clauses) and move the inner "
            "blocks into a helper function.",
            **common,
        )
    if function.parameters > MANY_PARAMETERS:
        add(
            category=Category.QUALITY,
            severity=Severity.LOW,
            source="static:index:many-parameters",
            title="Function takes many parameters",
            explanation=f"{function.qualname} takes {function.parameters} parameters.",
            evidence=f"{function.parameters} parameters",
            recommendation="Group related parameters into an object.",
            **common,
        )


def function_source(workspace: Workspace, function: FunctionInfo) -> str:
    """The function's own lines from `def` to its end (decorators excluded), dedented."""
    lines = workspace.read(function.file).splitlines()
    module = ast.parse("\n".join(lines))
    for node in ast.walk(module):
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.end_lineno == function.line_end
            and node.name == function.name
        ):
            return textwrap.dedent("\n".join(lines[node.lineno - 1 : node.end_lineno])) + "\n"
    return textwrap.dedent("\n".join(lines[function.line_start - 1 : function.line_end])) + "\n"


def task_findings(workspace: Workspace, index: ProjectIndex) -> list[Finding]:
    """Functions that the guard-clause task can flatten (fixed by the deterministic rewrite)."""
    found = []
    for function in index.functions:
        if function.is_test or function.lines > guard_clauses.MAX_INPUT_LINES:
            continue
        source = function_source(workspace, function)
        check = guard_clauses.check_input(source)
        if not check.supported:
            continue
        before = guard_clauses.code_nesting_depth(source)
        after = guard_clauses.code_nesting_depth(guard_clauses.to_guard_clauses(source) or "")
        found.append(
            Finding(
                id="",
                category=Category.REFACTORING,
                severity=Severity.LOW,
                source="static:task:guard_clauses",
                file=function.file,
                line_start=function.line_start,
                line_end=function.line_end,
                symbol=function.qualname,
                title="Nested conditional can be flattened with guard clauses",
                explanation=f"{function.qualname} nests if/else blocks where a branch always "
                "returns or raises; returning early would reduce the nesting"
                + (f" from {before} to {after}." if after is not None else "."),
                evidence="guard_clauses.check_input",
                recommendation="Replace Nested Conditional with Guard Clauses (Fowler).",
                fixable=True,
            )
        )
    return found


def scan(workspace: Workspace, index: ProjectIndex) -> tuple[list[Finding], list[str]]:
    """Every deterministic finding and any warnings (for example, ruff unavailable)."""
    warnings = []
    diagnostics, problem = run_ruff(workspace)
    if problem:
        warnings.append(problem)
    from refactor_ai.project import typecheck

    errors, problem = typecheck.run_mypy(workspace.root, typecheck.checked_files(index))
    if problem:
        warnings.append(problem)
    findings = [
        *ruff_findings(diagnostics, index),
        *typecheck.mypy_findings(errors, index),
        *rule_findings(workspace, index),
        *index_findings(index),
        *unused_findings(workspace, index),
        *clone_findings(workspace, index),
        *reimplemented_findings(workspace, index),
        *copied_table_findings(workspace, index),
        *repeated_literal_findings(workspace, index),
        *unrelated_jobs_findings(workspace, index),
        *task_findings(workspace, index),
    ]
    return findings, warnings
