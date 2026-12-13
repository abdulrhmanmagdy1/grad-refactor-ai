"""Lookup tables written twice: a module-level (or class-level) dict, list, tuple or set
constant of one module whose entries another module writes out again instead of importing
it, so a change to one copy (a new stage, a changed rate) does not reach the other.

A table is an upper-case name assigned a display (`{...}`, `[...]`, `(...)`), optionally
wrapped in `frozenset`, `set`, `tuple`, `list`, `dict`, `OrderedDict` or
`MappingProxyType`, or `dict(key=value, ...)`. A copy is such a constant of another module,
or a display of the same shape written inside a function. Entries are compared as values:
numbers by value (`0.1` and `Decimal("0.10")`), names by their dotted text (`Priority.HIGH`),
and a number wrapped in a one-argument call (`timedelta(hours=4)`) equals the bare number
(`4`) when all such entries of the table share the call and keyword (a unit). A tuple of two
or more numbers (`(2.0, 8.0)`) equals a record built by a call (`ProductClass("pharma", 2.0,
8.0, 15)`) whose positional arguments hold those numbers in a row: a copy of some of the
record's fields. A dict entry counts when its key and value are equal, an item of a list,
tuple or set when it is in both.

A copy is reported when it shares at least 3 entries with the table, these are at least 70%
of the smaller table and at least half of the larger, the copying module imports the
table's module or sits in its package, and it does not use the table's name. Of two
constants that match, the owner is the one in the module the other imports, else the larger
table, else the public name, else the module more modules import; a copy of a copy is
reported against the first owner.

Left out: test files; tables in the same module; enum members; dunder names (`__all__`);
tables with `**` unpacking or computed keys; tables whose shared entries are all common
values (booleans, None, whole numbers from -10 to 10, empty or one-character strings,
dunder names) and
tables of plain words that many programs share (HTTP methods, weekday and month names); and
for lists, tuples and sets, which agree by coincidence far more often than lookup tables,
also groups of names (`(ast.For, ast.While)` for isinstance), the attribute names of one
project class (the columns to export and the fields to sort by are each picked from the
class), items shared with less than 70% of the larger list (a selection) and items of a
module that the copying module does not import.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal

from refactor_ai.project.reimplemented import Module, _dotted, _number

MIN_SHARED = 3
SMALLER_SHARE = 0.7
LARGER_SHARE = 0.5
LARGER_SHARE_OF_ITEMS = 0.7  # lists, tuples and sets must be nearly the same
_CONSTANT_NAME = re.compile(r"^_?[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$")
_WRAPPERS = frozenset(
    {
        "frozenset", "set", "tuple", "list", "dict", "OrderedDict", "collections.OrderedDict",
        "MappingProxyType", "types.MappingProxyType",
    }
)  # fmt: skip
_ENUM_BASES = ("Enum", "Flag", "Choices")
# Words that many programs list in the same way: they are not one module's rule.
_COMMON_WORDS = frozenset(
    {
        "get", "post", "put", "patch", "delete", "head", "options", "trace", "connect",
        "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
        "mon", "tue", "wed", "thu", "fri", "sat", "sun", "january", "february", "march",
        "april", "may", "june", "july", "august", "september", "october", "november",
        "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "oct", "nov",
        "dec", "true", "false", "yes", "no", "on", "off", "none", "null",
    }
)  # fmt: skip

Value = tuple  # a canonical, hashable form of an entry's key or value


@dataclass(frozen=True)
class Table:
    """A dict, list, tuple or set display in a module."""

    file: str
    module: str
    name: str  # STAGE_PROBABILITY, Policy.RATES, or the function that builds it
    line_start: int
    line_end: int
    constant: bool  # a module-level or class-level constant (else built in a function)
    mapping: bool  # a dict (else a list, tuple or set)
    entries: tuple[tuple[Value, Value], ...]  # (key, value); items have the key ()


@dataclass(frozen=True)
class CopiedTable:
    copy: Table
    owner: Table
    shared: int
    unit: str | None  # the call that wraps the owner's numbers, when the copy drops it


def _canonical(node: ast.expr) -> Value:
    number = _number(node)
    if number is not None:
        return ("num", number)
    if isinstance(node, ast.Constant):
        return ("const", repr(node.value))
    dotted = _dotted(node)
    if dotted:
        return ("ref", dotted)
    if isinstance(node, ast.Call) and len(node.args) + len(node.keywords) == 1:
        keyword = node.keywords[0].arg if node.keywords else ""
        argument = node.args[0] if node.args else node.keywords[0].value
        number = _number(argument)
        if number is not None and keyword is not None and _dotted(node.func):
            return ("unit", f"{_dotted(node.func)}({keyword + '=' if keyword else ''})", number)
    if isinstance(node, (ast.Tuple, ast.List)):
        return ("seq", tuple(_canonical(item) for item in node.elts))
    if isinstance(node, ast.Call) and len(node.args) >= 2 and _dotted(node.func):
        if not any(isinstance(a, ast.Starred) for a in node.args):
            return (
                "record",
                _dotted(node.func),
                tuple(_canonical(a) for a in node.args),
                ast.dump(node, include_attributes=False),
            )
    return ("expr", ast.dump(node, include_attributes=False))


def _display(node: ast.expr | None) -> ast.expr | None:
    """The dict, list, tuple or set display a constant is assigned, unwrapped."""
    if isinstance(node, ast.Call) and _dotted(node.func) in _WRAPPERS:
        if len(node.args) == 1 and not node.keywords:
            node = node.args[0]
        elif not node.args and node.keywords and _dotted(node.func).endswith("dict"):
            if any(k.arg is None for k in node.keywords):
                return None
            keys: list[ast.expr | None] = [ast.Constant(k.arg) for k in node.keywords]
            return ast.Dict(keys=keys, values=[k.value for k in node.keywords])
        else:
            return None
    if isinstance(node, (ast.Dict, ast.List, ast.Tuple, ast.Set)):
        return node
    return None


def _entries(display: ast.expr) -> tuple[tuple[Value, Value], ...] | None:
    if isinstance(display, ast.Dict):
        if any(key is None for key in display.keys):
            return None  # `**other` unpacking
        keys = [_canonical(key) for key in display.keys if key is not None]
        if len(set(keys)) != len(keys) or any(k[0] == "expr" for k in keys):
            return None
        return tuple(zip(keys, (_canonical(v) for v in display.values), strict=True))
    elements = getattr(display, "elts", [])
    if any(isinstance(e, ast.Starred) for e in elements):
        return None
    return tuple(((), _canonical(e)) for e in elements)


def _table(
    module: Module, name: str, node: ast.AST, display: ast.expr, constant: bool
) -> Table | None:
    entries = _entries(display)
    if entries is None or len(entries) < MIN_SHARED:
        return None
    return Table(
        file=module.file,
        module=module.name,
        name=name,
        line_start=node.lineno,  # type: ignore[attr-defined]
        line_end=node.end_lineno or node.lineno,  # type: ignore[attr-defined]
        constant=constant,
        mapping=isinstance(display, ast.Dict),
        entries=entries,
    )


def _assigned(statement: ast.stmt) -> tuple[str, ast.expr | None] | None:
    if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
        target = statement.targets[0]
        if isinstance(target, ast.Name):
            return target.id, statement.value
    if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
        return statement.target.id, statement.value
    return None


def _constant_tables(module: Module) -> Iterator[Table]:
    scopes: list[tuple[str, list[ast.stmt]]] = [("", module.tree.body)]
    for node in module.tree.body:
        if isinstance(node, ast.ClassDef):
            if any(_dotted(base).endswith(_ENUM_BASES) for base in node.bases):
                continue
            scopes.append((f"{node.name}.", node.body))
    for prefix, body in scopes:
        for statement in body:
            assigned = _assigned(statement)
            if assigned is None or not _CONSTANT_NAME.match(assigned[0]):
                continue
            display = _display(assigned[1])
            if display is not None:
                table = _table(module, prefix + assigned[0], statement, display, True)
                if table is not None:
                    yield table


def _function_tables(module: Module) -> Iterator[Table]:
    """Displays written inside functions (the outermost ones), named by the function."""

    def visit(node: ast.AST, prefix: str, function: str | None) -> Iterator[Table]:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield from visit(child, f"{prefix}{child.name}.", f"{prefix}{child.name}")
            elif isinstance(child, ast.ClassDef):
                yield from visit(child, f"{prefix}{child.name}.", None)
            elif function is not None and _display(child) is child:
                assert isinstance(child, ast.expr)
                table = _table(module, function, child, child, False)
                if table is not None:
                    yield table
            else:
                yield from visit(child, prefix, function)

    yield from visit(module.tree, "", None)


# --- comparing tables ------------------------------------------------------------------------


def _equal(owner: Value, copy: Value) -> str | None:
    """ "" when equal, the unit when the copy is the owner's number without its call, else
    None."""
    if owner == copy:
        return ""
    if owner[0] == "unit" and copy[0] == "num" and owner[2] == copy[1]:
        return owner[1]
    if owner[0] == "record" and copy[0] == "seq" and len(copy[1]) >= 2:
        fields, part = owner[2], copy[1]
        if all(item[0] == "num" for item in part) and any(
            fields[i : i + len(part)] == part for i in range(len(fields) - len(part) + 1)
        ):
            return ""
    return None


def _shared(owner: Table, copy: Table) -> tuple[int, str | None, list[Value]]:
    """How many entries the copy shares with the owner, the unit it drops (if any) and the
    shared values."""
    if owner.mapping != copy.mapping:
        return 0, None, []
    shared: list[Value] = []
    units: Counter[str] = Counter()
    if owner.mapping:
        values = dict(owner.entries)
        for key, value in copy.entries:
            if key in values:
                unit = _equal(values[key], value)
                if unit is not None:
                    shared += [key, value]
                    units[unit] += 1
    else:
        items = [value for _, value in owner.entries]
        for _, value in dict.fromkeys(copy.entries):
            for item in items:
                unit = _equal(item, value)
                if unit is not None:
                    shared.append(value)
                    units[unit] += 1
                    break
    dropped = [unit for unit in units if unit]
    if len(dropped) > 1:
        return 0, None, []  # numbers taken from several calls are not one table copied
    return sum(units.values()), (dropped[0] if dropped else None), shared


def _common(value: Value) -> bool:
    kind = value[0]
    if kind == "num":
        number: Decimal = value[1]
        return number == number.to_integral_value() and abs(number) <= 10
    if kind == "const":
        text = value[1]
        if text in ("None", "True", "False", "Ellipsis"):
            return True
        plain = text.strip("'\"").lower()
        dunder = plain.startswith("__") and plain.endswith("__")
        return len(plain) <= 1 or plain in _COMMON_WORDS or dunder
    if kind == "seq":
        return all(_common(item) for item in value[1])
    return False


def _enough(shared: int, first: Table, second: Table) -> bool:
    small, large = sorted((len(first.entries), len(second.entries)))
    return shared >= max(MIN_SHARED, SMALLER_SHARE * small, LARGER_SHARE * large)


def _uses(module: Module, name: str) -> bool:
    """Whether a module refers to a name (imported, read, or as an attribute)."""
    last = name.rsplit(".", 1)[-1]
    for node in ast.walk(module.tree):
        if isinstance(node, ast.Name) and node.id == last:
            return True
        if isinstance(node, ast.Attribute) and node.attr == last:
            return True
        if isinstance(node, ast.alias) and (node.name == last or node.asname == last):
            return True
    return False


def _class_fields(modules: list[Module]) -> list[frozenset[str]]:
    """The attribute names of each project class: annotated fields and `self.x` assignments."""
    found = []
    for module in modules:
        for node in ast.walk(module.tree):
            if not isinstance(node, ast.ClassDef):
                continue
            names = {
                item.target.id
                for item in node.body
                if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)
            }
            for item in ast.walk(node):
                if (
                    isinstance(item, ast.Attribute)
                    and isinstance(item.ctx, ast.Store)
                    and isinstance(item.value, ast.Name)
                    and item.value.id == "self"
                ):
                    names.add(item.attr)
            if len(names) >= MIN_SHARED:
                found.append(frozenset(names))
    return found


def _field_names(values: list[Value], classes: list[frozenset[str]]) -> bool:
    """Whether the items are names of one class's attributes: lists of a class's fields are
    picked for each use (columns to export, fields to sort by) and naturally overlap."""
    texts = set()
    for value in values:
        if value[0] != "const" or value[1][:1] not in ("'", '"'):
            return False
        texts.add(value[1][1:-1])
    return any(texts <= fields for fields in classes)


def _package(module: str) -> str:
    return module.rpartition(".")[0]


def _related(copier: Module, owner: str) -> bool:
    """Whether the copying module imports the owner's module or sits in its package: two
    unrelated parts of a project may well keep tables that agree today and part tomorrow."""
    return owner in copier.imports or (
        bool(_package(owner)) and _package(owner) == _package(copier.name)
    )


def _loose_items(
    values: list[Value], classes: list[frozenset[str]], copier: Module, owner: Table
) -> bool:
    """Whether shared list, tuple or set items say too little to call one a copy: groups of
    names (`(ast.For, ast.While)`, `(int, float)`: types tested with isinstance), a class's
    attribute names, or items of a module that the copying module does not import (two
    lists of words, operators or suffixes agree by coincidence far more often than two
    lookup tables do)."""
    if all(value[0] == "ref" for value in values) or _field_names(values, classes):
        return True
    if len(values) < LARGER_SHARE_OF_ITEMS * len(owner.entries):
        return True  # a few items picked from a longer list: a selection, not a copy
    return owner.module not in copier.imports


def find_copies(modules: list[Module]) -> list[CopiedTable]:
    """Tables of one module written out again in another module."""
    by_name = {module.name: module for module in modules}
    constants = [t for module in modules for t in _constant_tables(module)]
    named = Counter((t.module, t.name) for t in constants)
    constants = [t for t in constants if named[(t.module, t.name)] == 1]
    built = [t for module in modules for t in _function_tables(module)]
    fan_in = Counter(name for module in modules for name in module.imports)
    classes = _class_fields(modules)

    def owner_first(a: Table, b: Table) -> bool:
        """Whether `a` is the owner of the pair (a, b)."""
        a_imported = a.module in by_name[b.module].imports
        b_imported = b.module in by_name[a.module].imports
        if a_imported != b_imported:
            return a_imported
        if len(a.entries) != len(b.entries):
            return len(a.entries) > len(b.entries)
        a_public = not a.name.rsplit(".", 1)[-1].startswith("_")
        b_public = not b.name.rsplit(".", 1)[-1].startswith("_")
        if a_public != b_public:
            return a_public
        if fan_in[a.module] != fan_in[b.module]:
            return fan_in[a.module] > fan_in[b.module]
        return (a.file, a.line_start) < (b.file, b.line_start)

    best: dict[Table, CopiedTable] = {}
    for copy in [*constants, *built]:
        for owner in constants:
            if owner.module == copy.module:
                continue
            if copy.constant and not owner_first(owner, copy):
                continue
            count, unit, values = _shared(owner, copy)
            if not _enough(count, owner, copy) or all(_common(v) for v in values):
                continue
            if not _related(by_name[copy.module], owner.module):
                continue
            if not owner.mapping and _loose_items(values, classes, by_name[copy.module], owner):
                continue
            if _uses(by_name[copy.module], owner.name):
                continue
            found = CopiedTable(copy, owner, count, unit)
            current = best.get(copy)
            if current is None or count > current.shared:
                best[copy] = found
    # A copy of a copy is reported against the first owner, when it matches that one too.
    for copy, found in list(best.items()):
        owner, seen = found.owner, {copy}
        while owner in best and owner not in seen:
            seen.add(owner)
            owner = best[owner].owner
        if owner is not found.owner and owner.module != copy.module:
            count, unit, _ = _shared(owner, copy)
            if _enough(count, owner, copy):
                best[copy] = CopiedTable(copy, owner, count, unit)
    return sorted(best.values(), key=lambda c: (c.copy.file, c.copy.line_start))
