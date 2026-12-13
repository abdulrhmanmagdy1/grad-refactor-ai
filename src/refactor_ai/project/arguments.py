"""Arguments passed in the wrong order to a function, method or class of the project.

The idea of pylint's arguments-out-of-order (W1114), with the callee resolved across the
project's modules: a module function (called by name, through `from m import f` or through
an imported module, `m.f(...)`), a method called on `self` or `cls` or on a name whose class
is known (a parameter annotated with a project class or a local assigned from its
constructor), a static or class method called on its class, and a class constructor
(`__init__`, or the fields of a dataclass or `NamedTuple` in order).

A call is reported when its positional arguments are names or attribute reads (`due_at`,
`contract.due_at`) and

- two or more of them are the exact names of different parameters of the callee that other
  positional arguments of the same call fill, in a permutation (`late_days(returned_at,
  due_at)` for `def late_days(due_at, returned_at)`);
- or two of them are swapped where only one is named exactly like the other's parameter and
  the other is named after the first's parameter with extra words (`book(room, title,
  organizer_name)` for `def book(room, organizer, title)`);
- or two of them fill a pair of parameters that differ only by a direction word
  (`from_stage` and `to_stage`, `old_name` and `new_name`, `source_dir` and `target_dir`)
  and the one on the "to" side is named for the "from" side (`previous`, `old_x`,
  `source`) or the other way round, while the other argument is not named for its own
  side and neither is named exactly like a parameter.

Precision matters more than recall, so a lot is left out: names that merely overlap; calls
whose callee cannot be resolved to one definition of the project (a name defined twice,
bound locally, or a method looked up on an object of unknown class); callees with `*args`
or `**kwargs`, decorated with anything but the standard method decorators and caches, or
overloaded; dataclasses with base classes (their inherited fields are not followed) or
keyword-only fields; calls with `*args`; parameters whose names carry no meaning of their own
(`a`, `b`, `x`, `y`, `left`, `right`, `first`, `second`, `other`); a function calling itself
(recursion often swaps on purpose) and a short function that only passes its own parameters
on in another order (`def after(a, b): return before(b, a)`); dunder methods; test files.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
# Decorators that leave a function's parameters as written.
_PLAIN_DECORATORS = frozenset(
    {
        "staticmethod", "classmethod", "abstractmethod", "abc.abstractmethod", "override",
        "typing.override", "typing_extensions.override", "cache", "functools.cache",
        "lru_cache", "functools.lru_cache", "wraps", "functools.wraps",
    }
)  # fmt: skip
_CLASS_DECORATORS = frozenset(
    {
        "dataclass", "dataclasses.dataclass", "total_ordering", "functools.total_ordering",
        "final", "typing.final",
    }
)  # fmt: skip
_DATACLASS = frozenset({"dataclass", "dataclasses.dataclass"})
_NAMED_TUPLE = frozenset({"NamedTuple", "typing.NamedTuple"})
# Parameters named for a position, not for what they hold: swapping them may be the point.
_POSITIONAL_NAMES = frozenset(
    {
        "left", "right", "first", "second", "lhs", "rhs", "other", "one", "two", "this",
        "that", "args", "arg", "value", "obj", "item", "val",
    }
)  # fmt: skip
# The two sides of a direction: `from_stage`/`to_stage`, `old`/`new`, `source`/`target`.
_FROM_SIDE = frozenset({"from", "old", "prev", "previous", "original", "orig", "source", "src"})
_TO_SIDE = frozenset({"to", "new", "next", "target", "dst", "dest", "destination"})


@dataclass(frozen=True)
class Callee:
    """What a call needs to know about a function, method or class of the project."""

    name: str  # late_days, RoomBook.book, StageChange
    parameters: tuple[str, ...]  # filled by positional arguments, in order (no self or cls)
    kind: str  # "function", "method", "staticmethod", "classmethod" or "class"


@dataclass(frozen=True)
class Misplaced:
    """A call whose positional arguments `arguments` land on the wrong parameters."""

    line: int
    end_line: int
    callee: Callee
    arguments: tuple[str, ...]  # the arguments as written, in the order of the call
    names: tuple[str, ...]  # their final identifiers (`due_at` for `contract.due_at`)
    landed: tuple[str, ...]  # the parameter each one fills
    intended: tuple[str, ...]  # the parameter each one is named for
    by_direction: bool = False  # found by the from/to sides, not by the names alone


# --- definitions -----------------------------------------------------------------------------


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        inner = _dotted(node.value)
        return f"{inner}.{node.attr}" if inner else ""
    return ""


def _bare(name: str) -> str:
    return name.lstrip("_")


def _function(
    node: ast.FunctionDef | ast.AsyncFunctionDef, name: str, in_class: bool
) -> Callee | None:
    decorators = {_dotted(d) for d in node.decorator_list}
    if decorators - _PLAIN_DECORATORS or node.args.vararg or node.args.kwarg:
        return None
    names = tuple(a.arg for a in (*node.args.posonlyargs, *node.args.args))
    if not in_class:
        kind = "function"
    elif "staticmethod" in decorators:
        kind = "staticmethod"
    else:
        kind = "classmethod" if "classmethod" in decorators else "method"
        if not names:
            return None
        names = names[1:]
    return Callee(name, names, kind)


def _dataclass_fields(node: ast.ClassDef) -> tuple[str, ...] | None:
    for decorator in node.decorator_list:
        if isinstance(decorator, ast.Call) and _dotted(decorator) in _DATACLASS:
            if any(k.arg == "kw_only" for k in decorator.keywords):
                return None
    fields = []
    for item in node.body:
        if not (isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)):
            continue
        annotation = ast.unparse(item.annotation)
        if "ClassVar" in annotation:
            continue
        if annotation.endswith("KW_ONLY"):
            break
        value = item.value
        if isinstance(value, ast.Call) and _dotted(value).split(".")[-1] == "field":
            options = {k.arg: k.value for k in value.keywords}
            if "kw_only" in options:
                return None  # keyword-only fields move the positional order
            init = options.get("init")
            if isinstance(init, ast.Constant) and init.value is False:
                continue
        fields.append(item.target.id)
    return tuple(fields)


def _class(node: ast.ClassDef) -> Callee | None:
    decorators = {_dotted(d) for d in node.decorator_list}
    if decorators - _CLASS_DECORATORS:
        return None
    defined = [
        item
        for item in node.body
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
        and item.name in ("__init__", "__new__")
    ]
    if len(defined) > 1 or (defined and defined[0].name == "__new__"):
        return None
    if defined:
        init = _function(defined[0], node.name, in_class=True)
        return Callee(node.name, init.parameters, "class") if init else None
    bases = {_dotted(base) for base in node.bases}
    if decorators & _DATACLASS and not bases:
        fields = _dataclass_fields(node)
    elif bases and bases <= _NAMED_TUPLE:
        fields = _dataclass_fields(node)
    else:
        return None
    return Callee(node.name, fields, "class") if fields is not None else None


def _top_level(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements of a module or class body, with those of top-level `if` and `try`
    blocks (alternative definitions of one name)."""
    for node in body:
        yield node
        if isinstance(node, ast.If):
            yield from _top_level(node.body + node.orelse)
        elif isinstance(node, (ast.Try, ast.TryStar)):
            handlers = [n for h in node.handlers for n in h.body]
            yield from _top_level(node.body + handlers + node.orelse + node.finalbody)


def _bound_names(body: list[ast.stmt]) -> dict[str, int]:
    """How often each name is bound by a statement of a module or class body."""
    counts: dict[str, int] = {}
    for node in _top_level(body):
        names: list[str] = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [node.name]
        elif isinstance(node, ast.Assign):
            names = [n.id for t in node.targets for n in ast.walk(t) if isinstance(n, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names = [node.target.id] if node.value is not None else []
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [(a.asname or a.name).split(".")[0] for a in node.names]
        for name in names:
            counts[name] = counts.get(name, 0) + 1
    return counts


def signatures(tree: ast.Module, module: str) -> dict[str, Callee]:
    """The callables a module defines once, by `module.name` and `module.Class.method`."""
    found: dict[str, Callee] = {}
    counts = _bound_names(tree.body)
    for node in tree.body:
        if counts.get(getattr(node, "name", ""), 0) != 1:
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            callee = _function(node, node.name, in_class=False)
            if callee:
                found[f"{module}.{node.name}"] = callee
        elif isinstance(node, ast.ClassDef):
            callee = _class(node)
            if callee:
                found[f"{module}.{node.name}"] = callee
            members = _bound_names(node.body)
            for item in node.body:
                if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if members.get(item.name) != 1 or item.name.startswith("__"):
                    continue
                method = _function(item, f"{node.name}.{item.name}", in_class=True)
                if method:
                    found[f"{module}.{node.name}.{item.name}"] = method
    return found


# --- resolving a call ------------------------------------------------------------------------


def _resolve_relative(module: str, is_package: bool, level: int, target: str | None) -> str:
    package = module.split(".") if is_package else module.split(".")[:-1]
    if level > 1:
        package = package[: len(package) - (level - 1)] if level - 1 <= len(package) else []
    base = ".".join(package)
    if target:
        return f"{base}.{target}" if base else target
    return base


class _Project:
    """The project's callables and module names. A module may be imported by a longer name
    than its own (`shop.core.billing` for `core.billing`); without the importing module's
    name, a relative import is matched by its last names (`.models` for `crm.models`)."""

    def __init__(self, callables: Mapping[str, Callee], modules: frozenset[str]) -> None:
        self.callables = callables
        self.modules = modules

    def module(self, name: str, relative: bool = False) -> str | None:
        if name in self.modules:
            return name
        found = [m for m in self.modules if name.endswith("." + m)]
        if relative and not found:
            found = [m for m in self.modules if m.endswith("." + name)]
        return found[0] if len(found) == 1 else None

    def key(self, dotted: str, relative: bool = False) -> str | None:
        """The key of the callable that `module.name` (or `module.Class.name`) refers to."""
        if dotted in self.callables:
            return dotted
        parts = dotted.split(".")
        for end in range(len(parts) - 1, 0, -1):
            module = self.module(".".join(parts[:end]), relative)
            if module is not None:
                key = ".".join([module, *parts[end:]])
                return key if key in self.callables else None
        return None


class _ModuleScope:
    """The names a module binds at its top level and through its imports."""

    def __init__(
        self, tree: ast.Module, module: str | None, is_package: bool, project: _Project
    ) -> None:
        self.module = module or "<module>"
        self.project = project
        self.counts = _bound_names(tree.body)
        self.classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
        self.imported: dict[str, str] = {}  # local name -> project callable key
        self.module_aliases: dict[str, str] = {}  # local name -> project module
        twice: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    target = project.module(alias.name)
                    if alias.asname and target:
                        self._bind(alias.asname, target, self.module_aliases, twice)
            elif isinstance(node, ast.ImportFrom):
                relative = bool(node.level) and module is None
                base = node.module or ""
                if node.level and module is not None:
                    base = _resolve_relative(module, is_package, node.level, node.module)
                for alias in node.names:
                    name = alias.asname or alias.name
                    full = f"{base}.{alias.name}" if base else alias.name
                    target = project.module(full, relative)
                    if target:
                        self._bind(name, target, self.module_aliases, twice)
                        continue
                    key = project.key(full, relative)
                    if key:
                        self._bind(name, key, self.imported, twice)
        for name in twice:
            self.imported.pop(name, None)
            self.module_aliases.pop(name, None)
        self.own = signatures(tree, self.module)

    @staticmethod
    def _bind(name: str, target: str, table: dict[str, str], twice: set[str]) -> None:
        if table.get(name, target) != target:
            twice.add(name)
        table[name] = target

    def named(self, name: str) -> tuple[str, Callee] | None:
        """The callable a module-level name refers to, with its key."""
        own = f"{self.module}.{name}"
        if own in self.own and name not in self.imported:
            return own, self.own[own]
        if name in self.imported and self.counts.get(name, 0) <= 1:
            key = self.imported[name]
            return key, self.project.callables[key]
        return None

    def method(self, class_key: str, name: str) -> Callee | None:
        if class_key.startswith(self.module + "."):
            own = self.own.get(f"{class_key}.{name}")
            if own is not None:
                return own
            cls = self.classes.get(class_key[len(self.module) + 1 :])
            return self._inherited(cls, name, set()) if cls else None
        key = self.project.key(f"{class_key}.{name}")
        return self.project.callables[key] if key else None

    def _inherited(self, cls: ast.ClassDef, name: str, seen: set[str]) -> Callee | None:
        """A method defined in a base class of the same module (one definition only)."""
        found = None
        for base in cls.bases:
            base_name = _dotted(base)
            parent = self.classes.get(base_name)
            if parent is None or base_name in seen:
                continue
            seen.add(base_name)
            callee = self.own.get(f"{self.module}.{base_name}.{name}") or self._inherited(
                parent, name, seen
            )
            if callee is not None:
                if found is not None:
                    return None
                found = callee
        return found


def _locals(function: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, list[ast.AST]]:
    """The names a function binds (parameters, assignments, loops, nested definitions), with
    the value of each plain assignment."""
    bound: dict[str, list[ast.AST]] = {}
    arguments = function.args
    for a in (
        *arguments.posonlyargs,
        *arguments.args,
        *arguments.kwonlyargs,
        arguments.vararg,
        arguments.kwarg,
    ):
        if a is not None:
            bound.setdefault(a.arg, []).append(a)
    for node in ast.walk(function):
        if node is function:
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.setdefault(node.name, []).append(node)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                bound.setdefault(target.id, []).append(node.value)
            else:
                for name in ast.walk(target):
                    if isinstance(name, ast.Name):
                        bound.setdefault(name.id, []).append(name)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            bound.setdefault(node.id, []).append(node)
    return bound


def _annotated_class(annotation: ast.expr | None) -> str | None:
    """`Cls` for an annotation `Cls`, `Cls | None`, `Optional[Cls]` or `"Cls"`."""
    if annotation is None:
        return None
    if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
        try:
            annotation = ast.parse(annotation.value, mode="eval").body
        except SyntaxError:
            return None
    if isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
        sides = [annotation.left, annotation.right]
        named = [s for s in sides if not (isinstance(s, ast.Constant) and s.value is None)]
        return _annotated_class(named[0]) if len(named) == 1 else None
    if isinstance(annotation, ast.Subscript) and _dotted(annotation.value).endswith("Optional"):
        return _annotated_class(annotation.slice)
    name = _dotted(annotation)
    return name or None


class _Caller:
    """Resolves the calls made inside one function (or at module level)."""

    def __init__(
        self,
        scope: _ModuleScope,
        function: ast.FunctionDef | ast.AsyncFunctionDef | None,
        owner: ast.ClassDef | None,
    ) -> None:
        self.scope = scope
        self.function = function
        self.owner = owner
        self.bound = _locals(function) if function else {}
        self.receiver = None
        if function is not None and owner is not None:
            decorators = {_dotted(d) for d in function.decorator_list}
            positional = [*function.args.posonlyargs, *function.args.args]
            if positional and "staticmethod" not in decorators:
                self.receiver = positional[0].arg

    def _class_key(self, name: str) -> str | None:
        """The key of the project class a name refers to here."""
        if name in self.bound:
            return None
        found = self.scope.named(name)
        if found is None or found[1].kind != "class":
            return None
        return found[0]

    def _instance_class(self, name: str) -> str | None:
        """The project class of a local name: an annotated parameter or a local that is only
        assigned from the class's constructor."""
        values = self.bound.get(name, [])
        if len(values) != 1:
            return None
        value = values[0]
        if isinstance(value, ast.arg):
            annotated = _annotated_class(value.annotation)
            return self._class_key(annotated) if annotated and "." not in annotated else None
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
            return self._class_key(value.func.id)
        return None

    def resolve(self, call: ast.Call) -> Callee | None:
        func = call.func
        if isinstance(func, ast.Name):
            if func.id in self.bound:
                return None
            found = self.scope.named(func.id)
            return found[1] if found else None
        if not isinstance(func, ast.Attribute) or not isinstance(func.value, ast.Name):
            return None
        target, name = func.value.id, func.attr
        if name.startswith("__"):
            return None
        if target == self.receiver and self.owner is not None:
            class_key = f"{self.scope.module}.{self.owner.name}"
            if self.scope.counts.get(self.owner.name) != 1:
                return None
            return self.scope.method(class_key, name)
        if target in self.bound:
            class_key = self._instance_class(target)
            return self.scope.method(class_key, name) if class_key else None
        if target in self.scope.module_aliases:
            key = self.scope.project.key(f"{self.scope.module_aliases[target]}.{name}")
            return self.scope.project.callables[key] if key else None
        class_key = self._class_key(target)
        if class_key is not None:
            callee = self.scope.method(class_key, name)
            if callee is not None and callee.kind in ("staticmethod", "classmethod"):
                return callee
        return None


# --- matching arguments with parameters ------------------------------------------------------


def _final_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return _bare(node.id)
    if isinstance(node, ast.Attribute):
        return _bare(node.attr)
    return None


def _words(name: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(name)]


def _named_after(argument: str, parameter: str) -> bool:
    """Whether an argument is named after a parameter with extra words: `organizer_name` or
    `new_organizer` for `organizer` (the parameter's words appear in order, as a run)."""
    words, wanted = _words(argument), _words(parameter)
    if not wanted or len(words) <= len(wanted) or all(len(w) < 3 for w in wanted):
        return False
    size = len(wanted)
    return any(words[start : start + size] == wanted for start in range(len(words) - size + 1))


def _side(name: str) -> tuple[str, tuple[str, ...]] | None:
    """("from" or "to", the other words) for a name with one direction word."""
    words = _words(name)
    sides = [("from" if w in _FROM_SIDE else "to") for w in words if w in _FROM_SIDE | _TO_SIDE]
    if len(sides) != 1:
        return None
    return sides[0], tuple(w for w in words if w not in _FROM_SIDE | _TO_SIDE)


def _meaningless(parameter: str) -> bool:
    return len(parameter) <= 2 or parameter.lower() in _POSITIONAL_NAMES


def _cycles(targets: dict[int, int]) -> list[list[int]]:
    found: list[list[int]] = []
    seen: set[int] = set()
    for start in sorted(targets):
        if start in seen:
            continue
        path, node = [], start
        while node in targets and node not in path:
            path.append(node)
            node = targets[node]
        if node in path:
            cycle = path[path.index(node) :]
            if not seen & set(cycle):
                found.append(cycle)
        seen.update(path)
    return found


def misplaced(call: ast.Call, callee: Callee) -> tuple[list[int], list[int], bool] | None:
    """The positions of the misplaced arguments of a call and the positions they are named
    for, and whether the direction words found them; None when the order looks right."""
    if any(isinstance(a, ast.Starred) for a in call.args):
        return None
    parameters = [_bare(p) for p in callee.parameters]
    count = min(len(call.args), len(parameters))
    if count < 2:
        return None
    names = [_final_name(a) for a in call.args[:count]]
    position = {p: i for i, p in enumerate(parameters[:count])}
    targets: dict[int, int] = {}
    for i, name in enumerate(names):
        if name is None or name == parameters[i]:
            continue
        j = position.get(name)
        if j is not None and j != i:
            targets[i] = j
    for cycle in _cycles(targets):
        if not all(_meaningless(parameters[i]) for i in cycle):
            return cycle, [targets[i] for i in cycle], False
    for i, j in sorted(targets.items()):
        other = names[j]
        if other is None or targets.get(j) == i:
            continue
        if _meaningless(parameters[i]) or _meaningless(parameters[j]):
            continue
        if _named_after(other, parameters[i]) and not _named_after(other, parameters[j]):
            return [i, j], [j, i], False
    for i in range(count):
        for j in range(i + 1, count):
            first, second = _side(parameters[i]), _side(parameters[j])
            if not first or not second or first[0] == second[0] or first[1] != second[1]:
                continue
            if not first[1] or {names[i], names[j]} & set(parameters):
                continue  # bare `old`/`new`, or a name the exact rules above already judged
            sides = [(_side(names[k] or ""), own) for k, own in ((i, first), (j, second))]
            wrong = any(s is not None and s[0] != own[0] for s, own in sides)
            right = any(s is not None and s[0] == own[0] for s, own in sides)
            if wrong and not right:
                return [i, j], [j, i], True
    return None


def _short_delegation(function: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    body = list(function.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    return len(body) == 1 and isinstance(body[0], (ast.Return, ast.Expr))


def _passes_own_parameters(
    function: ast.FunctionDef | ast.AsyncFunctionDef | None, call: ast.Call, places: list[int]
) -> bool:
    """A short function that hands its own parameters on in another order on purpose."""
    if function is None or not _short_delegation(function):
        return False
    own = {a.arg for a in (*function.args.posonlyargs, *function.args.args)}
    return all(isinstance(call.args[i], ast.Name) and call.args[i].id in own for i in places)


def _functions_with_class(
    tree: ast.Module,
) -> Iterator[tuple[ast.FunctionDef | ast.AsyncFunctionDef | None, ast.ClassDef | None]]:
    yield None, None

    def visit(node: ast.AST, owner: ast.ClassDef | None) -> Iterator:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield child, owner
                yield from visit(child, None)
            elif isinstance(child, ast.ClassDef):
                yield from visit(child, child)
            else:
                yield from visit(child, owner)

    yield from visit(tree, None)


def _own_calls(scope: ast.AST) -> Iterator[ast.Call]:
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            stack.extend(node.decorator_list)  # decorators run in the enclosing scope
            continue
        if isinstance(node, ast.Lambda):
            continue
        if isinstance(node, ast.Call):
            yield node
        stack.extend(ast.iter_child_nodes(node))


def find_misplaced(
    tree: ast.Module,
    callables: Mapping[str, Callee],
    modules: frozenset[str],
    module: str | None = None,
    is_package: bool = False,
) -> list[Misplaced]:
    """Calls in one module whose positional arguments land on the wrong parameters.

    `callables` are the project's definitions (`signatures` of every module) and `modules`
    its module names; `module` is this module's name, when known, for relative imports.
    """
    scope = _ModuleScope(tree, module, is_package, _Project(callables, modules))
    found: list[Misplaced] = []
    for function, owner in _functions_with_class(tree):
        if function is not None and _dunder(function.name) and function.name != "__init__":
            continue
        caller = _Caller(scope, function, owner)
        body: ast.AST = function if function is not None else tree
        for call in _own_calls(body):
            callee = caller.resolve(call)
            if callee is None:
                continue
            if function is not None and callee.name.split(".")[-1] == function.name:
                continue  # recursion, or an override calling its parent
            result = misplaced(call, callee)
            if result is None:
                continue
            pairs = sorted(zip(*result[:2], strict=True))
            places, intended = [p for p, _ in pairs], [i for _, i in pairs]
            by_direction = result[2]
            if _passes_own_parameters(function, call, places):
                continue
            arguments = [call.args[i] for i in places]
            found.append(
                Misplaced(
                    line=call.lineno,
                    end_line=call.end_lineno or call.lineno,
                    callee=callee,
                    arguments=tuple(ast.unparse(a) for a in arguments),
                    names=tuple(_final_name(a) or "" for a in arguments),
                    landed=tuple(callee.parameters[i] for i in places),
                    intended=tuple(callee.parameters[j] for j in intended),
                    by_direction=by_direction,
                )
            )
    return sorted(found, key=lambda m: m.line)


def _dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__")
