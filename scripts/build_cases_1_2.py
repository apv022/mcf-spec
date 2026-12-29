#!/usr/bin/env python3
"""Regenerate the JSON files in conformance/1.2.

Expected expression values come from the mpmath formulas written beside each case (50
digits, rounded to binary64), not from the reference evaluator, so the two check each
other. Model trajectories come from a plain Runge-Kutta loop over Python lambdas, for the
same reason. Needs mpmath; the committed files do not.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import mpmath
from mpmath import mp, mpf

OUTPUT = Path(__file__).resolve().parents[1] / "conformance/1.2"
mp.dps = 50
U = "undefined"
X = {"x": 2}
AB = {"a": 7, "b": -3, "x": 0.5, "on": True}

# id, source, values, expected (a string is an mpmath formula over the same names).
VALUES: list[tuple[str, Any, dict[str, Any], Any]] = [
    # Numbers and constants
    ("integer", "42", {}, "42"),
    ("leading-point", ".5", {}, "mpf('0.5')"),
    ("trailing-point", "3.", {}, "3"),
    ("exponent", "1.5e-3", {}, "mpf('1.5e-3')"),
    ("exponent-capital-plus", "2E+2", {}, "200"),
    ("pi", "pi", {}, "pi"),
    ("euler", "e", {}, "e"),
    ("yaml-number", 0.25, {}, "mpf('0.25')"),
    ("yaml-boolean", True, {}, True),
    ("whitespace", " \t 1 +\n 2 ", {}, "3"),
    ("true", "true", {}, True),
    ("case-sensitive-names", "R - r", {"R": 5, "r": 2}, "3"),
    ("name-with-underscore-digit", "x_0 + v2", {"x_0": 1, "v2": 2}, "3"),
    ("smallest-subnormal-is-defined", "5e-324 > 0", {}, True),
    ("underflow-is-zero", "1e-200*1e-200", {}, "0"),
    # Precedence and associativity
    ("add-multiply", "2 + 3*4", {}, "14"),
    ("subtract-left", "10 - 4 - 3", {}, "3"),
    ("divide-left", "100/10/5", {}, "2"),
    ("divide-multiply-left", "12/3*2", {}, "8"),
    ("parentheses", "(2 + 3)*4", {}, "20"),
    ("power-right", "2^3^2", {}, "512"),
    ("power-left-grouped", "(2^3)^2", {}, "64"),
    ("minus-power", "-x^2", X, "-4"),
    ("minus-power-grouped", "(-x)^2", X, "4"),
    ("power-negative-exponent", "2^-1", {}, "mpf('0.5')"),
    ("power-negative-exponent-chain", "2^-x^2", X, "mpf(2)**-4"),
    ("power-signs-in-exponent", "2^-+-1", {}, "2"),
    ("multiply-negative", "3*-2", {}, "-6"),
    ("double-minus", "5 - -2", {}, "7"),
    ("many-signs", "--+-x", X, "-2"),
    ("divide-power", "8/2^2", {}, "2"),
    ("compare-after-arithmetic", "1 + 1 == 2", {}, True),
    ("not-binds-looser-than-compare", "not 1 > 2", {}, True),
    ("and-before-or", "true or true and false", {}, True),
    ("or-grouped", "(true or true) and false", {}, False),
    ("not-before-and", "not false and false", {}, False),
    ("not-not", "not not on", AB, True),
    # Functions
    ("sin", "sin(1)", {}, "sin(1)"),
    ("cos", "cos(1)", {}, "cos(1)"),
    ("tan", "tan(1)", {}, "tan(1)"),
    ("sec", "sec(1)", {}, "1/cos(1)"),
    ("csc", "csc(1)", {}, "1/sin(1)"),
    ("cot", "cot(1)", {}, "cos(1)/sin(1)"),
    ("asin", "asin(0.5)", {}, "pi/6"),
    ("acos", "acos(0.5)", {}, "pi/3"),
    ("atan", "atan(2)", {}, "atan(2)"),
    ("atan2-second-quadrant", "atan2(1, -1)", {}, "3*pi/4"),
    ("atan2-third-quadrant", "atan2(-1, -1)", {}, "-3*pi/4"),
    ("atan2-origin", "atan2(0, 0)", {}, "0"),
    ("sinh", "sinh(1)", {}, "sinh(1)"),
    ("cosh", "cosh(1)", {}, "cosh(1)"),
    ("tanh", "tanh(0.5)", {}, "tanh(mpf('0.5'))"),
    ("exp", "exp(-2)", {}, "exp(-2)"),
    ("ln", "ln(10)", {}, "log(10)"),
    ("log10", "log10(1000)", {}, "3"),
    ("log2", "log2(10)", {}, "log(10)/log(2)"),
    ("sqrt", "sqrt(2)", {}, "sqrt(2)"),
    ("cbrt-negative", "cbrt(-8)", {}, "-2"),
    ("abs", "abs(b)", AB, "3"),
    ("sign-negative", "sign(b)", AB, "-1"),
    ("sign-zero", "sign(0)", {}, "0"),
    ("floor-negative", "floor(-2.5)", {}, "-3"),
    ("ceil-negative", "ceil(-2.5)", {}, "-2"),
    ("trunc-negative", "trunc(-2.5)", {}, "-2"),
    ("round-half-up", "round(2.5)", {}, "3"),
    ("round-half-negative", "round(-2.5)", {}, "-3"),
    ("round-below-half", "round(0.49999999999999994)", {}, "0"),
    ("round-down", "round(-1.4)", {}, "-1"),
    ("min-three", "min(3, b, a)", AB, "-3"),
    ("max-many", "max(1, 2, 9, 4, 5)", {}, "9"),
    ("mod-positive", "mod(7, 3)", {}, "1"),
    ("mod-negative-dividend", "mod(-7, 3)", {}, "2"),
    ("mod-negative-divisor", "mod(7, -3)", {}, "-2"),
    ("mod-both-negative", "mod(-7, -3)", {}, "-1"),
    ("mod-exact", "mod(-6, 3)", {}, "0"),
    ("mod-fraction", "mod(5.5, 2)", {}, "mpf('1.5')"),
    ("hypot", "hypot(3, 4)", {}, "5"),
    ("hypot-large", "hypot(3e200, 4e200)", {}, "mpf('5e200')"),
    ("clamp-low", "clamp(-5, 0, 1)", {}, "0"),
    ("clamp-high", "clamp(5, 0, 1)", {}, "1"),
    ("clamp-crossed-bounds", "clamp(5, 3, 1)", {}, "1"),
    ("nested-calls", "sqrt(abs(cos(pi)))", {}, "1"),
    ("identity", "sin(x)^2 + cos(x)^2", AB, "1"),
    # Powers
    ("zero-to-zero", "0^0", {}, "1"),
    ("negative-integer-power", "(-2)^3", {}, "-8"),
    ("fractional-power", "2^0.5", {}, "sqrt(2)"),
    ("large-power", "1.0001^10000", {}, "mpf(1.0001)**10000"),
    # Comparisons and logic
    ("less-equal", "2 <= 2", {}, True),
    ("greater", "2 > 2", {}, False),
    ("not-equal", "a != b", AB, True),
    ("binary-fractions", "0.1 + 0.2 == 0.3", {}, False),
    ("logic-with-parameter", "on and x < 1", AB, True),
    ("in-interval", "0 < x and x < 1", AB, True),
    # if
    ("if-true", "if(x < 1, 10, 20)", AB, "10"),
    ("if-false", "if(x > 1, 10, 20)", AB, "20"),
    ("if-lazy", "if(x > 1, 1/0, 5)", AB, "5"),
    ("if-boolean", "if(on, x > 1, true)", AB, False),
    ("if-nested", "if(a < 0, -1, if(a == 0, 0, 1))", AB, "1"),
    ("if-in-arithmetic", "2*if(on, 3, 4) + 1", AB, "7"),
    # sum and product
    ("sum-squares", "sum(i, 1, 10, i^2)", {}, "385"),
    ("sum-empty", "sum(i, 5, 4, i)", {}, "0"),
    ("product-empty", "product(i, 5, 4, i)", {}, "1"),
    ("factorial", "product(k, 1, 10, k)", {}, "factorial(10)"),
    ("sum-negative-range", "sum(i, -2, 2, i*i)", {}, "10"),
    ("sum-nested", "sum(i, 1, 4, sum(j, 1, i, i*j))", {}, "sum(i*j for i in range(1,5) for j in range(1,i+1))"),
    ("sum-index-hides-name", "sum(x, 1, 3, x) + x", AB, "mpf('6.5')"),
    ("sum-index-hides-outer-index", "sum(i, 1, 3, sum(i, 1, 2, i))", {}, "9"),
    ("sum-bounds-see-outer-name", "sum(a, 1, a, 1)", AB, "7"),
    ("sum-taylor", "sum(n, 0, 12, x^n/product(k, 1, n, k))", AB, "sum(mpf('0.5')**n/factorial(n) for n in range(13))"),
    ("sum-order", "sum(k, 1, 1000, 1/k)", {}, "sum(mpf(1)/k for k in range(1,1001))"),
    ("riemann-midpoint", "sum(i, 1, 100, sin((i - 0.5)*pi/100))*pi/100", {}, "sum(sin((i-mpf('0.5'))*pi/100) for i in range(1,101))*pi/100"),
    ("sum-at-term-limit", "sum(i, 1, 10000, 1)", {}, "10000"),
    # Undefined
    ("divide-by-zero", "1/0", {}, U),
    ("zero-by-zero", "0/0", {}, U),
    ("sqrt-negative", "sqrt(-1)", {}, U),
    ("ln-zero", "ln(0)", {}, U),
    ("ln-negative", "ln(-1)", {}, U),
    ("asin-outside", "asin(1.5)", {}, U),
    ("overflow-exp", "exp(1000)", {}, U),
    ("overflow-multiply", "1e200*1e200", {}, U),
    ("negative-base-fraction", "(-8)^(1/3)", {}, U),
    ("zero-negative-power", "0^-1", {}, U),
    ("mod-zero", "mod(5, 0)", {}, U),
    ("cot-zero", "cot(0)", {}, U),
    ("undefined-times-zero", "0*(1/0)", {}, U),
    ("undefined-to-zero", "(1/0)^0", {}, U),
    ("undefined-in-min", "min(1, 0/0)", {}, U),
    ("undefined-in-sum", "sum(i, -1, 1, 1/i)", {}, U),
    ("undefined-equal-itself", "1/0 == 1/0", {}, False),
    ("undefined-not-equal", "1/0 != 1", {}, False),
    ("undefined-less", "ln(-1) < 0", {}, False),
    ("not-undefined-comparison", "not (1/0 > 0)", {}, True),
    ("if-chosen-undefined", "if(true, 1/0, 5)", {}, U),
    ("if-undefined-condition-operand", "if(1/0 > 0, 1, 2)", {}, "2"),
    ("sum-fractional-bound", "sum(i, 1, 2.5, i)", {}, U),
    ("sum-undefined-bound", "sum(i, 1, 1/0, i)", {}, U),
    ("sum-over-term-limit", "sum(i, 1, 10001, 1)", {}, U),
    ("huge-operation-count", "sum(i, 1, 10000, sum(j, 1, 10000, i*j))", {}, U),
]

INVALID: list[tuple[str, str, dict[str, Any]]] = [
    ("empty", "", {}),
    ("blank", "   ", {}),
    ("unfinished", "1 +", {}),
    ("unclosed", "(1 + 2", {}),
    ("extra-parenthesis", "1 + 2)", {}),
    ("empty-parentheses", "()", {}),
    ("chained-comparison", "0 < x < 1", X),
    ("single-equals", "x = 2", X),
    ("double-star", "x**2", X),
    ("percent", "5 % 2", {}),
    ("implicit-number-name", "2x", X),
    ("implicit-parentheses", "2(x + 1)", X),
    ("implicit-names", "x x", X),
    ("variable-as-function", "x(3)", X),
    ("two-numbers", "1 2", {}),
    ("unknown-name", "y + 1", X),
    ("wrong-case", "PI", {}),
    ("host-name-constructor", "constructor", {}),
    ("host-name-tostring", "toString(1)", {}),
    ("leading-underscore", "_x", {}),
    ("member-access", "x.y", X),
    ("index", "x[0]", X),
    ("string", "'a'", {}),
    ("semicolon", "1; 2", {}),
    ("unicode-minus", "3 − 2", {}),
    ("log-is-ambiguous", "log(10)", {}),
    ("unknown-function", "foo(1)", {}),
    ("function-without-call", "sin + 1", {}),
    ("no-arguments", "sin()", {}),
    ("too-many-arguments", "sin(1, 2)", {}),
    ("min-one-argument", "min(1)", {}),
    ("trailing-comma", "max(1, 2,)", {}),
    ("if-two-arguments", "if(true, 1)", {}),
    ("if-number-condition", "if(1, 2, 3)", {}),
    ("if-mixed-branches", "if(true, 1, false)", {}),
    ("add-boolean", "true + 1", {}),
    ("compare-booleans", "true == false", {}),
    ("not-number", "not 1", {}),
    ("and-number", "1 and true", {}),
    ("negate-boolean", "-true", {}),
    ("function-of-boolean", "abs(true)", {}),
    ("sum-of-boolean", "sum(i, 1, 2, i > 1)", {}),
    ("sum-index-expression", "sum(1, 1, 2, 3)", {}),
    ("sum-index-reserved", "sum(e, 1, 2, e)", {}),
    ("sum-index-in-bound", "sum(i, 1, i, 1)", {}),
    ("sum-index-outside", "sum(i, 1, 2, i) + i", {}),
    ("number-too-large", "1e999", {}),
    ("name-too-long", "a" * 33, {}),
    ("infinity", "Infinity", {}),
    ("count-without-dataset", "count(d)", {}),
    ("keyword-as-value", "and", {}),
]

CONTEXT_CASES: list[dict[str, Any]] = [
    {
        "id": "definitions-in-order",
        "definitions": [{"id": "a", "expression": 3}, {"id": "b", "expression": "a^2"}],
        "source": "a + b",
        "expected": 12,
    },
    {
        "id": "author-function",
        "values": {"k": 2},
        "definitions": [{"id": "f", "arguments": ["x"], "expression": "k*x + 1"}],
        "source": "f(f(3))",
        "expected": 15,
    },
    {
        "id": "argument-hides-parameter",
        "values": {"x": 100},
        "definitions": [{"id": "f", "arguments": ["x"], "expression": "x + 1"}],
        "source": "f(1) + x",
        "expected": 102,
    },
    {
        "id": "function-scope-is-lexical",
        "values": {"a": 10},
        "definitions": [{"id": "f", "arguments": ["x"], "expression": "a*x"}],
        "source": "sum(a, 1, 3, f(a))",
        "expected": 60,
    },
    {
        "id": "two-argument-function",
        "definitions": [{"id": "g", "arguments": ["x", "y"], "expression": "x - 2*y"}],
        "source": "g(10, 3) - g(3, 10)",
        "expected": 21,
    },
    {
        "id": "boolean-definition",
        "values": {"x": 3},
        "definitions": [{"id": "big", "expression": "x > 2"}],
        "source": "if(big, 1, 0)",
        "expected": 1,
    },
    {
        "id": "boolean-function",
        "definitions": [{"id": "even", "arguments": ["n"], "expression": "mod(n, 2) == 0"}],
        "source": "sum(i, 1, 10, if(even(i), i, 0))",
        "expected": 30,
    },
    {
        "id": "undefined-definition-unused",
        "definitions": [{"id": "bad", "expression": "1/0"}],
        "source": "if(true, 4, bad)",
        "expected": 4,
    },
    {
        "id": "undefined-definition-used",
        "definitions": [{"id": "bad", "expression": "1/0"}],
        "source": "bad + 1",
        "expected": U,
    },
    {
        "id": "definition-wrong-arity",
        "definitions": [{"id": "f", "arguments": ["x"], "expression": "x"}],
        "source": "f(1, 2)",
        "invalid": True,
    },
    {
        "id": "definition-function-as-value",
        "definitions": [{"id": "f", "arguments": ["x"], "expression": "x"}],
        "source": "f + 1",
        "invalid": True,
    },
    {
        "id": "definition-value-as-function",
        "definitions": [{"id": "a", "expression": 1}],
        "source": "a(1)",
        "invalid": True,
    },
    {
        "id": "dataset-count-and-cell",
        "datasets": [{"id": "d", "columns": ["t", "v"], "rows": [[1, 10], [2, 20], [3, 60]]}],
        "source": "sum(i, 1, count(d), cell(d, v, i))/count(d)",
        "expected": 30,
    },
    {
        "id": "dataset-cell-row-zero",
        "datasets": [{"id": "d", "columns": ["v"], "rows": [[1]]}],
        "source": "cell(d, v, 0)",
        "expected": U,
    },
    {
        "id": "dataset-cell-missing",
        "datasets": [{"id": "d", "columns": ["v"], "rows": [[1], [None]]}],
        "source": "cell(d, v, 2)",
        "expected": U,
    },
    {
        "id": "dataset-unknown-column",
        "datasets": [{"id": "d", "columns": ["v"], "rows": [[1]]}],
        "source": "cell(d, w, 1)",
        "invalid": True,
    },
    {
        "id": "dataset-as-value",
        "datasets": [{"id": "d", "columns": ["v"], "rows": [[1]]}],
        "source": "d + 1",
        "invalid": True,
    },
]

LIMIT_CASES: list[dict[str, Any]] = [
    {"id": "nodes-500", "source": "-" + "+".join(["1"] * 250), "expected": 248},
    {"id": "nodes-501", "source": "--" + "+".join(["1"] * 250), "limit": True},
    {"id": "parentheses-64", "source": "(" * 64 + "1" + ")" * 64, "expected": 1},
    {"id": "parentheses-65", "source": "(" * 65 + "1" + ")" * 65, "limit": True},
    {"id": "characters-2000", "source": "1" + " " * 1999, "expected": 1},
    {"id": "characters-2001", "source": "1" + " " * 2000, "limit": True},
    {"id": "call-parentheses-count", "source": "abs(" * 65 + "1" + ")" * 65, "limit": True},
]

LEARNER: list[tuple[str, str, dict[str, Any], Any]] = [
    ("number-name", "2x", X, "4"),
    ("number-name-power", "2x^2", X, "8"),
    ("number-parentheses", "3(x + 1)", X, "9"),
    ("parentheses-parentheses", "(x + 1)(x - 1)", X, "3"),
    ("name-parentheses", "x(x + 1)", X, "6"),
    ("name-space-name", "x y", {"x": 3, "y": 4}, "12"),
    ("number-function", "2sin(x)", X, "2*sin(2)"),
    ("function-function", "sin(x)cos(x)", X, "sin(2)*cos(2)"),
    ("function-power-name", "sin(x)^2 x", X, "2*sin(2)**2"),
    ("half-x", "1/2x", X, "1"),
    ("divide-parentheses", "1/(2x)", X, "mpf('0.25')"),
    ("minus-juxtaposed", "-2x", X, "-4"),
    ("power-then-name", "e^2x", X, "2*e**2"),
    ("power-grouped", "e^(2x)", X, "e**4"),
    ("number-then-e", "2e", X, "2*e"),
    ("scientific", "2e3x", X, "4000"),
    ("constant-parentheses", "pi(x + 1)", X, "3*pi"),
    ("multiply-negative", "x*-1", X, "-2"),
    ("subtract-not-multiply", "x -1", X, "1"),
    ("unicode-minus", "x − 5", X, "-3"),
    ("unicode-times-dot", "2·x×3", X, "12"),
    ("unicode-divide", "x÷4", X, "mpf('0.5')"),
    ("unicode-pi", "2πx", X, "4*pi"),
    ("three-factors", "2 x sqrt(x) ", X, "4*sqrt(2)"),
    ("sum-form", "sum(k, 1, 3, k x)", X, "12"),
    ("undefined", "1/(x - 2)", X, U),
    ("name-then-number", "x2", X, None),
    ("name-space-number", "x 2", X, None),
    ("parentheses-number", "(x + 1)2", X, None),
    ("two-numbers", "2 3", X, None),
    ("joined-names", "xy", {"x": 3, "y": 4}, None),
    ("function-without-parentheses", "sin x", X, None),
    ("function-power", "sin^2(x)", X, None),
    ("log", "log(x)", X, None),
    ("equation", "y = 2x", X, None),
    ("boolean-result", "x > 1", X, None),
    ("tex", "\\frac{1}{2}", X, None),
    ("decimal-comma", "2,5", X, None),
    ("bars", "|x|", X, None),
]


def number(value: Any) -> Any:
    if value is None or isinstance(value, bool) or value == U:
        return value
    value = float(value)
    return int(value) if value == int(value) and abs(value) < 1e15 else value


def expected(formula: Any, values: dict[str, Any]) -> Any:
    if not isinstance(formula, str) or formula == U:
        return formula
    names = {n: getattr(mpmath, n) for n in "sin cos tan atan sinh cosh tanh exp log sqrt factorial pi e".split()}
    names |= {"mpf": mpf} | {k: mpf(v) for k, v in values.items() if not isinstance(v, bool)}
    return number(mpf(eval(formula, {"__builtins__": {"sum": sum, "range": range}} | names)))  # noqa: S307


def expression_cases() -> dict[str, Any]:
    authored = [
        {"id": i, "source": s, "values": v, "expected": expected(f, v)} for i, s, v, f in VALUES
    ]
    authored += [{"id": i, "source": s, "values": v, "invalid": True} for i, s, v in INVALID]
    learner = [
        {"id": i, "source": s, "values": v}
        | ({"invalid": True} if f is None else {"expected": expected(f, v)})
        for i, s, v, f in LEARNER
    ]
    return {
        "about": "Section 27. 'expected' is a number, a boolean, or \"undefined\"; numbers agree within "
        "abs(a - b) <= 1e-12 + 1e-9*abs(b). 'invalid' means MCF_EXPRESSION_INVALID for authored source and an "
        "invalid response for learner source. 'limit' means MCF_FIGURE_LIMIT_EXCEEDED. 'values' gives numeric "
        "or boolean names; 'definitions' and 'datasets' are as in a figure.",
        "authored": authored,
        "context": CONTEXT_CASES,
        "limits": LIMIT_CASES,
        "learner": learner,
    }


# --- Models -----------------------------------------------------------------------------


def runge_kutta(rate: Any, y: list[float], h: float, steps: int, stop: Any = None) -> tuple[str, list]:
    path = []
    for n in range(steps + 1):
        t = n * h
        path.append([t, *y])
        if stop and stop(t, y):
            return "stopped", path
        if n == steps:
            return "complete", path
        k1 = rate(t, y)
        k2 = rate(t + h / 2, [a + (h / 2) * k for a, k in zip(y, k1)])
        k3 = rate(t + h / 2, [a + (h / 2) * k for a, k in zip(y, k2)])
        k4 = rate(t + h, [a + h * k for a, k in zip(y, k3)])
        y = [a + (h / 6) * (p + 2 * q + 2 * r + s) for a, p, q, r, s in zip(y, k1, k2, k3, k4)]
    raise AssertionError


def iterate(step: Any, y: list[float], h: float, steps: int) -> tuple[str, list]:
    path = [[0.0, *y]]
    for n in range(steps):
        y = step(n * h, y)
        path.append([(n + 1) * h, *y])
    return "complete", path


def model_case(name: str, figure: dict[str, Any], result: tuple[str, list], every: int, **more: Any) -> dict:
    status, path = result
    rows = sorted({*range(0, len(path), every), len(path) - 1})
    return {
        "id": name,
        **more,
        "figure": figure,
        "status": status,
        "points": len(path),
        "samples": [{"n": n, "values": path[n]} for n in rows],
    }


def parameter(name: str, value: float) -> dict[str, Any]:
    return {"id": name, "label": name, "value": value, "minimum": -1000, "maximum": 1000}


def figure(parameters: dict[str, float], time: tuple[float, float], state: list, **more: Any) -> dict:
    change = more.pop("change", "rate")
    stop = more.pop("stop", None)
    model: dict[str, Any] = {"time": {"end": time[0], "step": time[1]}}
    model["state"] = [{"id": i, "initial": a, change: b} for i, a, b in state]
    if stop:
        model["stop"] = stop
    if parameters:
        more["parameters"] = [parameter(k, v) for k, v in parameters.items()]
    return {
        "id": "case",
        "description": "Conformance case.",
        **more,
        "model": model,
        "views": [{"type": "table", "columns": [{"label": "i", "expression": "i"}], "repeat": {"index": "i", "from": 1, "to": 1}}],
    }


def model_cases() -> dict[str, Any]:
    harmonic = figure({"k": 4}, (10, 0.01), [("x", 1, "v"), ("v", 0, "-k*x")])
    decay = figure({"k": 0.5}, (4, 0.5), [("N", "100", "-k*N")])
    damped = figure(
        {"m": 2, "k": 10, "c": 0.8, "x0": 0.3},
        (8, 0.02),
        [("x", "x0", "v"), ("v", 0, "force/m")],
        definitions=[{"id": "force", "expression": "-k*x - c*v"}],
    )
    prey = figure(
        {}, (20, 0.05), [("a", 10, "1.1*a - 0.4*a*b"), ("b", 10, "0.1*a*b - 0.4*b")]
    )
    driven = figure({}, (5, 0.1), [("q", 0, "sin(2*t) - q")])
    logistic = figure({"r": 3.2}, (50, 1), [("p", 0.2, "r*p*(1 - p)")], change="next")
    swap = figure({}, (3, 1), [("a", 1, "b"), ("b", 2, "a + b")], change="next")
    clock = figure({}, (2, 0.5), [("s", 0, "s + t")], change="next")
    ball = figure(
        {"v0": 20, "angle": 0.8},
        (10, 0.01),
        [("x", 0, "v0*cos(angle)"), ("y", 0, "vy"), ("vy", "v0*sin(angle)", -9.81)],
        stop="y < 0",
    )
    at_start = figure({}, (1, 0.1), [("y", 0, 1)], stop="y <= 0")
    blowup = figure({}, (2, 1), [("y", 4, "sqrt(y - 10*t)")])
    fraction = figure({}, (0.3, 0.1), [("y", 0, 1)])
    damped_rate = lambda t, y: [y[1], (-10 * y[0] - 0.8 * y[1]) / 2]  # noqa: E731
    cases = [
        model_case("harmonic", harmonic, runge_kutta(lambda t, y: [y[1], -4 * y[0]], [1.0, 0.0], 0.01, 1000), 100),
        model_case(
            "harmonic-changed-parameter", harmonic,
            runge_kutta(lambda t, y: [y[1], -9 * y[0]], [1.0, 0.0], 0.01, 1000), 250, parameters={"k": 9},
        ),
        model_case("decay-coarse-step", decay, runge_kutta(lambda t, y: [-0.5 * y[0]], [100.0], 0.5, 8), 1,
                   note="The coarse step makes the method visible: the exact value at t = 4 is 13.5335..."),
        model_case("damped-with-definition", damped, runge_kutta(damped_rate, [0.3, 0.0], 0.02, 400), 50),
        model_case(
            "predator-prey", prey,
            runge_kutta(lambda t, y: [1.1 * y[0] - 0.4 * y[0] * y[1], 0.1 * y[0] * y[1] - 0.4 * y[1]], [10.0, 10.0], 0.05, 400), 50,
        ),
        model_case("time-in-rate", driven, runge_kutta(lambda t, y: [math.sin(2 * t) - y[0]], [0.0], 0.1, 50), 10),
        model_case("logistic-map", logistic, iterate(lambda t, y: [3.2 * y[0] * (1 - y[0])], [0.2], 1, 50), 5),
        model_case("map-is-simultaneous", swap, iterate(lambda t, y: [y[1], y[0] + y[1]], [1.0, 2.0], 1, 3), 1),
        model_case("map-uses-current-time", clock, iterate(lambda t, y: [y[0] + t], [0.0], 0.5, 4), 1),
        model_case(
            "stop-below-ground", ball,
            runge_kutta(
                lambda t, y: [20 * math.cos(0.8), y[2], -9.81],
                [0.0, 0.0, 20 * math.sin(0.8)], 0.01, 1000, lambda t, y: y[1] < 0,
            ), 50,
        ),
        model_case("stop-at-start", at_start, ("stopped", [[0.0, 0.0]]), 1),
        {
            "id": "undefined-ends-run", "figure": blowup, "status": "undefined", "points": 1,
            "samples": [{"n": 0, "values": [0, 4]}],
            "note": "A middle stage needs the square root of a negative number, so point 1 is undefined.",
        },
        model_case("grid-times-are-products", fraction, runge_kutta(lambda t, y: [1.0], [0.0], 0.1, 3), 1),
    ]
    return {
        "about": "Section 30. 'values' is [t, state...] at grid point n. States agree within "
        "1e-9 + 1e-7*abs(value); status and the number of points are exact.",
        "cases": cases,
    }


# --- Limits -----------------------------------------------------------------------------


def limit_cases() -> dict[str, Any]:
    line = {"type": "line", "x": 0}

    def diagram(*marks: dict, **more: Any) -> dict[str, Any]:
        view = {"type": "diagram", "extent": {"x": [0, 1], "y": [0, 1]}, "marks": list(marks or [line])}
        return {"id": "f", "description": "Limit case.", **more, "views": [view]}

    def view(**fields: Any) -> dict[str, Any]:
        return {"id": "f", "description": "Limit case.", "views": [fields]}

    def model(end: float, rate: Any, count: int = 1) -> dict[str, Any]:
        states = [{"id": f"s{i}", "initial": 0, "rate": rate} for i in range(1, count + 1)]
        return {"time": {"end": end, "step": 1}, "state": states}

    def repeat(first: Any, last: Any) -> dict[str, Any]:
        return line | {"repeat": {"index": "i", "from": first, "to": last}}

    numbers = lambda n: [{"id": f"p{i}", "label": "p", "value": 0, "minimum": 0, "maximum": 1} for i in range(n)]  # noqa: E731
    constants = lambda n: [{"id": f"c{i}", "expression": 1} for i in range(n)]  # noqa: E731
    slow = "sum(i, 1, 2000, sin(i))"
    table = {"columns": [{"label": "n", "expression": "n"}], "repeat": {"index": "n", "from": 1, "to": 500}}
    ticks = lambda value: view(type="plot", x={"minimum": 0, "maximum": 50, "ticks": value}, y={"minimum": 0, "maximum": 1}, marks=[line])  # noqa: E731
    heavy = [{"id": "d", "expression": "sum(i, 1, 9999, sin(i))"}]
    called = [{"id": "d", "arguments": ["x"], "expression": "sum(i, 1, 9999, sin(i*x))"}]
    cases = [
        ("parameters-24", True, diagram(parameters=numbers(24))),
        ("parameters-25", False, diagram(parameters=numbers(25))),
        ("definitions-64", True, diagram(definitions=constants(64))),
        ("definitions-65", False, diagram(definitions=constants(65))),
        ("datasets-9", False, diagram(datasets=[{"id": f"d{i}", "columns": ["u"], "rows": [[1]]} for i in range(9)])),
        ("dataset-columns-33", False, diagram(datasets=[{"id": "d", "columns": [f"c{i}" for i in range(33)], "rows": [[1] * 33]}])),
        ("observations-25", False, diagram(definitions=constants(1), observations=["c0"] * 25)),
        ("choices-25", False, diagram(parameters=[{"id": "p", "label": "p", "type": "choice", "value": 1, "choices": [{"value": i, "label": "x"} for i in range(25)]}])),
        ("views-9", False, diagram() | {"views": diagram()["views"] * 9}),
        ("marks-100", True, diagram(*[line] * 100)),
        ("marks-101", False, diagram(*[line] * 101)),
        ("repeat-500", True, diagram(repeat(1, 500))),
        ("repeat-501", False, diagram(repeat(0, 500))),
        ("view-copies-2000", True, diagram(*[repeat(1, 500)] * 4)),
        ("view-copies-2001", False, diagram(*[repeat(1, 500)] * 4, repeat(1, 1))),
        ("table-rows-501", False, view(type="table", **(table | {"repeat": {"index": "n", "from": 0, "to": 500}}))),
        ("table-columns-13", False, view(type="table", **(table | {"columns": table["columns"] * 13}))),
        ("points-201", False, diagram({"type": "polyline", "points": [[0, 0]] * 201})),
        ("flow-nodes-101", False, view(type="flow", nodes=[{"id": f"n{i}", "text": "n"} for i in range(101)], edges=[])),
        ("flow-edges-201", False, view(type="flow", nodes=[{"id": "n", "text": "n"}], edges=[{"from": "n", "to": "n"}] * 201)),
        ("timeline-events-201", False, view(type="timeline", events=[{"id": f"n{i}", "at": i, "date": "d", "title": "n"} for i in range(201)])),
        ("circuit-components-201", False, view(type="circuit", components=[{"type": "node", "at": [0, 0]}] * 201)),
        ("states-24", True, diagram(model=model(1, 1, 24))),
        ("states-25", False, diagram(model=model(1, 1, 25))),
        ("time-steps-20001", False, diagram(model=model(20001, 1))),
        ("run-operations", False, diagram(model=model(2000, slow))),
        ("tick-spacing-100", True, ticks(0.5)),
        ("tick-spacing-over-100", False, ticks(0.001)),
        ("tick-list-101", False, ticks([{"value": i / 4, "label": "x"} for i in range(101)])),
        ("naming-a-definition-costs-one", True, diagram(definitions=heavy, observations=[{"label": "a", "expression": "sum(i, 1, 1000, d)"}])),
        ("calling-a-definition-costs-its-work", False, diagram(definitions=called, observations=[{"label": "a", "expression": "sum(i, 1, 1000, d(i))"}])),
        ("loop-terms-in-definition", False, diagram(definitions=[{"id": "a", "expression": "sum(i, 1, 10001, i)"}])),
        ("operations-in-definition", False, diagram(definitions=[{"id": "a", "expression": "sum(i, 1, 5000, sum(j, 1, 5000, i*j))"}])),
        ("exponential-definitions", False, diagram(definitions=[{"id": "f0", "arguments": ["x"], "expression": "x + 1"}] + [{"id": f"f{i}", "arguments": ["x"], "expression": f"f{i - 1}(x) + f{i - 1}(x)"} for i in range(1, 40)] + [{"id": "a", "expression": "f39(1)"}])),
        ("expression-too-long-in-mark", False, diagram({"type": "line", "x": "1" + " " * 2000})),
    ]
    return {
        "about": "Section 35. One figure per case. An invalid one gives exactly MCF_FIGURE_LIMIT_EXCEEDED. "
        "Limits on file and fence size and on dataset rows are not included, because of their size.",
        "cases": [{"id": i, "valid": v, "figure": f} for i, v, f in cases],
    }


def write(name: str, value: Any) -> None:
    # One case per line keeps the files small and reviewable.
    lines = []
    for key, items in value.items():
        if isinstance(items, list):
            body = ",\n".join("  " + json.dumps(item, ensure_ascii=False) for item in items)
            lines.append(f" {json.dumps(key)}: [\n{body}\n ]")
        else:
            lines.append(f" {json.dumps(key)}: {json.dumps(items, ensure_ascii=False)}")
    text = "{\n" + ",\n".join(lines) + "\n}\n"
    (OUTPUT / name).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    write("expression-cases.json", expression_cases())
    write("model-cases.json", model_cases())
    write("limit-cases.json", limit_cases())
