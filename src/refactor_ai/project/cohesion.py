"""Modules doing several unrelated jobs: a "utils" or "helpers" module whose functions have
nothing to do with each other and that the rest of the project imports one piece at a time.

A module's top-level definitions are linked when one uses another (a call, a constant, a
class in an annotation), directly or through others; each group of linked definitions that
holds a top-level function and no class is one job (`money` with `CENT`, `zone_for_country`
with `ZONES`, `export_orders_csv` with `CSV_FIELDS`). A module is reported when it has three
or more such jobs and other modules of the project import them separately: at least three
jobs are imported, and no importing module uses more than half of them. Such a module grows
with every unrelated helper someone needs, its importers depend on all of it, and each job
belongs next to the code that uses it.

Left out: test files, package `__init__` modules (they re-export), modules with a class
(a model or service module groups its classes by layer, which is a choice, not a grab bag),
and jobs that no other module imports.
"""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from dataclasses import dataclass

from refactor_ai.project.reimplemented import Module

MIN_JOBS = 3
_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
# Words that say what a function does, not what it is about.
_VERBS = frozenset(
    {"get", "set", "has", "make", "build", "create", "check", "find", "load", "read", "write",
     "parse", "format", "to", "from", "for", "and", "the", "all", "new", "with", "into"}
)  # fmt: skip


@dataclass(frozen=True)
class Job:
    names: tuple[str, ...]  # the functions, then the constants they use
    functions: tuple[str, ...]
    line_start: int
    line_end: int
    types: tuple[str, ...] = ()  # the names in its functions' annotations


@dataclass(frozen=True)
class GrabBag:
    """A module whose functions form unrelated groups that other modules import apart."""

    file: str
    module: str
    jobs: tuple[Job, ...]
    users: tuple[tuple[str, tuple[str, ...]], ...]  # (importing module, names it uses)


def _top_level(tree: ast.Module) -> dict[str, ast.stmt]:
    """The module's own names: functions, classes and assigned names, with their statement."""
    found: dict[str, ast.stmt] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            found[node.name] = node
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                for name in ast.walk(target):
                    if isinstance(name, ast.Name) and not name.id.startswith("__"):
                        found.setdefault(name.id, node)
    return found


def _jobs(tree: ast.Module) -> list[Job] | None:
    """The groups of linked definitions that hold a function; None when the module defines a
    class."""
    defined = _top_level(tree)
    if any(isinstance(node, ast.ClassDef) for node in defined.values()):
        return None
    parent = {name: name for name in defined}

    def root(name: str) -> str:
        while parent[name] != name:
            parent[name] = parent[parent[name]]
            name = parent[name]
        return name

    for name, node in defined.items():
        for child in ast.walk(node):
            if isinstance(child, ast.Name) and child.id in defined and child.id != name:
                parent[root(child.id)] = root(name)
    groups: dict[str, list[str]] = defaultdict(list)
    for name in defined:
        groups[root(name)].append(name)
    jobs = []
    for names in groups.values():
        functions = [
            n for n in names if isinstance(defined[n], (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        if not functions:
            continue
        nodes = [defined[n] for n in names]
        ordered = sorted(names, key=lambda n: (n not in functions, defined[n].lineno))
        jobs.append(
            Job(
                names=tuple(ordered),
                functions=tuple(sorted(functions, key=lambda n: defined[n].lineno)),
                line_start=min(n.lineno for n in nodes),
                line_end=max(n.end_lineno or n.lineno for n in nodes),
                types=tuple(sorted({t for n in functions for t in _annotation_types(defined[n])})),
            )
        )
    return sorted(jobs, key=lambda job: defined[job.functions[0]].lineno)


def _annotation_types(function: ast.stmt) -> set[str]:
    """The class names in a function's annotations."""
    assert isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
    arguments = function.args
    annotations = [
        a.annotation
        for a in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]
        if a.annotation is not None
    ]
    if function.returns is not None:
        annotations.append(function.returns)
    found = set()
    for annotation in annotations:
        for child in ast.walk(annotation):
            name = child.id if isinstance(child, ast.Name) else getattr(child, "attr", None)
            if isinstance(child, ast.Constant) and isinstance(child.value, str):
                name = child.value.split("[")[0].split(".")[-1]  # a quoted annotation
            if name:
                found.add(name)
    return found


def _resolve(module: Module, level: int, target: str | None) -> str:
    package = module.name.split(".")
    if not module.file.endswith("__init__.py"):
        package = package[:-1]
    if level > 1:
        package = package[: max(len(package) - (level - 1), 0)]
    base = ".".join(package)
    if target:
        return f"{base}.{target}" if base else target
    return base


def _used_names(importer: Module, target: Module) -> set[str]:
    """The names of `target` that `importer` uses: imported by name, or read as attributes
    of the imported module."""
    used: set[str] = set()
    aliases: set[str] = set()  # local names bound to the target module itself
    parent, _, last = target.name.rpartition(".")
    for node in ast.walk(importer.tree):
        if isinstance(node, ast.ImportFrom):
            source = _resolve(importer, node.level, node.module) if node.level else node.module
            for alias in node.names:
                if source == target.name:
                    used.add(alias.name)
                elif source == parent and alias.name == last:
                    aliases.add(alias.asname or alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == target.name:
                    aliases.add(alias.asname or alias.name)
    if aliases:
        for node in ast.walk(importer.tree):
            if isinstance(node, ast.Attribute):
                owner = ast.unparse(node.value)
                if owner in aliases:
                    used.add(node.attr)
    return used


def _name_words(names: tuple[str, ...]) -> set[str]:
    found = {w.lower() for name in names for w in _WORD.findall(name) if len(w) >= 3}
    return {w[:-1] if w.endswith("s") and len(w) > 3 else w for w in found} - _VERBS


def _themes(jobs: set[Job], module: str, classes: set[str]) -> int:
    """How many of the jobs share no theme with the others: no word of their names or of the
    project classes they take and return with another job, nor with the module's own name
    (`is_core_schema` and `is_list_like_schema` share one, as do functions that all take the
    project's `Type`; `zone_for_country` and `confirmation_email` do not). Library types such
    as `Decimal` or `Path` are values, not themes."""
    words = {
        job: _name_words((*job.names, *(t for t in job.types if t in classes))) for job in jobs
    }
    named = _name_words((module.rsplit(".", 1)[-1],))
    return sum(
        1
        for job in jobs
        if not words[job] & named
        and not any(words[job] & words[other] for other in jobs if other != job)
    )


def find_grab_bags(modules: list[Module]) -> list[GrabBag]:
    """Modules of unrelated function groups that other modules import separately."""
    classes = {
        node.name
        for module in modules
        for node in ast.walk(module.tree)
        if isinstance(node, ast.ClassDef)
    }
    found = []
    for module in modules:
        if module.file.endswith("__init__.py"):
            continue
        jobs = _jobs(module.tree)
        if jobs is None or len(jobs) < MIN_JOBS:
            continue
        job_of = {name: job for job in jobs for name in job.names}
        users = []
        imported: set[Job] = set()
        widest = 0
        for other in modules:
            if other is module or module.name not in other.imports:
                continue
            names = sorted(n for n in _used_names(other, module) if n in job_of)
            if not names:
                continue
            used_jobs = {job_of[n] for n in names}
            imported |= used_jobs
            widest = max(widest, len(used_jobs))
            users.append((other.name, tuple(names)))
        if (
            len(imported) < MIN_JOBS
            or widest * 2 >= len(jobs)
            or _themes(imported, module.name, classes) < MIN_JOBS
        ):
            continue
        found.append(
            GrabBag(
                file=module.file,
                module=module.name,
                jobs=tuple(job for job in jobs if job in imported),
                users=tuple(sorted(users)),
            )
        )
    return found
