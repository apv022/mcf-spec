"""Reference parser, type checker, and evaluator for MCF 1.2-rc.1 expressions.

Follows Section 27 of versions/1.2-rc.1/spec/MCF.md. `None` is the value *undefined*.
This is the specification's own reference: clarity matters more than speed.
"""

from __future__ import annotations

import itertools
import math
import re
import sys
from typing import Any, Callable

sys.setrecursionlimit(max(sys.getrecursionlimit(), 10_000))

MAX_CHARACTERS = 2_000
MAX_NODES = 500
MAX_PARENTHESES = 64
MAX_TERMS = 10_000
MAX_OPERATIONS = 1_000_000

NUMBER, BOOLEAN = "number", "boolean"


class ExpressionError(Exception):
    """The expression is invalid (MCF_EXPRESSION_INVALID)."""


class ExpressionLimit(Exception):
    """The expression is larger than a canonical limit."""


class BudgetExceeded(Exception):
    """An evaluation used more operations than its budget."""


def _sign(x: float) -> float:
    return float((x > 0) - (x < 0))


def _round(x: float) -> float:
    r = float(math.trunc(x))
    return r + _sign(x) if abs(x - r) >= 0.5 else r


def _mod(a: float, b: float) -> float:
    r = math.fmod(a, b)
    return r + b if r != 0 and (r < 0) != (b < 0) else r


FUNCTIONS: dict[str, tuple[int, int | None, Callable[..., float]]] = {
    "sin": (1, 1, math.sin),
    "cos": (1, 1, math.cos),
    "tan": (1, 1, math.tan),
    "sec": (1, 1, lambda x: 1 / math.cos(x)),
    "csc": (1, 1, lambda x: 1 / math.sin(x)),
    "cot": (1, 1, lambda x: math.cos(x) / math.sin(x)),
    "asin": (1, 1, math.asin),
    "acos": (1, 1, math.acos),
    "atan": (1, 1, math.atan),
    "atan2": (2, 2, math.atan2),
    "sinh": (1, 1, math.sinh),
    "cosh": (1, 1, math.cosh),
    "tanh": (1, 1, math.tanh),
    "exp": (1, 1, math.exp),
    "ln": (1, 1, math.log),
    "log10": (1, 1, math.log10),
    "log2": (1, 1, math.log2),
    "sqrt": (1, 1, math.sqrt),
    "cbrt": (1, 1, math.cbrt),
    "abs": (1, 1, abs),
    "sign": (1, 1, _sign),
    "floor": (1, 1, lambda x: float(math.floor(x))),
    "ceil": (1, 1, lambda x: float(math.ceil(x))),
    "round": (1, 1, _round),
    "trunc": (1, 1, lambda x: float(math.trunc(x))),
    "min": (2, None, min),
    "max": (2, None, max),
    "mod": (2, 2, _mod),
    "hypot": (2, 2, math.hypot),
    "clamp": (3, 3, lambda x, a, b: min(max(x, a), b)),
}
SPECIAL_FORMS = {"if", "sum", "product", "count", "cell"}
CONSTANTS = {"pi": math.pi, "e": math.e}
KEYWORDS = {"and", "or", "not", "true", "false"}
RESERVED = set(FUNCTIONS) | SPECIAL_FORMS | set(CONSTANTS) | KEYWORDS
NAME_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}")
NUMBER_PATTERN = r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
TOKEN_RE = re.compile(
    rf"[ \t\r\n]*(?:(?P<number>{NUMBER_PATTERN})|(?P<name>[A-Za-z][A-Za-z0-9_]*)"
    r"|(?P<operator><=|>=|==|!=|[-+*/^(),<>]))"
)


def is_name(value: object) -> bool:
    return isinstance(value, str) and bool(NAME_RE.fullmatch(value)) and value not in RESERVED


# --- Syntax -----------------------------------------------------------------------------


def tokenize(source: str) -> list[tuple[str, str]]:
    if len(source) > MAX_CHARACTERS:
        raise ExpressionLimit(f"An expression has at most {MAX_CHARACTERS} characters.")
    tokens: list[tuple[str, str]] = []
    position = 0
    end = len(source.rstrip(" \t\r\n"))
    while position < end:
        match = TOKEN_RE.match(source, position)
        if not match:
            raise ExpressionError(f"Unexpected character at position {position + 1}.")
        kind = match.lastgroup or ""
        text = match.group(kind)
        if kind == "name" and len(text) > 32:
            raise ExpressionError(f"The name {text!r} is longer than 32 characters.")
        if kind == "number" and not math.isfinite(float(text)):
            raise ExpressionError(f"The number {text} is too large.")
        tokens.append((kind, text))
        position = match.end()
    return tokens


class Parser:
    """Recursive descent; each method is one rule of Section 27.3."""

    def __init__(self, source: str, learner: bool) -> None:
        self.tokens = tokenize(source)
        self.position = 0
        self.learner = learner
        self.nodes = 0
        self.open = 0

    def peek(self, offset: int = 0) -> tuple[str, str]:
        index = self.position + offset
        return self.tokens[index] if index < len(self.tokens) else ("end", "")

    def take(self, *texts: str) -> str | None:
        kind, text = self.peek()
        if kind != "number" and text in texts and kind != "end":
            self.position += 1
            return text
        return None

    def expect(self, text: str) -> None:
        if not self.take(text):
            raise ExpressionError(f"Expected {text!r} but found {self.peek()[1] or 'the end'!r}.")

    def node(self, *value: Any) -> tuple:
        self.nodes += 1
        if self.nodes > MAX_NODES:
            raise ExpressionLimit(f"An expression has at most {MAX_NODES} nodes.")
        return value

    def opened(self) -> None:
        self.open += 1
        if self.open > MAX_PARENTHESES:
            raise ExpressionLimit(f"At most {MAX_PARENTHESES} parentheses may be open.")

    def closed(self) -> None:
        self.expect(")")
        self.open -= 1

    def parse(self) -> tuple:
        result = self.expression()
        if self.peek()[0] != "end":
            raise ExpressionError(f"Unexpected {self.peek()[1]!r}.")
        return result

    def expression(self) -> tuple:
        left = self.conjunction()
        while self.take("or"):
            left = self.node("or", left, self.conjunction())
        return left

    def conjunction(self) -> tuple:
        left = self.negation()
        while self.take("and"):
            left = self.node("and", left, self.negation())
        return left

    def negation(self) -> tuple:
        count = 0
        while self.take("not"):
            count += 1
        result = self.comparison()
        for _ in range(count):
            result = self.node("not", result)
        return result

    def comparison(self) -> tuple:
        left = self.additive()
        relation = self.take("<=", ">=", "==", "!=", "<", ">")
        if relation:
            return self.node("compare", relation, left, self.additive())
        return left

    def additive(self) -> tuple:
        left = self.term()
        while operator := self.take("+", "-"):
            left = self.node("binary", operator, left, self.term())
        return left

    def term(self) -> tuple:
        left = self.unary()
        while True:
            if operator := self.take("*", "/"):
                left = self.node("binary", operator, left, self.unary())
            elif self.learner and self.starts_juxtaposed():
                left = self.node("binary", "*", left, self.power())
            else:
                return left

    def starts_juxtaposed(self) -> bool:
        kind, text = self.peek()
        return text == "(" or (kind == "name" and text not in KEYWORDS - {"true", "false"})

    def signs(self) -> list[str]:
        found = []
        while operator := self.take("-", "+"):
            found.append(operator)
        return found

    def unary(self) -> tuple:
        signs = self.signs()
        result = self.power()
        for operator in reversed(signs):
            result = self.node("unary", operator, result)
        return result

    def power(self) -> tuple:
        # Iterative, so that a long chain a^b^c... cannot exhaust the stack.
        parts = [([], self.primary())]
        while self.take("^"):
            signs = self.signs()
            parts.append((signs, self.primary()))
        signs, result = parts.pop()
        for next_signs, base in reversed(parts):
            for operator in reversed(signs):
                result = self.node("unary", operator, result)
            result = self.node("binary", "^", base, result)
            signs = next_signs
        return result

    def primary(self) -> tuple:
        kind, text = self.peek()
        if kind == "number":
            self.position += 1
            return self.node("number", float(text))
        if text == "(":
            self.position += 1
            self.opened()
            result = self.expression()
            self.closed()
            return result
        if kind == "name" and text not in {"and", "or", "not"}:
            self.position += 1
            callable_name = text in FUNCTIONS or text in SPECIAL_FORMS
            if self.peek()[1] == "(" and (callable_name or not self.learner):
                self.position += 1
                self.opened()
                arguments = [self.expression()]
                while self.take(","):
                    arguments.append(self.expression())
                self.closed()
                # The index of sum and the names in count and cell are not nodes.
                bare = {"sum": 1, "product": 1, "count": 1, "cell": 2}.get(text, 0)
                self.nodes -= sum(1 for item in arguments[:bare] if item[0] == "name")
                return self.node("call", text, arguments)
            return self.node("name", text)
        raise ExpressionError(f"Expected a value but found {text or 'the end'!r}.")


def parse(source: str, learner: bool = False) -> tuple:
    if learner:
        for old, new in (("−", "-"), ("×", "*"), ("·", "*"), ("⋅", "*"), ("÷", "/"), ("π", " pi ")):
            source = source.replace(old, new)
    return Parser(source, learner).parse()


# --- Names, types, and compilation --------------------------------------------------------


class Function:
    def __init__(self, keys: list[str], kind: str, body: Callable) -> None:
        self.keys, self.kind, self.body = keys, kind, body


class Scope:
    """What an expression may see. Values map a name to (environment key, type)."""

    def __init__(
        self,
        values: dict[str, tuple[str, str]] | None = None,
        functions: dict[str, Function] | None = None,
        datasets: dict[str, Any] | None = None,
    ) -> None:
        self.values = values or {}
        self.functions = functions or {}
        self.datasets = datasets or {}

    _fresh = itertools.count()

    def local(self, *names: str) -> tuple["Scope", list[str]]:
        """A scope with additional numeric local names, and their unique keys. They hide everything else."""
        keys = [f"{name}#{next(Scope._fresh)}" for name in names]
        values = self.values | {n: (k, NUMBER) for n, k in zip(names, keys)}
        functions = {n: f for n, f in self.functions.items() if n not in names}
        datasets = {n: d for n, d in self.datasets.items() if n not in names}
        return Scope(values, functions, datasets), keys


class Machine:
    """Counts operations and remembers whether a run-time limit was hit."""

    def __init__(self, budget: float = math.inf) -> None:
        self.budget = budget  # for all evaluations together
        self.used = 0
        self.total = 0
        self.allowed: float = MAX_OPERATIONS
        self.limit_hit = False

    @property
    def spent(self) -> bool:
        return self.total >= self.budget

    def tick(self) -> None:
        self.used += 1
        if self.used > self.allowed:
            raise BudgetExceeded

    def evaluate(self, code: Callable, env: dict[str, Any]) -> Any:
        self.used = 0
        self.allowed = min(MAX_OPERATIONS, self.budget - self.total)
        try:
            return code(env, self)
        except BudgetExceeded:
            self.limit_hit = True
            return None
        finally:
            self.total += self.used


def finite(function: Callable[..., float], *arguments: float) -> float | None:
    try:
        result = function(*arguments)
    except (ValueError, OverflowError, ZeroDivisionError):
        return None
    if isinstance(result, complex) or not math.isfinite(result):
        return None
    return float(result)


BINARY: dict[str, Callable[[float, float], float]] = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
    "/": lambda a, b: a / b,
    "^": math.pow,
}
COMPARE: dict[str, Callable[[float, float], bool]] = {
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
}


def compile_tree(tree: tuple, scope: Scope) -> tuple[str, Callable]:
    """Type-check a tree and return (type, code). Code is called as code(env, machine)."""
    kind = tree[0]

    def need(subtree: tuple, wanted: str) -> Callable:
        found, code = compile_tree(subtree, scope)
        if found != wanted:
            raise ExpressionError(f"Expected a {wanted} but found a {found}.")
        return code

    if kind == "number":
        value = tree[1]
        return NUMBER, lambda env, m: (m.tick(), value)[1]
    if kind == "name":
        name = tree[1]
        if name in scope.values:
            key, value_type = scope.values[name]
            return value_type, lambda env, m: (m.tick(), env[key])[1]
        if name in CONSTANTS:
            constant = CONSTANTS[name]
            return NUMBER, lambda env, m: (m.tick(), constant)[1]
        if name in {"true", "false"}:
            truth = name == "true"
            return BOOLEAN, lambda env, m: (m.tick(), truth)[1]
        if name in FUNCTIONS or name in SPECIAL_FORMS or name in scope.functions:
            raise ExpressionError(f"The function {name!r} needs arguments in parentheses.")
        if name in scope.datasets:
            raise ExpressionError(f"{name!r} is a dataset, not a value.")
        raise ExpressionError(f"Unknown name {name!r}.{_hint(name)}")
    if kind == "unary":
        negative, operand = tree[1] == "-", need(tree[2], NUMBER)

        def unary(env: dict, m: Machine) -> Any:
            m.tick()
            value = operand(env, m)
            return -value if negative and value is not None else value

        return NUMBER, unary
    if kind == "binary":
        apply, left, right = BINARY[tree[1]], need(tree[2], NUMBER), need(tree[3], NUMBER)

        def binary(env: dict, m: Machine) -> Any:
            m.tick()
            a, b = left(env, m), right(env, m)
            return None if a is None or b is None else finite(apply, a, b)

        return NUMBER, binary
    if kind == "compare":
        relation, left, right = COMPARE[tree[1]], need(tree[2], NUMBER), need(tree[3], NUMBER)

        def compare(env: dict, m: Machine) -> Any:
            m.tick()
            a, b = left(env, m), right(env, m)
            return a is not None and b is not None and relation(a, b)

        return BOOLEAN, compare
    if kind == "not":
        operand = need(tree[1], BOOLEAN)
        return BOOLEAN, lambda env, m: (m.tick(), not operand(env, m))[1]
    if kind in {"and", "or"}:
        stop, left, right = kind == "or", need(tree[1], BOOLEAN), need(tree[2], BOOLEAN)

        def logic(env: dict, m: Machine) -> Any:
            m.tick()
            return stop if left(env, m) is stop else right(env, m)

        return BOOLEAN, logic
    return _compile_call(tree[1], tree[2], scope, need)


def _hint(name: str) -> str:
    hints = {
        "log": " Use ln (base e) or log10.",
        "arcsin": " Use asin.",
        "arccos": " Use acos.",
        "arctan": " Use atan.",
    }
    return hints.get(name, "")


def _compile_call(name: str, arguments: list, scope: Scope, need: Callable) -> tuple[str, Callable]:
    count = len(arguments)

    def arity(expected: int) -> None:
        if count != expected:
            raise ExpressionError(f"{name} takes {expected} argument(s), not {count}.")

    def bare(index: int) -> str:
        if arguments[index][0] != "name":
            raise ExpressionError(f"Argument {index + 1} of {name} must be a bare name.")
        return arguments[index][1]

    if name == "if":
        arity(3)
        condition = need(arguments[0], BOOLEAN)
        kind, yes = compile_tree(arguments[1], scope)
        no = need(arguments[2], kind)

        def choose(env: dict, m: Machine) -> Any:
            m.tick()
            return yes(env, m) if condition(env, m) else no(env, m)

        return kind, choose
    if name in {"sum", "product"}:
        arity(4)
        index = bare(0)
        if not is_name(index):
            raise ExpressionError(f"{index!r} cannot be an index.")
        first, last = need(arguments[1], NUMBER), need(arguments[2], NUMBER)
        inner, (key,) = scope.local(index)
        kind, body = compile_tree(arguments[3], inner)
        if kind != NUMBER:
            raise ExpressionError(f"The last argument of {name} must be a number.")
        start, apply = (0.0, BINARY["+"]) if name == "sum" else (1.0, BINARY["*"])

        def loop(env: dict, m: Machine) -> Any:
            m.tick()
            low, high = first(env, m), last(env, m)
            if not is_integer(low) or not is_integer(high):
                return None
            if high - low + 1 > MAX_TERMS:
                m.limit_hit = True
                return None
            total: float | None = start
            for i in range(int(low), int(high) + 1):
                env[key] = float(i)
                term = body(env, m)
                total = None if term is None or total is None else finite(apply, total, term)
            return total

        return NUMBER, loop
    if name in {"count", "cell"}:
        arity(1 if name == "count" else 3)
        dataset = scope.datasets.get(bare(0))
        if dataset is None:
            raise ExpressionError(f"Unknown dataset {bare(0)!r}.")
        if name == "count":
            return NUMBER, lambda env, m: (m.tick(), float(len(dataset.rows)))[1]
        if bare(1) not in dataset.columns:
            raise ExpressionError(f"Dataset {bare(0)!r} has no column {bare(1)!r}.")
        column, row = dataset.columns.index(bare(1)), need(arguments[2], NUMBER)

        def cell(env: dict, m: Machine) -> Any:
            m.tick()
            i = row(env, m)
            if not is_integer(i) or not 1 <= i <= len(dataset.rows):
                return None
            return dataset.rows[int(i) - 1][column]

        return NUMBER, cell
    if name in FUNCTIONS:
        least, most, function = FUNCTIONS[name]
        if count < least or (most is not None and count > most):
            raise ExpressionError(f"Wrong number of arguments for {name}.")
        codes = [need(argument, NUMBER) for argument in arguments]

        def call(env: dict, m: Machine) -> Any:
            m.tick()
            values = [code(env, m) for code in codes]
            return None if None in values else finite(function, *values)

        return NUMBER, call
    if name in scope.functions:
        target = scope.functions[name]
        arity(len(target.keys))
        codes = [need(argument, NUMBER) for argument in arguments]

        def call_author(env: dict, m: Machine) -> Any:
            m.tick()
            values = [code(env, m) for code in codes]
            env.update(zip(target.keys, values))
            return target.body(env, m)

        return target.kind, call_author
    raise ExpressionError(f"Unknown function {name!r}.{_hint(name)}")


def is_integer(value: float | None) -> bool:
    return value is not None and value == math.floor(value) and abs(value) <= 2**53


def compile_expression(
    source: Any, scope: Scope, wanted: str | None = None, learner: bool = False
) -> tuple[str, Callable]:
    """Compile a YAML value: a number, a boolean, or an expression string."""
    if isinstance(source, bool):
        kind, code = BOOLEAN, lambda env, m: source
    elif isinstance(source, (int, float)):
        value = float(source)
        kind, code = NUMBER, lambda env, m: value
    else:
        kind, code = compile_tree(parse(source, learner), scope)
    if wanted is not None and kind != wanted:
        raise ExpressionError(f"Expected a {wanted} but found a {kind}.")
    return kind, code


def evaluate(source: Any, values: dict[str, Any] | None = None, learner: bool = False) -> Any:
    """Evaluate one expression with numeric or boolean values for its free names."""
    values = values or {}
    scope = Scope({n: (n, BOOLEAN if isinstance(v, bool) else NUMBER) for n, v in values.items()})
    _, code = compile_expression(source, scope, NUMBER if learner else None, learner)
    env = {n: v if isinstance(v, bool) or v is None else float(v) for n, v in values.items()}
    return Machine().evaluate(code, env)
