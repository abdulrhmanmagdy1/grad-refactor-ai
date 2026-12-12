"""Magic numbers written again and again: a distinctive number written as a bare literal in
two or more functions, of one module or of several, with no named constant for it anywhere in
the project. Each copy has to be found and changed when the rule changes (a tax rate, an
opening hour, a free-shipping threshold), and a copy that is missed keeps the old value.

A literal is a number (`1.8`, `-0.5`) or a number written as `Decimal("75.00")`, also as an
argument of a call such as `time(22, 0)`. Copies in two or more function bodies make a
finding; parameter defaults and class attribute defaults (a dataclass field) with the value
are listed with them but do not count (the same default repeated for one parameter is how an
argument is passed on). Test files take no part.

Precision matters more than recall, so a lot is left out:

- common numbers (0, 1, 2, 10, 60, 100, 365, powers of two, ...) and whole numbers from -10
  to 10, as `reimplemented` defines them, and 360 (degrees): counts and units, not rules;
- a value that an upper-case constant of the project already holds (its copies are
  `reimplemented` literals, or a coincidence), and a value written in one function body only;
- literals that are positions, shapes or flags rather than rules: indexes and slices
  (`row[3]`), the items of a list, tuple, set or dict display (a table), format specs,
  widths, sizes and counts given to calls such as `range`, `ljust`, `sleep` or `round`'s
  digits, file modes and bit masks, coordinates (a call with two or more distinctive number
  arguments), HTTP status codes in code about a response, a status or an error, and values
  assigned to upper-case names (a constant being set);
- copies that do not look like one rule: the places are kept only when they use the value in
  the same way (the same operator, comparison, call argument, keyword or parameter name) or
  share a meaningful word of context (`crates * 1.8` and `entry.crates * 1.8`).

Values whose places are the same lines are reported together (`51 <= prefix <= 55`).
"""

from __future__ import annotations

import ast
import builtins
import re
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal

from refactor_ai.project.reimplemented import (
    Module,
    _distinctive,
    _dotted,
    _number,
    _spells,
    words,
)

_CONSTANT_NAME = re.compile(r"^_?[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$")
_UNIT_NUMBERS = frozenset({Decimal(360)})  # degrees in a turn
# Calls whose number arguments are positions, sizes, precisions, counts or modes.
_SHAPE_CALLS = frozenset(
    {
        "range", "ljust", "rjust", "center", "zfill", "expandtabs", "wrap", "fill",
        "shorten", "indent", "split", "rsplit", "splitlines", "read", "readline", "recv",
        "seek", "truncate", "sleep", "exit", "_exit", "isclose", "quantize", "getrandbits",
        "token_bytes", "token_hex", "token_urlsafe", "randbytes", "urandom", "pack",
        "unpack", "to_bytes", "from_bytes", "chr", "hex", "oct", "bin", "open", "chmod",
        "fchmod", "lchmod", "mkdir", "makedirs", "umask",
    }
)  # fmt: skip
# Calls whose first argument is a value and whose other arguments are digits or a base.
_VALUE_FIRST_CALLS = frozenset({"round", "int", "format"})
_FLAG_NAMES = frozenset({"mode", "flags", "mask", "umask", "perm", "perms", "permissions"})
# A whole number in code about a code or a status is one value of an enumeration.
_CODE_WORDS = frozenset({"code", "status", "errno"})
_BITWISE = (ast.BitAnd, ast.BitOr, ast.BitXor, ast.LShift, ast.RShift, ast.Invert)
# HTTP status codes name themselves in code about a response, a status or an error.
_HTTP_RANGE = (Decimal(100), Decimal(599))
_HTTP_WORDS = frozenset({"status", "code", "response", "error", "http", "api", "abort"})
_TOKEN = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
_BUILTIN_WORDS = frozenset(w for name in dir(builtins) for w in words(name))


@dataclass(frozen=True)
class Place:
    """One copy of the literal."""

    file: str
    module: str
    symbol: str  # the function (qualname) or class that holds it
    line: int
    end_line: int
    text: str  # the statement that holds it, shortened
    function: bool  # in a function body, not a parameter or class attribute default


@dataclass(frozen=True)
class Repeated:
    """Distinctive literals written in two or more functions."""

    literals: tuple[str, ...]  # as written at the first place, one per value
    places: tuple[Place, ...]

    @property
    def functions(self) -> list[Place]:
        """The first copy in each function that holds one, in order."""
        first: dict[tuple[str, str], Place] = {}
        for place in self.places:
            if place.function:
                first.setdefault((place.file, place.symbol), place)
        return list(first.values())

    @property
    def files(self) -> list[str]:
        return list(dict.fromkeys(p.file for p in self.places))


@dataclass(frozen=True)
class _Use:
    value: Decimal
    literal: str
    place: Place
    role: tuple | None  # how the value is used; None when that says nothing
    words: frozenset[str]

    @property
    def holder(self) -> tuple[str, str]:
        return self.place.file, self.place.symbol


def _context(node: ast.AST) -> set[str]:
    """The meaningful words of the identifiers in a statement (builtins left out)."""
    return words(" ".join(_identifiers(node))) - _BUILTIN_WORDS


def _tokens(*names: str) -> set[str]:
    """The lower-case words of identifiers, as written."""
    return {token.lower() for name in names for token in _TOKEN.findall(name)}


def _identifiers(node: ast.AST) -> Iterator[str]:
    for child in ast.walk(node):
        if isinstance(child, ast.Name):
            yield child.id
        elif isinstance(child, ast.Attribute):
            yield child.attr
        elif isinstance(child, ast.keyword) and child.arg:
            yield child.arg
        elif isinstance(child, ast.arg):
            yield child.arg


def _short(node: ast.AST, limit: int = 90) -> str:
    text = " ".join(ast.unparse(node).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _call_name(call: ast.Call) -> str:
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return _dotted(call.func)


def _ordinary(value: Decimal) -> bool:
    return not _distinctive(value) or value in _UNIT_NUMBERS


class _Collector:
    """The distinctive literal numbers of one module, with where and how each is used."""

    def __init__(self, module: Module) -> None:
        self.module = module
        self.uses: list[_Use] = []
        self.constants: set[Decimal] = set()

    def run(self) -> None:
        for node in self.module.tree.body:
            self._top(node, None)

    def _top(self, node: ast.stmt, cls: ast.ClassDef | None) -> None:
        """A module-level or class-level statement."""
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            self._function(node, f"{cls.name}." if cls else "")
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                self._top(item, node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [t.id for t in targets if isinstance(t, ast.Name)]
            if names and all(_CONSTANT_NAME.match(name) for name in names):
                self.constants.update(
                    value
                    for child in ast.walk(node.value)
                    if isinstance(child, ast.expr) and (value := _number(child)) is not None
                )
            elif cls is not None and len(names) == 1 and not _enum(cls):
                # A class attribute default: named, but a copy of the value all the same.
                self._expression(node.value, node, cls.name, False, ("attribute", names[0]))

    def _function(self, node: ast.FunctionDef | ast.AsyncFunctionDef, prefix: str) -> None:
        qualname = f"{prefix}{node.name}"
        positional = [*node.args.posonlyargs, *node.args.args]
        with_default = positional[len(positional) - len(node.args.defaults) :]
        defaults = list(zip(with_default, node.args.defaults, strict=True))
        defaults += [
            (arg, default)
            for arg, default in zip(node.args.kwonlyargs, node.args.kw_defaults, strict=True)
            if default is not None
        ]
        for arg, default in defaults:
            if arg.arg not in _FLAG_NAMES:
                text = f"{arg.arg}={ast.unparse(default)}"
                self._expression(default, arg, qualname, False, ("parameter", arg.arg), text)
        self._block(node.body, qualname)

    def _block(self, body: list[ast.stmt], qualname: str) -> None:
        local = f"{qualname}.<locals>."
        for statement in body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._function(statement, local)
            elif isinstance(statement, ast.ClassDef):
                for item in statement.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        self._function(item, f"{local}{statement.name}.")
            elif not _constant_assignment(statement):
                for head in _heads(statement):
                    self._expression(head, head, qualname, True)
                for block in _blocks(statement):
                    self._block(block, qualname)

    def _expression(
        self,
        root: ast.AST,
        context: ast.AST,
        symbol: str,
        function: bool,
        role: tuple | None = None,
        text: str | None = None,
    ) -> None:
        found = list(_literals(root))
        if not found:
            return
        context_words = frozenset(_context(context))
        if role is not None and role[0] in ("parameter", "attribute"):
            context_words |= words(role[1])
        tokens = _tokens(*_identifiers(context))
        if tokens & _FLAG_NAMES:
            return  # a file mode, flags or a mask
        about_http = bool((tokens | _tokens(symbol)) & _HTTP_WORDS)
        for value, node, used in found:
            whole = value == value.to_integral_value()
            if whole and (tokens & _CODE_WORDS or about_http and _within(value, _HTTP_RANGE)):
                continue
            place = Place(
                file=self.module.file,
                module=self.module.name,
                symbol=symbol,
                line=node.lineno,
                end_line=getattr(node, "end_lineno", None) or node.lineno,
                text=text or _short(context),
                function=function,
            )
            self.uses.append(_Use(value, _written(node), place, role or used, context_words))


def _written(node: ast.expr) -> str:
    """The literal as written: `1.8`, `-0.5`, or `75.00` for `Decimal("75.00")`."""
    if isinstance(node, ast.Call) and isinstance(node.args[0], ast.Constant):
        return str(node.args[0].value)
    return ast.unparse(node)


def _within(value: Decimal, bounds: tuple[Decimal, Decimal]) -> bool:
    return bounds[0] <= value <= bounds[1]


def _enum(cls: ast.ClassDef) -> bool:
    return any(_dotted(base).endswith(("Enum", "Flag", "Choices")) for base in cls.bases)


def _constant_assignment(statement: ast.stmt) -> bool:
    """`LIMIT = 30` or `module.LIMIT = 30` inside a function: a constant being set."""
    if isinstance(statement, ast.Assign):
        targets = statement.targets
    elif isinstance(statement, ast.AnnAssign):
        targets = [statement.target]
    else:
        return False
    names = [t.id if isinstance(t, ast.Name) else getattr(t, "attr", "") for t in targets]
    return all(_CONSTANT_NAME.match(name) for name in names)


def _heads(statement: ast.stmt) -> list[ast.AST]:
    """The parts of a statement outside its nested blocks (a test, an iterable, a value)."""
    if isinstance(statement, (ast.If, ast.While)):
        return [statement.test]
    if isinstance(statement, (ast.For, ast.AsyncFor)):
        return [statement.iter]
    if isinstance(statement, (ast.With, ast.AsyncWith)):
        return [item.context_expr for item in statement.items]
    if isinstance(statement, ast.Match):
        return [statement.subject]
    if isinstance(statement, (ast.Try, ast.TryStar, ast.Assert)):
        return []  # an assert checks an assumption; it is not a rule
    return [statement]


def _blocks(statement: ast.stmt) -> Iterator[list[ast.stmt]]:
    for name in ("body", "orelse", "finalbody"):
        block = getattr(statement, name, None)
        if block and isinstance(block, list) and isinstance(block[0], ast.stmt):
            yield block
    for handler in getattr(statement, "handlers", None) or []:
        yield handler.body
    for case in getattr(statement, "cases", None) or []:
        yield case.body


def _literals(root: ast.AST) -> Iterator[tuple[Decimal, ast.expr, tuple | None]]:
    """The distinctive literal numbers of an expression that may be rules, with the way each
    one is used."""
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(root):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent
    for node in ast.walk(root):
        if not isinstance(node, (ast.Constant, ast.UnaryOp, ast.Call)):
            continue
        value = _number(node)
        if value is None or _ordinary(value):
            continue
        parent = parents.get(node)
        if isinstance(parent, ast.UnaryOp) and isinstance(parent.op, ast.USub):
            continue  # counted as the negative number
        if isinstance(parent, ast.Call) and _dotted(parent.func) in ("Decimal", "decimal.Decimal"):
            continue  # counted as the Decimal
        if _shape(node, value, parents):
            continue
        yield value, node, _role(node, parent)


def _coordinates(call: ast.Call) -> bool:
    """A call given two or more distinctive numbers (`draw(16, 26)`): a position or a size,
    not one rule."""
    if _dotted(call.func) in ("Decimal", "decimal.Decimal"):
        return False
    holding = 0
    for argument in call.args:
        values = (_number(child) for child in ast.walk(argument) if isinstance(child, ast.expr))
        holding += any(v is not None and not _ordinary(v) for v in values)
    return holding >= 2


def _shape(node: ast.expr, value: Decimal, parents: dict[ast.AST, ast.AST]) -> bool:
    """Whether the literal is a position, a shape or a flag rather than a rule."""
    parent = parents.get(node)
    if isinstance(parent, (ast.Tuple, ast.List, ast.Set, ast.Dict)):
        return True  # an item of a table
    if isinstance(parent, ast.keyword) and parent.arg in _FLAG_NAMES:
        return True
    if isinstance(parent, ast.BinOp | ast.AugAssign) and isinstance(parent.op, _BITWISE):
        return True
    current: ast.AST = node
    while (up := parents.get(current)) is not None:
        if isinstance(up, ast.Dict) and current in up.values:
            key = up.keys[up.values.index(current)]
            if isinstance(key, ast.Constant) and _spells(str(key.value), value):
                return True  # {"p90": rank(0.9)}: the key names the value
        if isinstance(up, ast.Call) and current in up.args and _coordinates(up):
            return True
        if isinstance(up, ast.Subscript) and current is up.slice or isinstance(up, ast.Slice):
            return True
        if isinstance(up, ast.FormattedValue) and current is up.format_spec:
            return True
        if isinstance(up, ast.Call) and current is not up.func:
            name = _call_name(up)
            if name in _VALUE_FIRST_CALLS:
                if not up.args or current is not up.args[0]:
                    return True
            elif name in _SHAPE_CALLS:
                return True
        current = up
    return False


def _role(node: ast.expr, parent: ast.AST | None) -> tuple | None:
    """How the literal is used: by which operator, comparison, call argument or keyword."""
    if isinstance(parent, ast.BinOp | ast.AugAssign):
        return ("operator", type(parent.op).__name__)
    if isinstance(parent, ast.Compare):
        return ("comparison", type(parent.ops[0]).__name__)
    if isinstance(parent, ast.keyword) and parent.arg:
        return ("keyword", parent.arg)
    if isinstance(parent, ast.Call) and node in parent.args:
        return ("argument", _call_name(parent), parent.args.index(node))
    return None


def _related(a: _Use, b: _Use) -> bool:
    return (a.role is not None and a.role == b.role) or bool(a.words & b.words)


def _largest_cluster(group: list[_Use]) -> list[_Use]:
    """The uses linked to each other, directly or through others, that span the most
    functions."""
    unseen = list(group)
    best: list[_Use] = []
    while unseen:
        component, stack = [], [unseen.pop(0)]
        while stack:
            use = stack.pop()
            component.append(use)
            linked = [other for other in unseen if _related(use, other)]
            unseen = [other for other in unseen if other not in linked]
            stack.extend(linked)
        if _function_count(component) > _function_count(best):
            best = component
    return best


def _function_count(uses: list[_Use]) -> int:
    return len({use.holder for use in uses if use.place.function})


def _copies_of_one_class(uses: list[_Use]) -> bool:
    """Copies that belong to one class or one method rather than to one rule: every copy in
    a class of the same name in two or more files (a kept old version), or every copy in a
    method of the same name of different classes (overrides, each tuned for its class)."""
    symbols = [use.place.symbol for use in uses if use.place.function]
    if not all("." in symbol for symbol in symbols):
        return False
    classes = {symbol.rsplit(".", 1)[0] for symbol in symbols}
    methods = {symbol.rsplit(".", 1)[1] for symbol in symbols}
    one_class = len({s.split(".")[0] for s in symbols}) == 1
    return (one_class and len({use.place.file for use in uses}) > 1) or (
        len(methods) == 1 and len(classes) > 1
    )


def find_repeated(modules: list[Module]) -> list[Repeated]:
    """Distinctive literals written in two or more functions of the (non-test) modules."""
    uses: list[_Use] = []
    named: set[Decimal] = set()
    for module in modules:
        collector = _Collector(module)
        collector.run()
        uses.extend(collector.uses)
        named |= collector.constants
    by_value: dict[Decimal, list[_Use]] = defaultdict(list)
    for use in uses:
        if use.value not in named:
            by_value[use.value].append(use)
    by_places: dict[tuple, list[list[_Use]]] = defaultdict(list)
    for group in by_value.values():
        if _function_count(group) < 2:
            continue
        cluster = _largest_cluster(group)
        if _function_count(cluster) < 2 or _copies_of_one_class(cluster):
            continue
        cluster.sort(key=lambda use: (use.place.file, use.place.line, use.place.text))
        lines = tuple(dict.fromkeys((use.place.file, use.place.line) for use in cluster))
        by_places[lines].append(cluster)
    found = [
        Repeated(
            literals=tuple(cluster[0].literal for cluster in clusters),
            places=tuple(dict.fromkeys(use.place for use in clusters[0])),
        )
        for clusters in by_places.values()
    ]
    found.sort(key=lambda r: (r.places[0].file, r.places[0].line, r.literals))
    return found
