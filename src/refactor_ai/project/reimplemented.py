"""Business rules written twice: a constant or a short rule that one module owns, written out
again in another module instead of being imported or called, so the two copies can drift.

Three shapes are found, each between two modules of the project (test files take no part):

- A literal instead of a constant. Module A defines a public upper-case constant once, with
  a number (`PASS_PERCENT = 70`, `LATE_FEE = Decimal("2.50")`), and module B writes the same
  value as a literal in a comparison or a calculation (`score >= 70`). B must be tied to A:
  it imports A and the value is distinctive (not a whole number from -10 to 10), or it
  imports A or another module of A's package and the code around the literal (its
  statement, function and docstring) shares a word with the constant's name (`fee`, `pass`).
- A second constant for the same value. B imports A and defines its own constant with the
  distinctive value of A's constant (`GRACE = 14` next to `TRIAL_PERIOD = 14`), and the
  two names, or what the two constants are compared or combined with (`days`), share a
  word: two unrelated settings may well have the same value.
- An expression instead of a call. A function or method of A whose body is one `return`
  (after at most two guards that return a constant and three local assignments, which are
  inlined), such as `return self.expires >= day`, and an expression of B that computes the
  same value or its opposite. Expressions are compared as syntax trees in which the
  function's parameters (`self` included) stand for any value; A's constants may be written
  by name or by value; comparisons may be flipped (`day <= driver.expires`) or negated
  (`day > driver.expires`, `not a or not b` for `a and b`); the operands of `+`, `*`, `and`
  and `or` may be swapped; B's local variables that are assigned once are replaced by their
  value; and a call in A's rule to another short function may be written out as that
  function's body. B must import A or a module of A's package, and for a method the
  receiver in B must share a word with the method's class (`driver` or `trip.driver` for
  `Driver`) or be a name annotated with it.
- One setting under two names. Two modules of one package each define a public upper-case
  constant, the names share at least two words once units are left out (`CHANGES_CLOSE`
  and `CHANGES_CLOSE_HOURS`), and the values are equal once units are applied:
  `timedelta(hours=48)` equals 48 in a constant whose name says hours, a percent (`_PERCENT`,
  `_PCT`) equals its fraction (`15` and `0.15`). Neither module needs to import the other.
- One format under two patterns. Two modules of one package give the same regular
  expression to `re` (`re.compile(r"^(\\d{4})\\.(\\d{1,4})$")`): the format is parsed in two
  places. The pattern must be at least `MIN_PATTERN` characters and use at least two of
  `\\d \\w \\s ( [ { + * ? ^ $ |`, so a plain word or separator does not count.

Precision matters more than recall, so a lot is left out: common numbers (0, 1, 2, 10, 60,
365, powers of two, ...), values that two constants share, constants whose name spells
their value (`HTTP_404 = 404`), enum members and codes numbered in sequence (`TAG_A = 50`,
`TAG_B = 51`); rule expressions that compare with None, a bool or a common number
(`x is None`, `len(x) == 0`), that look one value up (`x.role == Role.ADMIN`,
`key in self.seen`, `a.owner == b.owner`) or that name no attribute, constant or function of
their own (`a + b`); names defined twice in the project (no single owner); copies inside a
function of the same name (an override), inside a function that already uses the owner, or
on another class's `self`.
"""

from __future__ import annotations

import ast
import itertools
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

# Numbers that mean nothing on their own: counts, units of time, percent and size bases.
COMMON_NUMBERS = frozenset(
    Decimal(n) for n in (0, 1, -1, 2, 10, 100, 1000, 60, 24, 7, 12, 365, 3600, 86400, 1024)
)
# A whole number this small is a count, not a rule, unless the code around it says so.
SMALL_WHOLE = 10
MAX_GUARDS = 2  # `if ...: return False` before a rule's `return`
MAX_LOCALS = 3  # local assignments before a rule's `return`, inlined into it
MAX_EXPANSION = 2  # nested short functions written out while matching
_CONSTANT_NAME = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$")
_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
# Words that say nothing about which rule the code applies.
_GENERIC_WORDS = frozenset(
    {
        "the", "and", "for", "with", "from", "into", "get", "set", "new", "old", "all",
        "value", "default", "max", "min", "maximum", "minimum", "limit", "count", "number",
        "num", "total", "size", "len", "length", "self", "cls", "data", "item", "result",
        "check", "make", "build", "compute", "calc", "calculate", "return", "none", "true",
        "false", "int", "float", "str", "list", "dict", "per", "not", "this", "that", "are",
        "has", "can", "use", "used", "base", "type", "name", "key", "index", "time", "end",
        "start", "first", "last", "line", "text", "error", "message", "args", "kwargs",
    }
)  # fmt: skip
_ENUM_BASES = ("Enum", "Flag", "Choices")
_PLAIN_DECORATORS = frozenset(
    {"property", "staticmethod", "classmethod", "cached_property", "functools.cached_property"}
)
_ARITHMETIC = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod)
_COMMUTATIVE = (ast.Add, ast.Mult, ast.BitAnd, ast.BitOr, ast.BitXor)
_FLIPPED: dict[type, type] = {
    ast.Lt: ast.Gt,
    ast.Gt: ast.Lt,
    ast.LtE: ast.GtE,
    ast.GtE: ast.LtE,
    ast.Eq: ast.Eq,
    ast.NotEq: ast.NotEq,
    ast.Is: ast.Is,
    ast.IsNot: ast.IsNot,
}
_OPPOSITE: dict[type, type] = {
    ast.Lt: ast.GtE,
    ast.GtE: ast.Lt,
    ast.Gt: ast.LtE,
    ast.LtE: ast.Gt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
}
# Expressions that are not values a rule computes.
_NOT_RULES = (
    ast.Lambda,
    ast.ListComp,
    ast.SetComp,
    ast.DictComp,
    ast.GeneratorExp,
    ast.NamedExpr,
    ast.Await,
    ast.Yield,
    ast.YieldFrom,
    ast.JoinedStr,
    ast.Starred,
)
_LOOKUPS = (ast.Eq, ast.NotEq, ast.Is, ast.IsNot, ast.In, ast.NotIn)
_BLOCKS = ("body", "orelse", "finalbody")


@dataclass(frozen=True)
class Module:
    """A project module as the detector sees it."""

    file: str
    name: str  # dotted name
    tree: ast.Module
    imports: frozenset[str]  # the project modules it imports


@dataclass(frozen=True)
class Copy:
    """A rule of `owner` (defined in `owner_file`) written out again at `file`:`line_start`."""

    kind: str  # "literal", "constant" (a second constant) or "function"
    owner: str  # PASS_PERCENT, Policy.LOAN_DAYS, Driver.can_drive, is_passing
    owner_file: str
    owner_module: str
    owner_line: int
    file: str
    module: str
    symbol: str | None  # the enclosing function in `file`; None at module level
    line_start: int
    line_end: int
    text: str  # the literal, constant or expression as written in `file`
    rule: str  # the owner's value or expression
    negated: bool = False  # the copy computes the opposite of the owner (`not owner(...)`)
    imports_owner: bool = False  # the copying module imports the owner's module
    span: tuple[int, int, int, int] = (0, 0, 0, 0)  # first line and column, last line and column


# --- words -----------------------------------------------------------------------------------


def _stem(word: str) -> str:
    for suffix in ("ing", "ed"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        word = word[:-1]
    if word.endswith("e") and len(word) > 3:
        word = word[:-1]
    return word


_GENERIC_STEMS = frozenset(_stem(word) for word in _GENERIC_WORDS)


def words(text: str) -> set[str]:
    """The meaningful words of identifiers and prose, stemmed: `LATE_FEES`, `lateFee` and
    "late fees" all give {"lat", "fee"}."""
    found = {_stem(w.lower()) for w in _WORD.findall(text) if len(w) >= 3 and not w.isdigit()}
    return found - _GENERIC_STEMS


def _identifiers(node: ast.AST) -> Iterator[str]:
    for child in ast.walk(node):
        if isinstance(child, ast.Name):
            yield child.id
        elif isinstance(child, ast.Attribute):
            yield child.attr
        elif isinstance(child, ast.keyword) and child.arg:
            yield child.arg


# --- values ----------------------------------------------------------------------------------


def _number(node: ast.AST) -> Decimal | None:
    """The value of a number literal, a negated one or `Decimal("2.50")`; None otherwise."""
    if isinstance(node, ast.Constant):
        value = node.value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        try:
            return Decimal(repr(value)).normalize()
        except InvalidOperation:
            return None  # inf and nan
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _number(node.operand)
        return -inner if inner is not None else None
    if (
        isinstance(node, ast.Call)
        and _dotted(node.func) in ("Decimal", "decimal.Decimal")
        and len(node.args) == 1
        and not node.keywords
    ):
        argument = node.args[0]
        if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
            try:
                return Decimal(argument.value).normalize()
            except InvalidOperation:
                return None
        return _number(argument)
    return None


def _whole(value: Decimal) -> bool:
    return value == value.to_integral_value()


def _common(value: Decimal) -> bool:
    if value in COMMON_NUMBERS:
        return True
    # Powers of two from 256 up are buffer and field sizes.
    return _whole(value) and value >= 256 and int(value) & int(value - 1) == 0


def _distinctive(value: Decimal) -> bool:
    """Not common and not a whole number from -10 to 10 (a count, not a rule)."""
    return not _common(value) and not (_whole(value) and abs(value) <= SMALL_WHOLE)


def _spells(name: str, value: Decimal) -> bool:
    """Whether the constant's name holds its own value (`HTTP_404_NOT_FOUND = 404`)."""
    digits = format(abs(value), "f").replace(".", "").strip("0")
    return bool(digits) and digits in name.replace("_", "")


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        inner = _dotted(node.value)
        return f"{inner}.{node.attr}" if inner else ""
    return ""


def _span(node: ast.AST) -> tuple[int, int, int, int]:
    line = getattr(node, "lineno", 0)
    return (
        line,
        getattr(node, "col_offset", 0),
        getattr(node, "end_lineno", None) or line,
        getattr(node, "end_col_offset", None) or 0,
    )


def _short(node: ast.AST, limit: int = 80) -> str:
    text = ast.unparse(node)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _copy(node: ast.expr) -> ast.expr:
    return ast.parse(ast.unparse(node), mode="eval").body


class _Substitute(ast.NodeTransformer):
    """Replace names by expressions, all at once (a replacement is not searched again)."""

    def __init__(self, values: Mapping[str, ast.expr]) -> None:
        self.values = values

    def visit_Name(self, node: ast.Name) -> ast.AST:
        value = self.values.get(node.id)
        return _copy(value) if value is not None else node


def _substitute(node: ast.expr, values: Mapping[str, ast.expr]) -> ast.expr:
    return _Substitute(values).visit(_copy(node))


# --- owners ----------------------------------------------------------------------------------


@dataclass
class _Constant:
    name: str  # Policy.LOAN_DAYS for a class constant
    value: Decimal
    node: ast.expr  # the value as written
    module: Module
    line: int


@dataclass
class _Function:
    """A short function or method: what it returns, in terms of its parameters."""

    qualname: str
    name: str
    cls: str | None
    module: Module
    line: int
    parameters: tuple[str, ...]  # in order, the receiver first for a method
    receiver: str | None  # `self` of a method
    expression: ast.expr


def _assigned(statement: ast.stmt) -> tuple[str, ast.expr] | None:
    if (
        isinstance(statement, ast.Assign)
        and len(statement.targets) == 1
        and isinstance(statement.targets[0], ast.Name)
    ):
        return statement.targets[0].id, statement.value
    if (
        isinstance(statement, ast.AnnAssign)
        and isinstance(statement.target, ast.Name)
        and statement.value is not None
    ):
        return statement.target.id, statement.value
    return None


def _definitions(module: Module) -> Iterator[tuple[str, ast.ClassDef | None, ast.stmt]]:
    """(name, class, node) of every module-level and class-level assignment and def."""
    for node in module.tree.body:
        yield from _named(node, None)
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                yield from _named(item, node)


def _named(
    node: ast.stmt, cls: ast.ClassDef | None
) -> Iterator[tuple[str, ast.ClassDef | None, ast.stmt]]:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        yield node.name, cls, node
    elif isinstance(node, ast.Assign):
        for target in node.targets:
            for name in ast.walk(target):
                if isinstance(name, ast.Name):
                    yield name.id, cls, node
    elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and isinstance(node.target, ast.Name):
        yield node.target.id, cls, node


def _enum(cls: ast.ClassDef) -> bool:
    return any(_dotted(base).endswith(_ENUM_BASES) for base in cls.bases)


def _constants(modules: list[Module]) -> list[_Constant]:
    """Public upper-case constants with an uncommon number value, defined once."""
    defined: Counter[str] = Counter()
    found: list[_Constant] = []
    for module in modules:
        for name, cls, node in _definitions(module):
            defined[name] += 1
            assigned = _assigned(node)
            if assigned is None or not _CONSTANT_NAME.match(name):
                continue
            if cls is not None and _enum(cls):
                continue  # enum members are labels, not rules
            value = _number(assigned[1])
            if value is None or _common(value) or _spells(name, value):
                continue
            qualname = f"{cls.name}.{name}" if cls else name
            found.append(_Constant(qualname, value, assigned[1], module, node.lineno))
    # Codes numbered in sequence (`MYPY_FILE = 50`, `FUNC_DEF = 51`) are tags, not rules.
    numbered = {(c.module.file, c.value) for c in found if _whole(c.value)}
    return [
        c
        for c in found
        if defined[c.name.split(".")[-1]] == 1
        and not (
            _whole(c.value)
            and (
                (c.module.file, c.value - 1) in numbered or (c.module.file, c.value + 1) in numbered
            )
        )
    ]


def _body(function: ast.FunctionDef) -> list[ast.stmt]:
    body = function.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    return body


def _guard(statement: ast.stmt) -> bool:
    """`if ...: return <constant>` with no else."""
    return (
        isinstance(statement, ast.If)
        and not statement.orelse
        and len(statement.body) == 1
        and isinstance(statement.body[0], ast.Return)
        and isinstance(statement.body[0].value, ast.Constant)
    )


def _returned(function: ast.FunctionDef) -> ast.expr | None:
    """What a short function returns, with its local assignments inlined, or None when the
    body is more than a few guards and assignments before one `return`."""
    body = _body(function)
    if not body or not isinstance(body[-1], ast.Return) or body[-1].value is None:
        return None
    values: dict[str, ast.expr] = {}
    guards = 0
    for statement in body[:-1]:
        assigned = _assigned(statement)
        if assigned is not None and assigned[0] not in values and len(values) < MAX_LOCALS:
            values[assigned[0]] = _substitute(assigned[1], values)
        elif _guard(statement) and guards < MAX_GUARDS:
            guards += 1
        else:
            return None
    return _substitute(body[-1].value, values)


def _functions(modules: list[Module]) -> dict[str, _Function]:
    """The short functions and methods of the project whose name is defined once, by name."""
    defined: Counter[str] = Counter()
    found: list[_Function] = []
    for module in modules:
        for name, cls, node in _definitions(module):
            defined[name] += 1
            if not isinstance(node, ast.FunctionDef) or name.startswith("__"):
                continue
            decorators = [ast.unparse(d) for d in node.decorator_list]
            if not all(d in _PLAIN_DECORATORS for d in decorators):
                continue  # registered somewhere, or wrapped into something else
            if node.args.vararg or node.args.kwarg:
                continue
            expression = _returned(node)
            if expression is None:
                continue
            arguments = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
            method = cls is not None and "staticmethod" not in decorators and bool(arguments)
            found.append(
                _Function(
                    qualname=f"{cls.name}.{name}" if cls else name,
                    name=name,
                    cls=cls.name if cls else None,
                    module=module,
                    line=node.lineno,
                    parameters=tuple(a.arg for a in arguments),
                    receiver=arguments[0].arg if method else None,
                    expression=expression,
                )
            )
    return {f.name: f for f in found if defined[f.name] == 1}


def _weight(node: ast.AST, parameters: Iterable[str]) -> int:
    """What an expression names of its own: attributes, other names (constants, functions)
    and distinctive numbers count; parameters and common numbers do not."""
    parameters = set(parameters)
    weight = 0
    for child in ast.walk(node):
        if isinstance(child, ast.Attribute) and not child.attr.startswith("__"):
            weight += 1
        elif isinstance(child, ast.Name) and child.id not in parameters:
            weight += 1
        elif isinstance(child, ast.Constant):
            value = _number(child)
            if value is not None and not _common(value):
                weight += 1
    return weight


def _trivial_side(node: ast.expr) -> bool:
    """None, a bool, a common number, or an empty text or collection."""
    if isinstance(node, (ast.Constant, ast.UnaryOp)):
        value = _number(node)
        if value is not None:
            return _common(value)
        if isinstance(node, ast.Constant):
            return node.value in (None, "", b"") or isinstance(node.value, bool)
    return isinstance(node, (ast.Tuple, ast.List, ast.Set, ast.Dict)) and not any(
        ast.iter_child_nodes(node)
    )


def _fixed(node: ast.expr, parameters: Iterable[str]) -> bool:
    """A value that does not depend on the parameters: a literal, a constant, an enum member
    or a collection of them."""
    return not any(
        isinstance(child, ast.Call) or (isinstance(child, ast.Name) and child.id in parameters)
        for child in ast.walk(node)
    )


def _read(node: ast.expr) -> bool:
    """A name, a literal, or an attribute or item read from one, with nothing computed."""
    while isinstance(node, (ast.Attribute, ast.Subscript)):
        if isinstance(node, ast.Subscript) and not _read(node.slice):
            return False
        node = node.value
    return isinstance(node, (ast.Name, ast.Constant))


def _substantial(node: ast.expr, parameters: Iterable[str]) -> bool:
    """Whether an expression is a rule worth its own name, not an everyday test."""
    while isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        node = node.operand
    if any(isinstance(child, _NOT_RULES) for child in ast.walk(node)):
        return False
    if isinstance(node, ast.Compare):
        sides = [node.left, *node.comparators]
        if any(_trivial_side(side) for side in sides):
            return False
        bare = all(isinstance(side, ast.Name) and side.id in parameters for side in sides)
        if len(node.ops) == 1 and isinstance(node.ops[0], _LOOKUPS):
            # `x.status is Status.DONE`, `key in self.seen`, `a.owner == b.owner`: looking a
            # value up or comparing two stored values is not a rule of its own.
            if any(_fixed(side, parameters) for side in sides) or all(map(_read, sides)):
                return False
        return not bare and _weight(node, parameters) >= 1
    if isinstance(node, ast.BoolOp):
        parts = sum(_substantial(value, parameters) for value in node.values)
        return parts >= 1 and _weight(node, parameters) >= 2
    if isinstance(node, ast.BinOp) and isinstance(node.op, _ARITHMETIC):
        return _weight(node, parameters) >= 2
    return False


# --- matching --------------------------------------------------------------------------------


@dataclass
class _Binding:
    """What each parameter of the rule stands for in the copy."""

    dumps: dict[str, str] = field(default_factory=dict)
    nodes: dict[str, ast.expr] = field(default_factory=dict)

    def bind(self, name: str, node: ast.expr) -> _Binding | None:
        dump = ast.dump(node)
        if name in self.dumps:
            return self if self.dumps[name] == dump else None
        return _Binding({**self.dumps, name: dump}, {**self.nodes, name: node})


class _Matcher:
    """Whether an expression of the copying module computes a rule's value."""

    def __init__(
        self,
        rule: _Function,
        constants: Mapping[str, Decimal],
        functions: Mapping[str, _Function],
        local_values: Mapping[str, ast.expr],
    ) -> None:
        self.rule = rule
        self.parameters = set(rule.parameters)
        self.constants = constants  # the owner module's constants, by name
        self.functions = functions
        self.local_values = local_values
        self.inlining: set[str] = set()

    def match(
        self,
        pattern: ast.AST,
        node: ast.AST,
        bound: _Binding,
        negated: bool = False,
        depth: int = 0,
    ) -> _Binding | None:
        """`bound` extended so that `pattern` (from the rule) equals `node` (or its
        opposite, when `negated`), or None."""
        if isinstance(pattern, ast.Name) and pattern.id in self.parameters:
            if negated or not isinstance(node, ast.expr) or isinstance(node, ast.Starred):
                return None
            return bound.bind(pattern.id, node)
        if (
            isinstance(node, ast.Name)
            and node.id in self.local_values
            and node.id not in self.inlining
            and not (isinstance(pattern, ast.Name) and pattern.id == node.id)
        ):
            # A local variable assigned once stands for its value.
            self.inlining.add(node.id)
            try:
                return self.match(pattern, self.local_values[node.id], bound, negated, depth)
            finally:
                self.inlining.discard(node.id)
        if negated:
            return self._opposite(pattern, node, bound, depth)
        result = self._same(pattern, node, bound, depth)
        if result is None and isinstance(pattern, ast.Call) and depth < MAX_EXPANSION:
            expanded = self._expand(pattern)
            if expanded is not None:
                result = self.match(expanded, node, bound, False, depth + 1)
        return result

    def _same(self, pattern: ast.AST, node: ast.AST, bound: _Binding, depth: int):
        if isinstance(pattern, ast.Name):
            named = (isinstance(node, ast.Name) and node.id == pattern.id) or (
                isinstance(node, ast.Attribute) and node.attr == pattern.id
            )
            if named:
                return bound
            if pattern.id in self.constants and _number(node) == self.constants[pattern.id]:
                return bound
            return None
        value = _number(pattern)
        if value is not None:
            return bound if _number(node) == value else None
        if isinstance(pattern, ast.Attribute) and _dotted(pattern) and _dotted(node):
            if not self._uses_parameters(pattern):
                # A dotted global (`date.today`): one spelling may leave out the module.
                shorter, longer = sorted((_dotted(pattern), _dotted(node)), key=len)
                return bound if longer == shorter or longer.endswith("." + shorter) else None
        if type(pattern) is not type(node):
            return None
        if isinstance(pattern, ast.Attribute):
            if pattern.attr != node.attr:
                return None
            return self.match(pattern.value, node.value, bound, False, depth)
        if isinstance(pattern, ast.Constant):
            same = pattern.value == node.value and type(pattern.value) is type(node.value)
            return bound if same else None
        if isinstance(pattern, ast.Compare):
            return self._compare(pattern, node, bound, depth, _FLIPPED, same_ops=True)
        if isinstance(pattern, ast.BoolOp):
            if type(pattern.op) is not type(node.op):
                return None
            return self._any_order(pattern.values, node.values, bound, False, depth)
        if isinstance(pattern, ast.BinOp):
            if type(pattern.op) is not type(node.op):
                return None
            sides = [pattern.left, pattern.right]
            result = self._all(sides, [node.left, node.right], bound, depth)
            if result is None and isinstance(pattern.op, _COMMUTATIVE):
                result = self._all(sides, [node.right, node.left], bound, depth)
            return result
        if isinstance(pattern, ast.UnaryOp):
            if type(pattern.op) is not type(node.op):
                return None
            return self.match(pattern.operand, node.operand, bound, False, depth)
        if isinstance(pattern, ast.Call):
            names = sorted(k.arg or "" for k in pattern.keywords)
            if len(pattern.args) != len(node.args) or names != sorted(
                k.arg or "" for k in node.keywords
            ):
                return None
            keywords = {k.arg: k.value for k in node.keywords}
            return self._all(
                [pattern.func, *pattern.args, *(k.value for k in pattern.keywords)],
                [node.func, *node.args, *(keywords[k.arg] for k in pattern.keywords)],
                bound,
                depth,
            )
        if isinstance(pattern, ast.Subscript):
            return self._all([pattern.value, pattern.slice], [node.value, node.slice], bound, depth)
        if isinstance(pattern, (ast.Tuple, ast.List, ast.Set)):
            if len(pattern.elts) != len(node.elts):
                return None
            return self._all(pattern.elts, node.elts, bound, depth)
        if isinstance(pattern, ast.IfExp):
            return self._all(
                [pattern.test, pattern.body, pattern.orelse],
                [node.test, node.body, node.orelse],
                bound,
                depth,
            )
        same = ast.dump(pattern, include_attributes=False) == ast.dump(
            node, include_attributes=False
        )
        return bound if same else None

    def _opposite(self, pattern: ast.AST, node: ast.AST, bound: _Binding, depth: int):
        """Match `node` against `not pattern`: `not x`, opposite comparisons, De Morgan."""
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return self.match(pattern, node.operand, bound, False, depth)
        if isinstance(pattern, ast.UnaryOp) and isinstance(pattern.op, ast.Not):
            return self.match(pattern.operand, node, bound, False, depth)
        if isinstance(pattern, ast.Compare) and isinstance(node, ast.Compare):
            return self._compare(pattern, node, bound, depth, _OPPOSITE, same_ops=False)
        if (
            isinstance(pattern, ast.BoolOp)
            and isinstance(node, ast.BoolOp)
            and type(pattern.op) is not type(node.op)
        ):
            return self._any_order(pattern.values, node.values, bound, True, depth)
        return None

    def _compare(
        self,
        pattern: ast.Compare,
        node: ast.Compare,
        bound: _Binding,
        depth: int,
        flips: Mapping[type, type],
        same_ops: bool,
    ) -> _Binding | None:
        """Compare two comparisons: with the same operators (or the opposite one, when not
        `same_ops`), or with one operator and the sides swapped."""
        if len(pattern.ops) != len(node.ops):
            return None
        sides = [pattern.left, *pattern.comparators]
        if same_ops and all(type(a) is type(b) for a, b in zip(pattern.ops, node.ops, strict=True)):
            result = self._all(sides, [node.left, *node.comparators], bound, depth)
            if result is not None:
                return result
        if len(pattern.ops) != 1:
            return None
        op, other = type(pattern.ops[0]), type(node.ops[0])
        if not same_ops and _OPPOSITE.get(op) is other:
            result = self._all(sides, [node.left, node.comparators[0]], bound, depth)
            if result is not None:
                return result
        # The sides swapped: `a < b` is `b > a`, and its opposite is `b <= a`.
        wanted = flips.get(op)
        if wanted is not None and not same_ops:
            wanted = _FLIPPED.get(wanted)
        if wanted is not None and other is wanted:
            return self._all(sides, [node.comparators[0], node.left], bound, depth)
        return None

    def _all(
        self, patterns: list[ast.AST], nodes: list[ast.AST], bound: _Binding, depth: int
    ) -> _Binding | None:
        result: _Binding | None = bound
        for pattern, node in zip(patterns, nodes, strict=True):
            result = self.match(pattern, node, result, False, depth)
            if result is None:
                return None
        return result

    def _any_order(
        self,
        patterns: list[ast.expr],
        nodes: list[ast.expr],
        bound: _Binding,
        negated: bool,
        depth: int,
    ) -> _Binding | None:
        if len(patterns) != len(nodes) or len(nodes) > 4:
            return None
        for order in itertools.permutations(nodes):
            result: _Binding | None = bound
            for pattern, node in zip(patterns, order, strict=True):
                result = self.match(pattern, node, result, negated, depth)
                if result is None:
                    break
            if result is not None:
                return result
        return None

    def _expand(self, call: ast.Call) -> ast.expr | None:
        """The body of the short function that `call` calls, with its parameters replaced
        by the call's arguments, or None."""
        function = self.functions.get(_dotted(call.func).rpartition(".")[2])
        if function is None or function is self.rule:
            return None
        parameters = list(function.parameters)
        values: dict[str, ast.expr] = {}
        if function.receiver is not None:
            if not isinstance(call.func, ast.Attribute):
                return None
            values[parameters.pop(0)] = call.func.value
        if len(call.args) > len(parameters):
            return None
        values.update(zip(parameters, call.args, strict=False))
        for keyword in call.keywords:
            if keyword.arg is None or keyword.arg not in parameters:
                return None
            values[keyword.arg] = keyword.value
        if set(values) != set(function.parameters):
            return None  # a default is used; its value is not followed
        return _substitute(function.expression, values)

    def _uses_parameters(self, node: ast.AST) -> bool:
        return any(isinstance(n, ast.Name) and n.id in self.parameters for n in ast.walk(node))


# --- places in the copying module ------------------------------------------------------------


@dataclass
class _Place:
    """An expression of a module with what surrounds it."""

    node: ast.expr
    parent: ast.AST
    statement: ast.stmt
    function: ast.FunctionDef | ast.AsyncFunctionDef | None
    qualname: str | None


def _places(tree: ast.Module) -> Iterator[_Place]:
    """Every expression of a module (outside lambdas) with its parent, statement and
    function."""

    def visit(
        body: list[ast.stmt],
        function: ast.FunctionDef | ast.AsyncFunctionDef | None,
        qualname: str | None,
        prefix: str,
    ) -> Iterator[_Place]:
        for statement in body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f"{prefix}{statement.name}"
                yield from visit(statement.body, statement, name, f"{name}.<locals>.")
                continue
            if isinstance(statement, ast.ClassDef):
                yield from visit(statement.body, None, None, f"{prefix}{statement.name}.")
                continue
            stack: list[tuple[ast.AST, ast.AST]] = [
                (child, statement)
                for _, value in ast.iter_fields(statement)
                for child in (value if isinstance(value, list) else [value])
                if isinstance(child, ast.expr)
            ]
            while stack:
                node, parent = stack.pop()
                if isinstance(node, ast.Lambda):
                    continue
                if isinstance(node, ast.expr):
                    yield _Place(node, parent, statement, function, qualname)
                stack.extend((child, node) for child in ast.iter_child_nodes(node))
            blocks = [getattr(statement, name, None) or [] for name in _BLOCKS]
            blocks += [handler.body for handler in getattr(statement, "handlers", None) or []]
            blocks += [case.body for case in getattr(statement, "cases", None) or []]
            for block in blocks:
                yield from visit(block, function, qualname, prefix)

    yield from visit(tree.body, None, None, "")


def _local_values(function: ast.FunctionDef | ast.AsyncFunctionDef | None) -> dict[str, ast.expr]:
    """The local variables of a function that are assigned exactly once, with their value."""
    if function is None:
        return {}
    stores: Counter[str] = Counter()
    values: dict[str, ast.expr] = {}
    for node in ast.walk(function):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            stores[node.id] += 1
        elif isinstance(node, ast.arg):
            stores[node.arg] += 2  # a parameter is not a local value
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            assigned = _assigned(node)
            if assigned is not None:
                values[assigned[0]] = assigned[1]
    return {name: value for name, value in values.items() if stores[name] == 1}


def _context_words(place: _Place) -> set[str]:
    """The words of the code around a place: its statement, function and docstring."""
    found = words(" ".join(_identifiers(place.statement)))
    if place.qualname:
        found |= words(place.qualname)
    if place.function is not None:
        found |= words(ast.get_docstring(place.function) or "")
    return found


def _refers(scope: ast.AST, name: str) -> bool:
    return any(
        (isinstance(n, ast.Name) and n.id == name)
        or (isinstance(n, ast.Attribute) and n.attr == name)
        for n in ast.walk(scope)
    )


def _package(name: str) -> str:
    return name.rpartition(".")[0]


def _tied(copier: Module, owner: Module) -> tuple[bool, bool]:
    """(the copier imports the owner, it imports the owner or another module of the
    owner's package)."""
    direct = owner.name in copier.imports
    package = _package(owner.name)
    near = direct or (
        bool(package)
        and any(name == package or name.startswith(package + ".") for name in copier.imports)
    )
    return direct, near


def _literal_use(place: _Place) -> bool:
    """Whether a literal is an operand of a comparison or a calculation."""
    parent = place.parent
    if isinstance(parent, ast.UnaryOp) or (isinstance(parent, ast.Call) and _number(parent)):
        return False  # the outer node (-70, Decimal("2.5")) is the literal
    if isinstance(parent, ast.Compare):
        return True
    return isinstance(parent, (ast.BinOp, ast.AugAssign)) and isinstance(parent.op, _ARITHMETIC)


def _literal_copies(modules: list[Module], constants: list[_Constant]) -> list[Copy]:
    values = Counter(constant.value for constant in constants)
    by_value = {c.value: c for c in constants if values[c.value] == 1}
    found: list[Copy] = []
    for copier in modules:
        for place in _places(copier.tree):
            value = _number(place.node)
            constant = by_value.get(value) if value is not None else None
            if constant is None or constant.module is copier or not _literal_use(place):
                continue
            scope = place.function or place.statement
            if _refers(scope, constant.name.split(".")[-1]):
                continue  # the code already uses the constant; the literal is something else
            direct, near = _tied(copier, constant.module)
            related = near and bool(words(constant.name) & _context_words(place))
            if not ((direct and _distinctive(constant.value)) or related):
                continue
            found.append(
                Copy(
                    kind="literal",
                    owner=constant.name,
                    owner_file=constant.module.file,
                    owner_module=constant.module.name,
                    owner_line=constant.line,
                    file=copier.file,
                    module=copier.name,
                    symbol=place.qualname,
                    line_start=place.node.lineno,
                    line_end=place.node.end_lineno or place.node.lineno,
                    text=ast.unparse(place.node),
                    rule=_short(constant.node),
                    imports_owner=direct,
                    span=_span(place.node),
                )
            )
    return found


def _operand_words(modules: list[Module], name: str) -> set[str]:
    """The words of what a constant is compared with or combined with, in the whole project
    (`days` in `days > GRACE`), and of its own name."""
    found = words(name)
    for module in modules:
        for node in ast.walk(module.tree):
            if isinstance(node, ast.Compare):
                operands = [node.left, *node.comparators]
            elif isinstance(node, ast.BinOp):
                operands = [node.left, node.right]
            else:
                continue
            if not any(_dotted(o).rpartition(".")[2] == name for o in operands):
                continue
            for other in operands:
                if _dotted(other).rpartition(".")[2] != name:
                    found |= words(" ".join(_identifiers(other)))
    return found


def _constant_copies(modules: list[Module], constants: list[_Constant]) -> list[Copy]:
    """Second constants: a module that imports another and defines its own constant with the
    same distinctive value, where the two names, or what the two constants are compared or
    combined with, share a word (two unrelated settings may well share a value)."""
    by_value: dict[Decimal, list[_Constant]] = defaultdict(list)
    for constant in constants:
        by_value[constant.value].append(constant)
    found: list[Copy] = []
    for value, group in by_value.items():
        if len(group) != 2 or not _distinctive(value):
            continue
        first, second = (_operand_words(modules, c.name.split(".")[-1]) for c in group)
        if not first & second:
            continue
        for owner, copy in itertools.permutations(group):
            if owner.module is copy.module:
                continue
            if _tied(copy.module, owner.module)[0] and not _tied(owner.module, copy.module)[0]:
                found.append(
                    Copy(
                        kind="constant",
                        owner=owner.name,
                        owner_file=owner.module.file,
                        owner_module=owner.module.name,
                        owner_line=owner.line,
                        file=copy.module.file,
                        module=copy.module.name,
                        symbol=None,
                        line_start=copy.line,
                        line_end=copy.line,
                        text=copy.name,
                        rule=_short(owner.node),
                        imports_owner=True,
                        span=(copy.line, 0, copy.line, 0),
                    )
                )
    return found


def _of_class(
    receiver: ast.expr | None,
    cls: str | None,
    function: ast.FunctionDef | ast.AsyncFunctionDef | None,
) -> bool:
    """Whether the copied expression works on an object of the method's class: the receiver
    shares a word with the class (`driver` or `trip.driver` for `Driver`), or it is a name
    annotated with the class in the copying function (`d: Driver`)."""
    if cls is None:
        return True
    if receiver is None:
        return False
    if words(_dotted(receiver)) & words(cls):
        return True
    if not isinstance(receiver, ast.Name) or function is None:
        return False
    pattern = re.compile(rf"\b{re.escape(cls)}\b")
    for node in ast.walk(function):
        annotation = None
        if isinstance(node, ast.arg) and node.arg == receiver.id:
            annotation = node.annotation
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == receiver.id
        ):
            annotation = node.annotation
        if annotation is not None:
            return bool(pattern.search(ast.unparse(annotation)))
    return False


_CANDIDATES = (ast.Compare, ast.BoolOp, ast.BinOp, ast.UnaryOp)


def _function_copies(
    modules: list[Module],
    functions: Mapping[str, _Function],
    constants: Mapping[str, Mapping[str, Decimal]],
) -> list[Copy]:
    rules = [f for f in functions.values() if _substantial(f.expression, f.parameters)]
    found: list[Copy] = []
    for copier in modules:
        owners = [rule for rule in rules if rule.module is not copier]
        owners = [rule for rule in owners if _tied(copier, rule.module)[1]]
        if not owners:
            continue
        local_values: dict[int, dict[str, ast.expr]] = {}
        for place in _places(copier.tree):
            node = place.node
            if not isinstance(node, _CANDIDATES):
                continue
            if isinstance(node, ast.UnaryOp) and not isinstance(node.op, ast.Not):
                continue
            key = id(place.function)
            if key not in local_values:
                local_values[key] = _local_values(place.function)
            for rule in owners:
                if place.function is not None and place.function.name == rule.name:
                    continue  # an override, or a twin with the same name
                matcher = _Matcher(
                    rule, constants.get(rule.module.file, {}), functions, local_values[key]
                )
                negated = False
                bound = matcher.match(rule.expression, node, _Binding())
                if bound is None:
                    negated = True
                    bound = matcher.match(rule.expression, node, _Binding(), negated=True)
                if bound is None:
                    continue
                if _refers(place.function or place.statement, rule.name):
                    continue  # it already calls the rule
                receiver = bound.nodes.get(rule.receiver) if rule.receiver else None
                if isinstance(receiver, ast.Name) and receiver.id in ("self", "cls"):
                    continue  # another class's own attributes
                if not _of_class(receiver, rule.cls, place.function):
                    continue
                found.append(
                    Copy(
                        kind="function",
                        owner=rule.qualname,
                        owner_file=rule.module.file,
                        owner_module=rule.module.name,
                        owner_line=rule.line,
                        file=copier.file,
                        module=copier.name,
                        symbol=place.qualname,
                        line_start=node.lineno,
                        line_end=node.end_lineno or node.lineno,
                        text=_short(node),
                        rule=_short(rule.expression),
                        negated=negated,
                        imports_owner=_tied(copier, rule.module)[0],
                        span=_span(node),
                    )
                )
    return found


def _contains(outer: Copy, inner: Copy) -> bool:
    return (
        outer.file == inner.file
        and outer.span[:2] <= inner.span[:2]
        and inner.span[2:] <= outer.span[2:]
        and outer.span != inner.span
    )


def _without_overlaps(copies: Iterable[Copy]) -> list[Copy]:
    """One copy per owner and place. A copy inside a larger copied rule (the literal 70 in a
    copy of `is_passing`, a comparison in a copied `and`) is left out, and of two functions
    that copy each other only the copy in the module that imports the other is kept."""
    ordered = sorted(copies, key=lambda c: (c.file, c.span[:2], (-c.span[2], -c.span[3])))
    kept: list[Copy] = []
    seen: set[tuple[str, str, tuple[int, int, int, int]]] = set()
    for copy in ordered:
        key = (copy.owner_file + ":" + copy.owner, copy.file, copy.span)
        if key in seen:
            continue
        if any(other.kind == "function" and _contains(other, copy) for other in kept):
            continue
        seen.add(key)
        kept.append(copy)
    return [copy for copy in kept if not _loses_to_twin(copy, kept)]


def _loses_to_twin(copy: Copy, copies: list[Copy]) -> bool:
    """Whether `copy` (f's body written in g) has a twin (g's body written in f) that is the
    better report: the twin's module imports the other one, or neither does and the twin
    comes first."""
    for twin in copies:
        if not (
            twin.kind == copy.kind == "function"
            and twin.file == copy.owner_file
            and twin.owner_file == copy.file
            and twin.symbol == copy.owner
            and copy.symbol == twin.owner
        ):
            continue
        mine, theirs = copy.imports_owner, twin.imports_owner
        if mine != theirs:
            return theirs
        return (twin.file, twin.span) < (copy.file, copy.span)
    return False


# Units a constant's name can state, in seconds; a percent is a fraction of 100.
_TIME_UNITS = {
    "second": Decimal(1), "sec": Decimal(1), "minute": Decimal(60),
    "hour": Decimal(3600), "day": Decimal(86400), "week": Decimal(604800),
}  # fmt: skip
_PERCENT_WORDS = frozenset({"percent", "pct"})
_UNIT_STEMS = frozenset(_stem(w) for w in (*_TIME_UNITS, "seconds", "minutes", "hours", "days",
                                           "weeks", "secs", "mins", *_PERCENT_WORDS, "rate",
                                           "fraction", "share"))  # fmt: skip
_TIMEDELTA = ("timedelta", "datetime.timedelta", "dt.timedelta")


def _name_words(name: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(name) if not w.isdigit()]


def _setting(name: str, node: ast.expr) -> tuple[Decimal, Decimal] | None:
    """(value with its unit applied, value as written) of a constant, or None.

    `timedelta(hours=48)` is 172800 seconds; `CHANGES_CLOSE_HOURS = 48` too, since its name
    gives the unit; `DISCOUNT_PERCENT = 15` is 0.15. Other numbers are taken as written."""
    if isinstance(node, ast.Call) and _dotted(node.func) in _TIMEDELTA:
        if node.args or len(node.keywords) != 1 or node.keywords[0].arg is None:
            return None
        unit = _TIME_UNITS.get(node.keywords[0].arg.rstrip("s"))
        value = _number(node.keywords[0].value)
        if unit is None or value is None:
            return None
        return (value * unit).normalize(), value
    value = _number(node)
    if value is None:
        return None
    named = _name_words(name)
    last = named[-1] if named else ""
    if last in _PERCENT_WORDS:
        return (value / 100).normalize(), value
    unit = _TIME_UNITS.get(last.rstrip("s")) if len(named) > 1 else None
    if unit is not None:
        return (value * unit).normalize(), value
    return value, value


def _renamed_copies(modules: list[Module]) -> list[Copy]:
    """One setting under two names in two modules of one package (see the module docstring)."""
    defined: Counter[str] = Counter()
    settings = []
    for module in modules:
        for name, cls, node in _definitions(module):
            defined[name] += 1
            assigned = _assigned(node)
            if cls is not None or assigned is None or not _CONSTANT_NAME.match(name):
                continue
            setting = _setting(name, assigned[1])
            if setting is None or not _distinctive(setting[1]) or _spells(name, setting[1]):
                continue
            meaning = words(name) - _UNIT_STEMS
            settings.append((name, setting[0], meaning, assigned[1], module, node.lineno))
    found: list[Copy] = []
    for first, second in itertools.combinations(settings, 2):
        if first[1] != second[1] or first[4] is second[4] or first[0] == second[0]:
            continue
        if _package(first[4].name) != _package(second[4].name):
            continue
        if len(first[2] & second[2]) < 2 or defined[first[0]] > 1 or defined[second[0]] > 1:
            continue
        # The owner is the module the other imports, else the one more modules import,
        # else the one whose value carries its unit, else the first by file.
        ranks = [
            (
                entry[4].name in other[4].imports,
                sum(entry[4].name in m.imports for m in modules),
                isinstance(entry[3], ast.Call),
                entry is first,
            )
            for entry, other in ((first, second), (second, first))
        ]
        owner, copy = (first, second) if ranks[0] >= ranks[1] else (second, first)
        if _refers(copy[4].tree, owner[0]):
            continue
        # Reported where the copy is applied (its first use in a function), so the finding
        # points at the rule rather than at the number.
        symbol, line_start, line_end = None, copy[5], copy[5]
        for place in _places(copy[4].tree):
            if place.qualname and _dotted(place.node) == copy[0]:
                symbol, line_start = place.qualname, place.node.lineno
                line_end = place.node.end_lineno or line_start
                break
        found.append(
            Copy(
                kind="renamed",
                owner=owner[0],
                owner_file=owner[4].file,
                owner_module=owner[4].name,
                owner_line=owner[5],
                file=copy[4].file,
                module=copy[4].name,
                symbol=symbol,
                line_start=line_start,
                line_end=line_end,
                text=f"{copy[0]} = {_short(copy[3])}",
                rule=_short(owner[3]),
                imports_owner=owner[4].name in copy[4].imports,
                span=(copy[5], 0, copy[5], 0),
            )
        )
    return found


MIN_PATTERN = 8
_RE_FUNCTIONS = frozenset(
    f"re.{name}"
    for name in (
        "compile", "match", "fullmatch", "search", "findall", "finditer", "sub", "subn", "split"
    )
)  # fmt: skip
_REGEX_SIGNS = (r"\d", r"\w", r"\s", "(", "[", "{", "+", "*", "?", "^", "$", "|")


def _patterns(module: Module) -> Iterator[tuple[str, _Place]]:
    for place in _places(module.tree):
        node = place.node
        if not (isinstance(node, ast.Call) and _dotted(node.func) in _RE_FUNCTIONS and node.args):
            continue
        argument = node.args[0]
        if not (isinstance(argument, ast.Constant) and isinstance(argument.value, str)):
            continue
        text = argument.value
        if len(text) >= MIN_PATTERN and sum(sign in text for sign in _REGEX_SIGNS) >= 2:
            yield text, place


def _pattern_copies(modules: list[Module]) -> list[Copy]:
    """One regular expression written in two modules of one package."""
    places: dict[str, list[tuple[Module, _Place]]] = defaultdict(list)
    for module in modules:
        seen = set()
        for text, place in _patterns(module):
            if text not in seen:
                seen.add(text)
                places[text].append((module, place))
    found: list[Copy] = []
    for text, group in places.items():
        if len(group) != 2 or _package(group[0][0].name) != _package(group[1][0].name):
            continue

        ranks = [
            _pattern_rank(entry, other[0], modules, entry is group[0])
            for entry, other in ((group[0], group[1]), (group[1], group[0]))
        ]
        first, second = group if ranks[0] >= ranks[1] else (group[1], group[0])
        (owner, owned), (copier, place) = first, second
        symbol, line_start = place.qualname or _owner_name(place), place.node.lineno
        line_end = place.node.end_lineno or line_start
        if place.qualname is None:  # a module constant: reported where a function parses
            for use in _places(copier.tree):
                if use.qualname and _dotted(use.node) == symbol:
                    symbol, line_start = use.qualname, use.node.lineno
                    line_end = use.node.end_lineno or line_start
                    break
        found.append(
            Copy(
                kind="pattern",
                owner=_owner_name(owned),
                owner_file=owner.file,
                owner_module=owner.name,
                owner_line=owned.node.lineno,
                file=copier.file,
                module=copier.name,
                symbol=symbol,
                line_start=line_start,
                line_end=line_end,
                text=ast.unparse(place.node),
                rule=repr(text),
                imports_owner=owner.name in copier.imports,
                span=_span(place.node),
            )
        )
    return found


def _pattern_rank(
    entry: tuple[Module, _Place], other: Module, modules: list[Module], first: bool
) -> tuple[bool, int, bool, bool]:
    """How strongly a module owns a pattern: the other imports it, more modules import it,
    it holds the pattern in a public name, it comes first by file."""
    module, place = entry
    statement = place.statement
    public = isinstance(statement, ast.Assign) and any(
        isinstance(t, ast.Name) and not t.id.startswith("_") for t in statement.targets
    )
    importers = sum(module.name in m.imports for m in modules)
    return (module.name in other.imports, importers, public, first)


def _owner_name(place: _Place) -> str:
    """The name that holds a pattern: its constant, else its function."""
    statement = place.statement
    if isinstance(statement, ast.Assign) and isinstance(statement.targets[0], ast.Name):
        if place.qualname is None:
            return statement.targets[0].id
    return place.qualname or "<module>"


def find_copies(modules: Iterable[Module]) -> list[Copy]:
    """Constants and short rules of one module written out again in another module."""
    modules = sorted(modules, key=lambda m: m.file)
    constants = _constants(modules)
    by_module: dict[str, dict[str, Decimal]] = defaultdict(dict)
    for constant in constants:
        if "." not in constant.name:
            by_module[constant.module.file][constant.name] = constant.value
    functions = _functions(modules)
    copies = [
        *_literal_copies(modules, constants),
        *_constant_copies(modules, constants),
        *_renamed_copies(modules),
        *_pattern_copies(modules),
        *_function_copies(modules, functions, by_module),
    ]
    return sorted(_without_overlaps(copies), key=lambda c: (c.file, c.line_start, c.owner))
