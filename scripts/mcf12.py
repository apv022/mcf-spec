"""Reference semantics for the additions of MCF 1.2-rc.1.

Figures, simulations, worked examples, question evaluation, feature detection,
normalized blocks, and the 1.1 downlevel writer, as defined in
versions/1.2-rc.1/spec/MCF.md. Section numbers in comments refer to that document.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote
from typing import Any, Callable

import yaml
from jsonschema import Draft202012Validator
from markdown_it import MarkdownIt

import check_conformance as base
import mcf_expression as mx
from mcf_expression import BOOLEAN, NUMBER, ExpressionError, ExpressionLimit, Machine, Scope

VERSION = "1.2-rc.1"
ROOT = base.ROOT
SCHEMAS = ROOT / "schemas/1.2"
Fault = tuple[str, str]  # (code, message)

with open(ROOT / "conformance/1.2/limits.yaml", encoding="utf-8") as _limits:
    LIMITS: dict[str, int] = yaml.safe_load(_limits)

OBJECTIVE = {
    "multiple_choice", "multiple_select", "true_false", "numeric", "short_answer",
    "matching", "ordering", "expression", "matrix", "manipulative",
}  # fmt: skip
QUESTION_TYPES = OBJECTIVE | {"essay", "open_response", "observation", "code"}
VIEW_TYPES = {"plot", "diagram", "space", "flow", "timeline", "circuit", "table"}
PLANE_MARKS = {
    "function", "parametric", "area", "contour", "vector_field", "data", "trajectory", "point",
    "segment", "arrow", "line", "polyline", "polygon", "circle", "ellipse", "arc", "rectangle",
    "angle", "text", "image",
}  # fmt: skip
SPACE_MARKS = {"surface", "curve", "trajectory", "point", "segment", "arrow", "polygon", "text"}
MARK_TYPES = {"plot": PLANE_MARKS, "diagram": PLANE_MARKS, "space": SPACE_MARKS}


# --- YAML (Section 4) -------------------------------------------------------------------


class Loader(base.MCFLoader):
    """The 1.1 loader with the exact scalar rules of 1.2."""


Loader.yaml_implicit_resolvers = {}
for _tag, _pattern, _first in (
    ("null", r"^(?:null|~|)$", ["n", "~", ""]),
    ("bool", r"^(?:true|false)$", ["t", "f"]),
    ("int", r"^[-+]?[0-9]+$", list("-+0123456789")),
    ("float", r"^[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?$", list("-+.0123456789")),
    # YAML's own spellings of non-finite numbers are recognized in order to be rejected.
    ("float", r"^(?:[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$", list("-+.")),
    ("merge", r"^<<$", ["<"]),
):
    Loader.add_implicit_resolver(f"tag:yaml.org,2002:{_tag}", re.compile(_pattern), _first)


def _number(loader: Loader, node: yaml.Node) -> int | float:
    text = loader.construct_scalar(node)
    try:
        value = float(text) if node.tag.endswith("float") else int(text, 10)
        finite = math.isfinite(float(value))
    except (ValueError, OverflowError):
        finite = False
    if not finite:
        raise yaml.constructor.ConstructorError(None, None, f"{text[:20]!r} is no finite number", node.start_mark)
    return value


def _other_tag(loader: Loader, node: yaml.Node) -> Any:
    raise yaml.constructor.ConstructorError(None, None, f"the tag {node.tag!r} is not allowed", node.start_mark)


Loader.yaml_constructors = {
    tag: build
    for tag, build in Loader.yaml_constructors.items()
    if tag and tag.rpartition(":")[2] in {"str", "bool", "null", "seq", "map"}
}
Loader.add_constructor("tag:yaml.org,2002:int", _number)
Loader.add_constructor("tag:yaml.org,2002:float", _number)
Loader.add_constructor(None, _other_tag)


def load(text: str) -> Any:
    return yaml.load(text, Loader=Loader)


# --- Schemas ----------------------------------------------------------------------------


@lru_cache(maxsize=None)
def schema(name: str) -> Draft202012Validator:
    document = json.loads((SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(
        document, registry=base.schema_registry(), format_checker=base.FORMAT_CHECKER
    )


def schema_errors(name: str, value: Any) -> list[Any]:
    return sorted(schema(name).iter_errors(value), key=lambda e: [str(p) for p in e.absolute_path])


# --- Figures (Sections 28 to 30) ----------------------------------------------------------


class Dataset:
    def __init__(self, columns: list[str], rows: list[list[float | None]]) -> None:
        self.columns, self.rows = columns, rows


def parse_csv(text: str, columns: list[str]) -> list[list[float | None]]:
    """The CSV profile of Section 28.5. Raises ValueError."""
    if text.startswith("\ufeff"):
        raise ValueError("a byte-order mark is not allowed")
    if '"' in text:
        raise ValueError("quoting is not supported")
    lines = text.replace("\r\n", "\n").split("\n")
    while lines and not lines[-1].strip(" \t"):
        lines.pop()
    if not lines or "\r" in text.replace("\r\n", ""):
        raise ValueError("the file is empty or has lone carriage returns")
    cells = [[field.strip(" \t") for field in line.split(",")] for line in lines]
    header = cells[0]
    for column in columns:
        if header.count(column) != 1:
            raise ValueError(f"column {column!r} must occur exactly once in the header")
    rows = []
    for number, row in enumerate(cells[1:], start=2):
        if len(row) != len(header):
            raise ValueError(f"line {number} has {len(row)} fields instead of {len(header)}")
        values: list[float | None] = []
        for column in columns:
            field = row[header.index(column)]
            if not field:
                values.append(None)
            elif re.fullmatch(rf"[+-]?{mx.NUMBER_PATTERN}", field) and math.isfinite(float(field)):
                values.append(float(field))
            else:
                raise ValueError(f"line {number}: {field!r} is not a number")
        rows.append(values)
    return rows


class Run:
    """The result of a model (Section 30.2)."""

    def __init__(self, status: str, points: list[tuple[float, dict[str, float]]], limit: bool) -> None:
        self.status, self.points, self.limit = status, points, limit


class Resources:
    """How a figure reaches files and assets of its package."""

    def __init__(
        self, root: Path | None = None, assets: dict[str, str] | None = None, folder: tuple[str, ...] = ()
    ) -> None:
        self.root, self.assets = root, assets or {}
        self.folder = folder  # of the file that contains the rich content

    def resolve(self, target: str) -> tuple[Path | None, list[Fault]]:
        if target.startswith("asset:"):
            source = self.assets.get(target[6:])
            if source is None:
                return None, [("MCF_ASSET_REFERENCE_UNRESOLVED", f"Unknown asset {target!r}.")]
        else:
            source = target
            if not base.is_safe_path(source):
                code = "MCF_PATH_TRAVERSAL" if ".." in source.split("/") else "MCF_PATH_INVALID"
                return None, [(code, f"Unsafe path {source!r}.")]
        if self.root is None or not (self.root / source).is_file():
            return None, [("MCF_FILE_MISSING", f"Missing {source!r}.")]
        return self.root / source, []

    def check_rich(self, texts: Any) -> list[Fault]:
        """Images, media, and links in rich content (Sections 5.2 and 12), from `self.folder`."""
        faults: list[Fault] = []
        for target in (target for text in leaves(texts) if isinstance(text, str) for target in rich_targets(text)):
            if target.startswith("asset:"):
                faults += self.resolve(target)[1]
                continue
            target = unquote(re.split(r"[?#]", target)[0])
            if not target or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:|//", target):
                continue
            inside: list[str] = []
            for part in [*self.folder, *target.split("/")]:
                if part == ".." and not inside:
                    faults.append(("MCF_PATH_TRAVERSAL", f"{target!r} leaves the package."))
                    break
                if part == "..":
                    inside.pop()
                elif part not in {"", "."}:
                    inside.append(part)
            else:
                faults += self.resolve("/".join(inside))[1]
        return faults


def rich_targets(text: str) -> list[str]:
    """Targets of links and images; `@[video](x)` contains a link. Formulas and code are skipped."""
    text = re.sub(r"(`+).*?\1|\$\$.*?\$\$|(?<!\\)\$\S(?:.*?\S)??(?<!\\)\$(?![0-9])",
                  lambda m: m[0] if m[1] else "", text, flags=re.DOTALL)  # fmt: skip
    if "]" not in text:
        return []
    inline = [child for token in MARKDOWN.parse(text) for child in token.children or []]
    return [str(t.attrs.get("href") or t.attrs.get("src")) for t in inline if t.type in {"link_open", "image"}]


def pick(value: Any, *keys: str) -> list[Any]:
    """The values of some keys in one mapping or in each mapping of a list."""
    items = value if isinstance(value, list) else [value]
    return [item[key] for item in items if isinstance(item, dict) for key in keys if key in item]


def rich_of_figure(data: dict[str, Any]) -> list[Any]:
    fallback, model = data.get("fallback", {}), data.get("model", {})
    texts = pick(data, "title", "caption") + pick(fallback, "text", "table")
    texts += pick(data.get("parameters"), "label")
    texts += [pick(choices, "label") for choices in pick(data.get("parameters"), "choices")]
    texts += pick(data.get("definitions"), "label") + pick(data.get("observations"), "label")
    texts += pick(model.get("time"), "label") + pick(model.get("state"), "label")
    for view in data["views"]:
        texts += pick(view, "title") + pick(view.get("columns"), "label")
        for key in ("marks", "nodes", "events", "components"):
            texts += pick(view.get(key), "detail")
    return texts


def rich_of_question(question: dict[str, Any]) -> list[Any]:
    texts = pick(question, "prompt", "hint", "explanation", "row_labels", "column_labels")
    for key in ("options", "premises", "responses", "items", "checks", "feedback_cases", "columns", "tests"):
        texts += pick(question.get(key), "text", "feedback", "label", "description")
    return texts


class Figure:
    """A figure that passed validation, ready to evaluate."""

    def __init__(self, data: dict[str, Any], datasets: dict[str, Dataset]) -> None:
        self.data = data
        self.parameters = {p["id"]: p for p in data.get("parameters", [])}
        self.model = data.get("model")
        self.states = [s["id"] for s in self.model["state"]] if self.model else []
        values = {
            name: (name, BOOLEAN if p.get("type") == "boolean" else NUMBER)
            for name, p in self.parameters.items()
        }
        self.initial_scope = Scope(dict(values), {}, datasets)
        if self.model:
            values |= {name: (name, NUMBER) for name in ["t", *self.states]}
        self.scope = Scope(values, {}, datasets)
        self.definitions: list[tuple[str, Callable, bool]] = []  # (name, code, time-dependent)
        self.time_dependent = {"t", *self.states} if self.model else set()
        self.machine = Machine()

    def define(self, item: dict[str, Any]) -> None:
        name = item["id"]
        scope, keys = self.scope.local(*item.get("arguments", []))
        kind, code = mx.compile_expression(item["expression"], scope)
        moving = isinstance(item["expression"], str) and bool(
            free_names(mx.parse(item["expression"]), set(item.get("arguments", [])))
            & self.time_dependent
        )
        if moving:
            self.time_dependent.add(name)
        targets = [self.scope] if moving else [self.scope, self.initial_scope]
        for target in targets:
            if keys:
                target.functions[name] = mx.Function(keys, kind, code)
            else:
                target.values[name] = (name, kind)
        if not keys:
            self.definitions.append((name, code, moving))

    # Evaluation

    def settings(self, changes: dict[str, Any] | None = None) -> dict[str, Any]:
        env = {name: p["value"] for name, p in self.parameters.items()} | (changes or {})
        return {n: v if isinstance(v, bool) else float(v) for n, v in env.items()}

    def apply_definitions(self, env: dict[str, Any], moving: bool) -> None:
        for name, code, time_dependent in self.definitions:
            if time_dependent == moving:
                env[name] = self.machine.evaluate(code, env)

    def run(self, parameters: dict[str, Any] | None = None) -> Run:
        """Section 30.2, with classical Runge-Kutta in exactly the stated form."""
        assert self.model is not None
        time, states = self.model["time"], self.model["state"]
        h = float(time["step"])
        steps = round_half_up(time["end"] / h)
        compiled = lambda source, scope, kind=NUMBER: mx.compile_expression(source, scope, kind)[1]  # noqa: E731
        initial = [compiled(s["initial"], self.initial_scope) for s in states]
        discrete = "next" in states[0]
        change = [compiled(s["next" if discrete else "rate"], self.scope) for s in states]
        stop = compiled(self.model.get("stop", False), self.scope, BOOLEAN)
        machine = self.machine = Machine(LIMITS["run_operations"])
        env = self.settings(parameters)
        self.apply_definitions(env, moving=False)

        def at(t: float, y: list[float]) -> dict[str, Any]:
            env["t"] = t
            env.update(zip(self.states, y))
            self.apply_definitions(env, moving=True)
            return env

        def slope(t: float, y: list[float | None]) -> list[float | None]:
            if None in y:
                return [None] * len(y)
            here = at(t, y)
            return [machine.evaluate(code, here) for code in change]

        def moved(y: list[float], factor: float, k: list[float | None]) -> list[float | None]:
            return [None if d is None else real(a + factor * d) for a, d in zip(y, k)]

        points: list[tuple[float, dict[str, float]]] = []
        y: list[Any] = [machine.evaluate(code, env) for code in initial]
        for n in range(steps + 1):
            if machine.spent:
                return Run("limit", [], True)
            if None in y:
                return Run("undefined", points, machine.limit_hit)
            t = n * h
            points.append((t, dict(zip(self.states, y))))
            if machine.evaluate(stop, at(t, y)):
                return Run("stopped", points, machine.limit_hit)
            if n == steps:
                break
            if discrete:
                y = slope(t, y)
                continue
            k1 = slope(t, y)
            k2 = slope(t + h / 2, moved(y, h / 2, k1))
            k3 = slope(t + h / 2, moved(y, h / 2, k2))
            k4 = slope(t + h, moved(y, h, k3))
            y = [
                None if None in (a, b, c, d) else real(x + (h / 6) * (a + 2 * b + 2 * c + d))
                for x, a, b, c, d in zip(y, k1, k2, k3, k4)
            ]
        return Run("complete", points, machine.limit_hit)

    def environment(
        self, parameters: dict[str, Any] | None = None, cursor: float | None = None, end: bool = False
    ) -> dict[str, Any]:
        """Values of every figure-level name at the cursor or in the end state (Section 30.4)."""
        env = self.settings(parameters)
        run = self.run(parameters) if self.model else None
        self.machine = Machine()
        self.apply_definitions(env, moving=False)
        if run is not None:
            if cursor is None:
                cursor = self.model["time"].get("cursor", 0)
            index = min(round_half_up(cursor / self.model["time"]["step"]), len(run.points) - 1)
            t, states = run.points[-1 if end else index] if run.points else (None, {})
            env["t"] = t
            env.update({name: states.get(name) for name in self.states})
            self.apply_definitions(env, moving=True)
            self.machine.limit_hit |= run.limit
        return env

    def value(self, source: Any, env: dict[str, Any], *locals_: tuple[str, float]) -> Any:
        scope, keys = self.scope.local(*(name for name, _ in locals_))
        _, code = mx.compile_expression(source, scope)
        return self.machine.evaluate(code, env | dict(zip(keys, (v for _, v in locals_))))

    def copies(self, repeat: dict[str, Any] | None, env: dict[str, Any]) -> list[list[tuple[str, float]]]:
        """The local index of each copy (Section 29.1); [[]] without repeat."""
        if repeat is None:
            return [[]]
        first, last = self.value(repeat["from"], env), self.value(repeat["to"], env)
        if not mx.is_integer(first) or not mx.is_integer(last):
            return []
        if last - first + 1 > LIMITS["repeat_copies"]:
            self.machine.limit_hit = True
            return []
        return [[(repeat["index"], float(i))] for i in range(int(first), int(last) + 1)]


def round_half_up(value: float) -> int:
    """`round` of Section 27.5; Python's own rounds halves to even."""
    return int(mx.FUNCTIONS["round"][2](value))


def real(value: float) -> float | None:
    return value if math.isfinite(value) else None


def free_names(tree: tuple, bound: set[str]) -> set[str]:
    """Names a tree uses, both values and called functions, minus local ones."""
    kind = tree[0]
    if kind == "name":
        return {tree[1]} - bound
    if kind == "call":
        name, arguments = tree[1], tree[2]
        if name in {"sum", "product"} and arguments and arguments[0][0] == "name":
            inner = bound | {arguments[0][1]}
            return set().union(
                *(free_names(a, bound) for a in arguments[1:3]),
                *(free_names(a, inner) for a in arguments[3:]),
            )
        skip = {"count": 1, "cell": 2}.get(name, 0)
        return {name}.union(*(free_names(a, bound) for a in arguments[skip:]))
    return set().union(*(free_names(part, bound) for part in tree[1:] if isinstance(part, tuple)))


# Fields of marks that hold numeric expressions, and those that see the mark variable.
COORDINATES = {
    "function": ["expression", "domain"],
    "parametric": ["x", "y", "domain"],
    "area": ["expression", "to", "domain"],
    "contour": ["expression"],
    "vector_field": ["x", "y"],
    "data": ["x", "y"],
    "trajectory": ["x", "y", "z"],
    "point": ["x", "y", "z"],
    "segment": ["from", "to"],
    "arrow": ["from", "to"],
    "line": ["x", "y", "through", "slope"],
    "polyline": ["points"],
    "polygon": ["points"],
    "circle": ["center", "radius"],
    "ellipse": ["center", "rx", "ry", "rotation"],
    "arc": ["center", "radius", "start", "end"],
    "rectangle": ["from", "to"],
    "angle": ["vertex", "from", "to"],
    "text": ["at"],
    "image": ["from", "to"],
    "surface": ["expression", "domain"],
    "curve": ["x", "y", "z", "domain"],
}


def mark_locals(mark: dict[str, Any], field: str, datasets: dict[str, Dataset]) -> list[str]:
    """Local names, besides the repeat index, that one field of a mark can see."""
    kind = mark["type"]
    if kind in {"function", "area"} and field in {"expression", "to"}:
        return [mark.get("variable", "x")]
    if kind in {"parametric", "curve"} and field in {"x", "y", "z"}:
        return [mark["variable"]]
    if kind in {"contour", "vector_field"} or (kind == "surface" and field == "expression"):
        return ["x", "y"]
    if kind == "data" and field in {"x", "y"}:
        return datasets[mark["dataset"]].columns
    return []


def leaves(value: Any) -> list[Any]:
    if isinstance(value, dict):
        return [leaf for item in value.values() for leaf in leaves(item)]
    if isinstance(value, list):
        return [leaf for item in value for leaf in leaves(item)]
    return [value]


class Broken:
    """A figure with faults. `parameters` is None when its shape is wrong."""

    def __init__(self, parameters: list[dict[str, Any]] | None = None) -> None:
        self.parameters = None if parameters is None else {p["id"]: p for p in parameters}


def check_figure(data: dict[str, Any], resources: Resources) -> tuple[Figure | Broken, list[Fault]]:
    """Validate one figure in the stages of Section 37.1."""
    # Stage 2: types.
    faults: list[Fault] = []
    views = data.get("views")
    for view in views if isinstance(views, list) else []:
        if not isinstance(view, dict) or not isinstance(view.get("type"), str):
            continue
        if view["type"] not in VIEW_TYPES:
            faults.append(("MCF_FIGURE_VIEW_UNSUPPORTED", f"Unknown view type {view['type']!r}."))
            continue
        marks = view.get("marks")
        for mark in marks if view["type"] in MARK_TYPES and isinstance(marks, list) else []:
            kind = mark.get("type") if isinstance(mark, dict) else None
            if isinstance(kind, str) and kind not in MARK_TYPES[view["type"]]:
                faults.append(
                    ("MCF_FIGURE_VIEW_UNSUPPORTED", f"A {view['type']} has no mark {kind!r}.")
                )
    if faults:
        return Broken(), faults
    # Stage 3: shape.
    faults = figure_sizes(data)
    damaged: set[tuple[Any, ...]] = set()  # parts that the schema refuses
    for error in schema_errors("figure", data):
        faults.append((figure_part(error.absolute_path), error.message))
        damaged.add(tuple(error.absolute_path)[:2])
    faults += figure_shape(data, damaged)
    if faults:
        return Broken(), faults
    # Stage 4: identity and references.
    broken = Broken(data.get("parameters", []))
    faults = figure_references(data)
    repeated = any(code == "MCF_ID_DUPLICATE" for code, _ in faults)
    datasets: dict[str, Dataset] = {}
    for item in data.get("datasets", []):
        if "rows" in item:
            datasets[item["id"]] = Dataset(
                item["columns"], [[None if v is None else float(v) for v in row] for row in item["rows"]]
            )
            continue
        path, found = resources.resolve(item["source"])
        faults += found
        if path is None:
            continue
        if path.stat().st_size > LIMITS["csv_bytes"]:
            faults.append(("MCF_FIGURE_LIMIT_EXCEEDED", "The CSV file is too large."))
            continue
        try:
            rows = parse_csv(path.read_bytes().decode("utf-8"), item["columns"])
            datasets[item["id"]] = Dataset(item["columns"], rows)
        except ValueError as exc:
            faults.append(("MCF_DATASET_INVALID", f"{item['source']}: {exc}."))
    if sum(len(d.rows) for d in datasets.values()) > LIMITS["dataset_rows"]:
        faults.append(("MCF_FIGURE_LIMIT_EXCEEDED", "Too many dataset rows."))
    images = [m["source"] for v in data["views"] for m in v.get("marks", []) if m["type"] == "image"]
    if "image" in data.get("fallback", {}):
        images.append(data["fallback"]["image"])
    for image in images:
        faults += resources.resolve(image)[1]
    faults += resources.check_rich(rich_of_figure(data))
    if not repeated:
        faults += boolean_observations(data, datasets)
    if faults:
        return broken, faults
    # Stage 5: expressions.
    figure = Figure(data, datasets)
    faults = figure_expressions(figure)
    if faults:
        return broken, faults
    # Stage 6: initial evaluation.
    faults = initial_evaluation(figure)
    return (broken if faults else figure), faults


def figure_part(path: Any) -> str:
    first = next(iter(path), None)
    return {"model": "MCF_MODEL_INVALID", "datasets": "MCF_DATASET_INVALID"}.get(
        first, "MCF_FIGURE_FIELDS_INVALID"
    )


def figure_sizes(data: dict[str, Any]) -> list[Fault]:
    faults: list[Fault] = []

    def limit(value: Any, key: str) -> None:
        if isinstance(value, list) and len(value) > LIMITS[key]:
            faults.append(("MCF_FIGURE_LIMIT_EXCEEDED", f"More than {LIMITS[key]} {key}."))

    def items(value: Any) -> list[dict[str, Any]]:
        return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []

    for key in ("parameters", "definitions", "datasets", "observations", "views"):
        limit(data.get(key), key)
    for parameter in items(data.get("parameters")):
        limit(parameter.get("choices"), "choices")
    for dataset in items(data.get("datasets")):
        limit(dataset.get("columns"), "dataset_columns")
        limit(dataset.get("rows"), "dataset_rows")
    for view in items(data.get("views")):
        limit(view.get("marks"), "marks")
        limit(view.get("nodes"), "flow_nodes")
        limit(view.get("edges"), "flow_edges")
        limit(view.get("events"), "timeline_events")
        limit(view.get("components"), "circuit_components")
        limit(view.get("columns"), "table_columns")
        for mark in items(view.get("marks")):
            limit(mark.get("points"), "points")
        for axis in (view.get("x"), view.get("y")) if view.get("type") == "plot" else ():
            axis = axis if isinstance(axis, dict) else {}
            limit(axis.get("ticks"), "axis_ticks")
            spacing, low, high = (axis.get(k) for k in ("ticks", "minimum", "maximum"))
            if all(map(is_number, (spacing, low, high))) and spacing > 0:
                if (high - low) / spacing > LIMITS["axis_ticks"]:
                    faults.append(("MCF_FIGURE_LIMIT_EXCEEDED", "Too many ticks."))
    if isinstance(data.get("model"), dict):
        limit(data["model"].get("state"), "states")
    return faults


def figure_shape(data: dict[str, Any], damaged: set[tuple[Any, ...]]) -> list[Fault]:
    """Rules of Sections 28 to 30 that compare fields, for the parts that the schema accepts."""
    faults: list[Fault] = []

    def sound(key: str) -> list[dict[str, Any]]:
        items = data.get(key, []) if (key,) not in damaged else []
        return [item for i, item in enumerate(items) if (key, i) not in damaged]

    def names(key: str) -> list[Any]:
        items = data.get(key) if isinstance(data.get(key), list) else []
        return [item.get("id") for item in items if isinstance(item, dict)]

    def bad(message: str, code: str = "MCF_FIGURE_FIELDS_INVALID") -> None:
        faults.append((code, message))

    def ordered(low: float, high: float, what: str) -> None:
        if not low < high:
            bad(f"{what}: the lower bound must be below the upper bound.")

    parameters = {p["id"]: p for p in sound("parameters")}
    suspect = set(map(str, names("parameters"))) - set(parameters)
    for parameter in sound("parameters"):
        message = parameter_fault(parameter)
        if message:
            bad(message)
    model = data.get("model") if isinstance(data.get("model"), dict) else {}
    if "time" in model and ("model", "time") not in damaged:
        end, step = model["time"]["end"], model["time"]["step"]
        steps = round_half_up(end / step) if end / step < 1e15 else 10**15
        if steps > LIMITS["time_steps"]:
            bad("Too many time steps.", "MCF_FIGURE_LIMIT_EXCEEDED")
        elif steps < 1 or abs(steps * step - end) > 1e-9 * end:
            bad("end must be a whole multiple of step.", "MCF_MODEL_INVALID")
        if model["time"].get("cursor", 0) > end:
            bad("cursor lies after end.", "MCF_MODEL_INVALID")
    if "t" in pick(model.get("state"), "id"):
        bad("The name t is the model time.", "MCF_MODEL_INVALID")
    if "model" in data:
        if "t" in names("parameters") + names("definitions"):
            bad("The name t is the model time.")
        if "t" in names("datasets"):
            bad("The name t is the model time.", "MCF_DATASET_INVALID")
    for dataset in sound("datasets"):
        if any(len(row) != len(dataset["columns"]) for row in dataset.get("rows", [])):
            bad("Every row needs one entry per column.", "MCF_DATASET_INVALID")
    for view in sound("views"):
        kind = view["type"]
        if kind in {"plot", "space"}:
            for axis in ("x", "y", "z") if kind == "space" else ("x", "y"):
                ordered(view[axis]["minimum"], view[axis]["maximum"], f"Axis {axis}")
        if kind == "diagram":
            for axis in ("x", "y"):
                ordered(*view["extent"][axis], f"Extent {axis}")
        for event in view.get("events", []):
            if "range" in event:
                ordered(event["range"]["from"], event["range"]["to"], f"Event {event['id']}")
        for component in view.get("components", []):
            if "from" in component:
                (a, b), (c, d) = component["from"], component["to"]
                if (a == c) == (b == d):
                    bad("from and to of a component must differ in exactly one coordinate.")
        log = kind == "plot" and any(view[a].get("scale") == "log" for a in ("x", "y"))
        for mark in view.get("marks", []):
            if mark["type"] == "trajectory" and "model" not in data:
                bad("A trajectory needs a model.")
            if mark["type"] in {"contour", "vector_field"} and log:
                bad(f"{mark['type']} needs linear axes.")
            levels = mark.get("levels", [])
            if any(a >= b for a, b in zip(levels, levels[1:])):
                bad("Contour levels must increase.")
            for axis in mark.get("drag", []):
                name = mark[axis].strip() if isinstance(mark[axis], str) else None
                if name in suspect:
                    continue
                if name not in parameters or parameters[name].get("type", "number") != "number":
                    bad("A dragged coordinate must be the bare name of a number parameter.")
    table = data["fallback"].get("table") if "fallback" in data and not any(path[:1] == ("fallback",) for path in damaged) else None
    if table and any(len(row) != len(table["columns"]) for row in table["rows"]):
        bad("Every fallback row needs one entry per column.")
    return faults


def settable(parameter: dict[str, Any], value: Any, on_grid: bool = True) -> bool:
    """Whether a parameter accepts a value (Section 28.2)."""
    kind = parameter.get("type", "number")
    if kind == "boolean" or isinstance(value, bool):
        return kind == "boolean" and isinstance(value, bool)
    if not isinstance(value, (int, float)):
        return False
    if kind == "choice":
        return any(choice["value"] == value for choice in parameter["choices"])
    low, high = parameter["minimum"], parameter["maximum"]
    if not low <= value <= high:
        return False
    if not on_grid:
        return True
    step = parameter.get("step", (high - low) / 100)
    near = low + round((value - low) / step) * step
    slack = 1e-9 * (high - low)
    return any(abs(value - v) <= slack for v in (near, high, parameter["value"]))


def parameter_fault(parameter: dict[str, Any]) -> str | None:
    kind, name = parameter.get("type", "number"), parameter["id"]
    if kind == "number":
        low, high = parameter["minimum"], parameter["maximum"]
        if not low < high or parameter.get("step", 0) > high - low:
            return f"Parameter {name}: minimum must be below maximum and step must fit between them."
    if kind == "choice":
        values = [choice["value"] for choice in parameter["choices"]]
        if len(values) != len(set(values)):
            return f"Parameter {name}: choice values must differ."
    if not settable(parameter, parameter["value"]):
        return f"Parameter {name}: the initial value is not allowed."
    return None


def figure_references(data: dict[str, Any]) -> list[Fault]:
    faults: list[Fault] = []

    def unique(names: list[str], what: str) -> None:
        for name in sorted({n for n in names if names.count(n) > 1}):
            faults.append(("MCF_ID_DUPLICATE", f"{what} {name!r} occurs more than once."))

    states = [s["id"] for s in data["model"]["state"]] if "model" in data else []
    declared = [x["id"] for k in ("parameters", "definitions", "datasets") for x in data.get(k, [])]
    unique(declared + states, "The name")
    unique([v["id"] for v in data["views"] if "id" in v], "View")
    datasets = {d["id"] for d in data.get("datasets", [])}

    def unresolved(what: str) -> None:
        faults.append(("MCF_FIGURE_REFERENCE_UNRESOLVED", f"{what} does not resolve."))

    for view in data["views"]:
        for key in ("marks", "nodes", "events", "components"):
            unique([item["id"] for item in view.get(key, []) if "id" in item], f"{key} ID")
        nodes = {node["id"] for node in view.get("nodes", [])}
        for edge in view.get("edges", []):
            for end in (edge["from"], edge["to"]):
                if end not in nodes:
                    unresolved(f"Flow node {end!r}")
        for mark in view.get("marks", []):
            if mark["type"] == "data" and mark["dataset"] not in datasets:
                unresolved(f"Dataset {mark['dataset']!r}")
    readable = {p["id"] for p in data.get("parameters", []) if p.get("type") != "boolean"}
    readable |= {d["id"] for d in data.get("definitions", []) if "arguments" not in d}
    readable |= {"t", *states} if states else set()
    for item in data.get("observations", []):
        if isinstance(item, str) and item not in readable:
            unresolved(f"Observation {item!r}")
    return faults


def boolean_observations(data: dict[str, Any], datasets: dict[str, Dataset]) -> list[Fault]:
    """Observations that name a boolean definition. Needs unique names (Section 28.6)."""
    figure = Figure(data, datasets)
    for item in data.get("definitions", []):
        try:
            figure.define(item)
        except (ExpressionError, ExpressionLimit):
            pass  # its own fault is reported with the expressions, its type is not known
    return [
        ("MCF_FIGURE_REFERENCE_UNRESOLVED", f"{item!r} is not a number.")
        for item in data.get("observations", [])
        if isinstance(item, str) and figure.scope.values.get(item, (item, NUMBER))[1] != NUMBER
        and item not in {p["id"] for p in data.get("parameters", [])}
    ]


def attempt(faults: list[Fault], action: Callable[[], Any], where: str) -> None:
    try:
        action()
    except ExpressionError as exc:
        faults.append(("MCF_EXPRESSION_INVALID", f"{where}: {exc}"))
    except ExpressionLimit as exc:
        faults.append(("MCF_FIGURE_LIMIT_EXCEEDED", f"{where}: {exc}"))


def figure_expressions(figure: Figure) -> list[Fault]:
    faults: list[Fault] = []
    data = figure.data

    def check(source: Any, scope: Scope, kind: str, where: str) -> None:
        attempt(faults, lambda: mx.compile_expression(source, scope, kind), where)

    for item in data.get("definitions", []):
        attempt(faults, lambda: figure.define(item), f"definition {item['id']}")
        if faults:
            return faults  # Later definitions may depend on this one.
    if figure.model:
        for state in figure.model["state"]:
            check(state["initial"], figure.initial_scope, NUMBER, f"initial of {state['id']}")
            change = "next" if "next" in state else "rate"
            check(state[change], figure.scope, NUMBER, f"{change} of {state['id']}")
        check(figure.model.get("stop", False), figure.scope, BOOLEAN, "stop")
    for item in data.get("observations", []):
        if isinstance(item, dict):
            check(item["expression"], figure.scope, NUMBER, "observation")
    for number, view in enumerate(data["views"], start=1):
        for item in [*view.get("marks", []), *view.get("components", []), view]:
            where = f"view {number}, {item['type']}"
            index = []
            if "repeat" in item:
                index = [item["repeat"]["index"]]
                for bound in ("from", "to"):
                    check(item["repeat"][bound], figure.scope, NUMBER, f"{where} repeat")
            outer = figure.scope.local(*index)[0]
            if item is view:
                for column in view["columns"] if view["type"] == "table" else []:
                    check(column["expression"], outer, NUMBER, where)
                continue
            for field, kind in (("when", BOOLEAN), ("closed", BOOLEAN), ("value", NUMBER)):
                if field in item:
                    check(item[field], outer, kind, f"{where} {field}")
            for field in COORDINATES.get(item["type"], []) if "marks" in view else []:
                if field in item:
                    names = mark_locals(item, field, figure.scope.datasets)
                    for leaf in leaves(item[field]):
                        check(leaf, outer.local(*names)[0], NUMBER, f"{where} {field}")
    return faults


def initial_evaluation(figure: Figure) -> list[Fault]:
    data = figure.data
    limit = [("MCF_FIGURE_LIMIT_EXCEEDED", "A limit is exceeded with the authored values.")]
    if figure.model:
        run = figure.run()
        if run.limit:
            return limit
        if not run.points:
            return [("MCF_MODEL_INVALID", "A state is undefined at the start.")]
    env = figure.environment()
    for item in data.get("observations", []):
        if isinstance(item, dict):
            figure.value(item["expression"], env)
    for view in data["views"]:
        copies = 0
        for item in [*view.get("marks", []), view]:
            if "repeat" in item:
                copies += len(figure.copies(item["repeat"], env))
        if copies > LIMITS["view_copies"]:
            return limit
    return limit if figure.machine.limit_hit else []


def evaluate_mark(
    figure: Figure,
    view_index: int,
    mark_index: int,
    parameters: dict[str, Any] | None = None,
    cursor: float | None = None,
    samples: list[dict[str, float]] | None = None,
) -> list[dict[str, Any]]:
    """The numeric fields of every copy that exists; the content of the mark suite.

    Fields that see a mark variable are evaluated once per sample; `data` once per
    row; `trajectory` at every point of the run up to the cursor.
    """
    mark = figure.data["views"][view_index]["marks"][mark_index]
    env = figure.environment(parameters, cursor)
    result = []
    for index in figure.copies(mark.get("repeat"), env):
        if not figure.value(mark.get("when", True), env, *index):
            continue
        copy: dict[str, Any] = {"index": index[0][1]} if index else {}
        for field in [*COORDINATES[mark["type"]], "value"]:
            if field not in mark:
                continue
            names = mark_locals(mark, field, figure.scope.datasets) if field != "value" else []

            def nested(value: Any, where: dict[str, Any], extra: list[tuple[str, float]]) -> Any:
                if isinstance(value, dict):
                    return {k: nested(v, where, extra) for k, v in value.items()}
                if isinstance(value, list):
                    return [nested(v, where, extra) for v in value]
                return figure.value(value, where, *index, *extra)

            if mark["type"] == "data" and names:
                rows = figure.scope.datasets[mark["dataset"]].rows
                copy[field] = [nested(mark[field], env, list(zip(names, row))) for row in rows]
            elif mark["type"] == "trajectory" and field != "value":
                run, path = figure.run(parameters), []
                for t, states in run.points:
                    if t > env["t"]:
                        break
                    here = figure.settings(parameters)
                    figure.apply_definitions(here, moving=False)
                    here |= {"t": t, **states}
                    figure.apply_definitions(here, moving=True)
                    path.append(nested(mark[field], here, []))
                copy[field] = path
            elif names:
                copy[field] = [
                    nested(mark[field], env, [(n, s[n]) for n in names]) for s in samples or []
                ]
            else:
                copy[field] = nested(mark[field], env, [])
        result.append(copy)
    return result


def parse_label(text: str) -> list[dict[str, str]]:
    """Label text (Section 28.8) as runs of base, sub, and sup."""
    pattern = re.compile(
        r"(?P<mark>[_^])(?:\{(?P<group>(?:\\[_^{}\\]|[^}\\])*)\}|(?P<single>[^{}_^\\\s]))"
        r"|\\(?P<escape>[_^{}\\])|(?P<plain>.)",
        re.DOTALL,
    )
    runs: list[dict[str, str]] = []
    joinable = False
    for match in pattern.finditer(text):
        if match["mark"]:
            content = match["single"] or re.sub(r"\\([_^{}\\])", r"\1", match["group"] or "")
            if content:
                runs.append({"text": content, "script": "sub" if match["mark"] == "_" else "sup"})
                joinable = False
            continue
        character = match["escape"] or match["plain"]
        if joinable:
            runs[-1]["text"] += character
        else:
            runs.append({"text": character, "script": "base"})
        joinable = True
    return runs


# --- Questions (Sections 14 and 32) -------------------------------------------------------

DEFAULT_TOLERANCE = {"absolute": 1e-9, "relative": 1e-6}
PRIMES = [2, 3, 5, 7, 11, 13, 17, 19]
WHITE_SPACE = "\t\n\v\f\r \x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000"
SPACES_RE = re.compile(f"[{WHITE_SPACE}]+")
NOT_BLANK_RE = re.compile(f"[^{WHITE_SPACE}]")


class InvalidResponse(Exception):
    """A response that cannot be evaluated; not a wrong answer."""


def decimal(value: float) -> Fraction:
    """The number that is written for a binary64 value: 0.1 is one tenth."""
    return Fraction(repr(float(value)))


def matches(value: float, expected: float, tolerance: Any) -> bool:
    """Section 32.3."""
    if not isinstance(tolerance, dict):
        tolerance = {"absolute": tolerance}
    difference = abs(decimal(value) - decimal(expected))
    return (
        difference == 0
        or ("absolute" in tolerance and difference <= decimal(tolerance["absolute"]))
        or ("relative" in tolerance and difference <= decimal(tolerance["relative"]) * abs(decimal(expected)))
    )


def candidate_points(variables: list[dict[str, Any]]) -> list[dict[str, float]]:
    """Section 32.4."""
    if not variables:
        return [{}]
    points = []
    for k in range(1, 33):
        point = {}
        for variable, prime in zip(variables, PRIMES):
            m = 0.5 + k * math.sqrt(prime)
            u = m - math.floor(m)
            low, high = variable["minimum"], variable["maximum"]
            if variable.get("integer"):
                point[variable["id"]] = float(low + math.floor((high - low + 1) * u))
            else:
                point[variable["id"]] = low + (high - low) * u
        points.append(point)
    return points


def usable_points(question: dict[str, Any]) -> list[tuple[dict[str, float], float]]:
    variables = question.get("variables", [])
    pairs = ((p, mx.evaluate(question["answer"], p)) for p in candidate_points(variables))
    return [(point, value) for point, value in pairs if value is not None]


def expression_correct(question: dict[str, Any], response: str) -> bool:
    tolerance = question.get("tolerance", DEFAULT_TOLERANCE)
    constant = question.get("equivalence") == "constant"
    extra = {"C": 0.0} if constant and all(v["id"] != "C" for v in question["variables"]) else {}
    offset = None
    correct = True
    # Evaluate at every point, so that an invalid response is found in any case.
    for point, expected in usable_points(question):
        value = mx.evaluate(response, point | extra, learner=True)
        if value is None:
            return False
        if constant:
            offset = value - expected if offset is None else offset
            value -= offset
        correct = correct and matches(value, expected, tolerance)
    return correct


def normalize_answer(text: str, options: dict[str, Any]) -> str:
    """Section 14.5."""
    form = options.get("unicode", "NFC")
    normal = (lambda s: s) if form == "none" else (lambda s: unicodedata.normalize(form, s))
    text = normal(text)
    if options.get("trim", True):
        text = re.sub(f"^[{WHITE_SPACE}]+|[{WHITE_SPACE}]+$", "", text)
    if options.get("collapse_whitespace"):
        text = SPACES_RE.sub(" ", text)
    if not options.get("case_sensitive"):
        text = normal(text.casefold())
    return text


def plain_text(text: str) -> str:
    return re.sub(r"[\\`*_~#>\[\]()|]", " ", unicodedata.normalize("NFC", text))


def words(text: str) -> list[str]:
    separated = "".join(
        " " if unicodedata.category(c).startswith("P") else c for c in plain_text(text)
    )
    return [word.casefold() for word in SPACES_RE.split(separated) if word]


def count_sentences(text: str) -> int:
    runs = re.findall(r"([^.!?]+)[.!?]", plain_text(text))
    return sum(1 for run in runs if NOT_BLANK_RE.search(run))


def keywords_found(text: str, keywords: list[str]) -> int:
    found, response = 0, words(text)
    for keyword in keywords:
        wanted = words(keyword)
        size = len(wanted)
        found += bool(size) and any(
            response[i : i + size] == wanted for i in range(len(response) - size + 1)
        )
    return found


def evaluation_mode(question: dict[str, Any]) -> str:
    if "evaluation" in question:
        return question["evaluation"]
    kind = question["type"]
    if kind == "open_response":
        fields = {"minimum_words", "minimum_sentences", "keywords", "minimum_keywords"}
        return "completion" if fields & set(question) else "ungraded"
    if kind == "observation":
        return "completion"
    return "manual" if kind in {"essay", "code"} else "automatic"


def evaluate_response(
    question: dict[str, Any], response: Any, figure: Figure | None = None
) -> dict[str, Any]:
    """Section 32.2."""
    try:
        if unanswered(question, response):
            return {"status": "unanswered", "fraction": 0, "feedback": []}
        mode = evaluation_mode(question)
        if mode in {"manual", "ungraded"}:
            status = "pending" if mode == "manual" else "ungraded"
            return {"status": status, "fraction": None, "feedback": []}
        if mode == "completion":
            status = "complete" if completed(question, response) else "incomplete"
            return {"status": status, "fraction": None, "feedback": []}
        fraction, feedback = grade(question, response, figure)
    except (InvalidResponse, ExpressionError, ExpressionLimit):
        return {"status": "invalid", "fraction": None, "feedback": []}
    status = {0: "incorrect", 1: "correct"}.get(fraction, "partial")
    if status != "correct":
        for case in question.get("feedback_cases", []):
            changed = {k: v for k, v in question.items() if k not in {"feedback_cases", "answers"}}
            changed |= {"answer": case["answer"], "scoring": "exact"}
            changed |= {"tolerance": case["tolerance"]} if "tolerance" in case else {}
            if grade(changed, response, figure)[0] == 1:
                feedback.append(case["feedback"])
                break
    return {"status": status, "fraction": fraction, "feedback": feedback}


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def ensure(condition: Any) -> None:
    if not condition:
        raise InvalidResponse


def unanswered(question: dict[str, Any], response: Any) -> bool:
    """Check the JSON shape of a response (Section 32.1) and whether it is an answer at all."""
    if response is None:
        return True
    kind = question["type"]
    if kind == "multiple_choice":
        ensure(response in [o["id"] for o in question["options"]])
    elif kind == "true_false":
        ensure(isinstance(response, bool))
    elif kind == "numeric":
        if isinstance(response, dict):
            ensure(set(response) <= {"value", "unit"} and is_number(response.get("value")))
            ensure(isinstance(response.get("unit", ""), str))
        else:
            ensure(is_number(response))
    elif kind in {"short_answer", "essay", "open_response", "code", "expression"}:
        ensure(isinstance(response, str))
        return not NOT_BLANK_RE.search(response)
    elif kind in {"multiple_select", "ordering"}:
        known = [o["id"] for o in question["options" if kind == "multiple_select" else "items"]]
        ensure(isinstance(response, list) and all(r in known for r in response))
        ensure(len(set(response)) == len(response))
        return not response
    elif kind == "matching":
        ensure(isinstance(response, dict))
        ensure(set(response) <= {p["id"] for p in question["premises"]})
        ensure(set(response.values()) <= {r["id"] for r in question["responses"]})
        ensure(question.get("reuse_responses") or len(set(response.values())) == len(response))
        return not response
    elif kind == "matrix":
        shape = [len(row) for row in question["answer"]]
        ensure(isinstance(response, list) and all(isinstance(row, list) for row in response))
        ensure([len(row) for row in response] == shape)
        entries = [entry for row in response for entry in row]
        ensure(all(e is None or isinstance(e, str) or is_number(e) for e in entries))
        return all(entry is None for entry in entries)
    elif kind == "manipulative":
        ensure(isinstance(response, dict))
    elif kind == "observation":
        ensure(isinstance(response, list) and all(isinstance(row, dict) for row in response))
        known = {column["id"] for column in question["columns"]}
        ensure(all(set(row) <= known for row in response))
        ensure(all(v is None or isinstance(v, str) or is_number(v) for r in response for v in r.values()))
        return not response
    return False


def completed(question: dict[str, Any], response: Any) -> bool:
    kind = question["type"]
    if kind == "observation":

        def filled(row: dict[str, Any], column: dict[str, Any]) -> bool:
            value = row.get(column["id"])
            if column.get("type", "number") == "number":
                return is_number(value)
            return isinstance(value, str) and bool(NOT_BLANK_RE.search(value))

        full = sum(all(filled(row, c) for c in question["columns"]) for row in response)
        return full >= question.get("minimum_rows", 1)
    if kind == "code":
        strip = lambda s: re.sub(f"[{WHITE_SPACE}]+$", "", s)  # noqa: E731
        return strip(response) != strip(question.get("starter", ""))
    keywords = question.get("keywords", [])
    return (
        len(words(response)) >= question.get("minimum_words", 0)
        and count_sentences(response) >= question.get("minimum_sentences", 0)
        and keywords_found(response, keywords) >= question.get("minimum_keywords", len(keywords))
    )


def matrix_entry(value: Any, learner: bool) -> float | None:
    if isinstance(value, str):
        return mx.evaluate(value, {}, learner=learner)
    return None if value is None else float(value)


def grade(question: dict[str, Any], response: Any, figure: Figure | None) -> tuple[float, list[str]]:
    """The earned fraction (Section 14) and the feedback attached to choices and checks."""
    kind, answer = question["type"], question.get("answer")
    partial = question.get("scoring") == "partial"
    if kind == "multiple_choice":
        option = next(o for o in question["options"] if o["id"] == response)
        fraction = option.get("weight", int(response == answer))
        return fraction, [option["feedback"]] if "feedback" in option else []
    if kind == "multiple_select":
        chosen, right = set(response), set(answer)
        feedback = [o["feedback"] for o in question["options"] if o["id"] in chosen and "feedback" in o]
        if not partial:
            return int(chosen == right), feedback
        wrong = len(question["options"]) - len(right)
        penalty = len(chosen - right) / wrong if wrong else 0
        return max(0, len(chosen & right) / len(right) - penalty), feedback
    if kind == "true_false":
        return int(response == answer), []
    if kind == "numeric":
        value = response if not isinstance(response, dict) else response["value"]
        unit = response.get("unit") if isinstance(response, dict) else None
        if unit is not None and "unit" in question and unit.strip() != question["unit"].strip():
            return 0, []
        return int(matches(value, answer, question.get("tolerance", 0))), []
    if kind == "short_answer":
        options = question.get("normalization", {})
        accepted = question.get("answers", [answer])
        wanted = {normalize_answer(a, options) for a in accepted}
        return int(normalize_answer(response, options) in wanted), []
    if kind == "matching":
        texts = {r["id"]: r.get("feedback") for r in question["responses"]}
        chosen_ids = [response[p["id"]] for p in question["premises"] if p["id"] in response]
        feedback = [texts[r] for r in chosen_ids if texts[r]]
        right_pairs = sum(response.get(p) == r for p, r in answer.items())
        return right_pairs / len(answer) if partial else int(right_pairs == len(answer)), feedback
    if kind == "ordering":
        right_places = sum(a == b for a, b in zip(response, answer))
        return right_places / len(answer) if partial else int(right_places == len(answer)), []
    if kind == "expression":
        return int(expression_correct(question, response)), []
    if kind == "matrix":
        tolerance = question.get("tolerance", DEFAULT_TOLERANCE)
        given = [matrix_entry(e, True) for row in response for e in row]
        wanted_entries = [matrix_entry(e, False) for row in answer for e in row]
        right_entries = sum(
            g is not None and matches(g, w, tolerance) for g, w in zip(given, wanted_entries)
        )
        total = len(wanted_entries)
        return right_entries / total if partial else int(right_entries == total), []
    if kind == "manipulative":
        assert figure is not None
        ensure(set(response) <= set(figure.parameters))
        ensure(all(settable(figure.parameters[n], v, on_grid=False) for n, v in response.items()))
        env = figure.environment(response, end=True)
        results = [bool(figure.value(c["expression"], env)) for c in question["checks"]]
        feedback = [
            c["feedback"] for c, ok in zip(question["checks"], results) if not ok and "feedback" in c
        ]
        if not partial:
            return int(all(results)), feedback
        weights = [c.get("weight", 1) for c in question["checks"]]
        return sum(w for w, ok in zip(weights, results) if ok) / sum(weights), feedback
    raise InvalidResponse


def check_question(
    question: dict[str, Any],
    figures: dict[str, Figure | Broken] | None,
    resources: Resources | None = None,
) -> list[Fault]:
    """Validate one question. `figures` is None in a question bank.

    A figure with faults of its own is present as `Broken`.
    """
    kind = question.get("type")
    invalid = "MCF_QUESTION_FIELDS_INVALID"
    if not isinstance(kind, str):
        return [(invalid, "type must be a string.")]
    if kind not in QUESTION_TYPES:
        return [("MCF_QUESTION_TYPE_UNSUPPORTED", f"Unsupported question type {kind!r}.")]
    faults: list[Fault] = []
    answer = question.get("answer")
    size = "MCF_FIGURE_LIMIT_EXCEEDED"
    if kind == "expression" and isinstance(question.get("variables"), list):
        if len(question["variables"]) > LIMITS["expression_variables"]:
            faults.append((size, "Too many variables."))
    if kind == "matrix" and isinstance(answer, list):
        widths = [len(row) for row in answer if isinstance(row, list)]
        if len(answer) > LIMITS["matrix_rows"] or max(widths, default=0) > LIMITS["matrix_columns"]:
            faults.append((size, "The matrix is too large."))
    for key, limit in (
        ("checks", "manipulative_checks"), ("columns", "observation_columns"), ("feedback_cases", "feedback_cases"),
    ):  # fmt: skip
        if isinstance(question.get(key), list) and len(question[key]) > LIMITS[limit]:
            faults.append((size, f"Too many {key}."))
    name = question.get("id")
    if isinstance(name, str) and not re.fullmatch(r"[a-z][a-z0-9._-]*", name):
        faults.append(("MCF_ID_INVALID", f"{name!r} is no ID."))
        question = question | {"id": "q"}
    errors = schema_errors("question", question)
    faults += [(invalid, e.message) for e in errors]
    # A wrong ID or a list that is too long does not hide the rules that compare fields.
    # The rules of 1.1 stand here because some compare fields; those about identity come later.
    identity: list[Fault] = []
    if not errors:
        for item in base.semantic_question(question, Path("question")):
            (faults if item.code == invalid else identity).append((item.code, item.message))
    if errors:
        return faults
    cases = question.get("feedback_cases", [])
    if kind == "expression":
        for variable in question.get("variables", []):
            if not variable["minimum"] < variable["maximum"]:
                faults.append((invalid, "minimum must be below maximum."))
        names = [v["id"] for v in question.get("variables", [])]
        if len(names) != len(set(names)):
            identity.append(("MCF_ID_DUPLICATE", "A variable occurs more than once."))
    if kind == "matrix":
        width = len(answer[0])
        for candidate in [answer, *(case["answer"] for case in cases)]:
            if [len(row) for row in candidate] != [width] * len(answer):
                faults.append((invalid, "Every matrix must have the same rectangular shape."))
        for labels, wanted in (("row_labels", len(answer)), ("column_labels", width)):
            if labels in question and len(question[labels]) != wanted:
                faults.append((invalid, f"{labels} needs one label for each of the {wanted}."))
    if kind == "observation":
        ids = [column["id"] for column in question["columns"]]
        if len(ids) != len(set(ids)):
            identity.append(("MCF_ID_DUPLICATE", "A column ID occurs more than once."))
    if faults:
        return faults
    # Identity and references.
    faults = identity + (resources.check_rich(rich_of_question(question)) if resources else [])
    figure: Figure | Broken | None = None
    if "figure" in question:
        if figures is None or question["figure"] not in figures:
            faults.append(("MCF_FIGURE_REFERENCE_UNRESOLVED", f"No figure {question['figure']!r}."))
        else:
            figure = figures[question["figure"]]
    if kind == "manipulative" and figure and figure.parameters is not None:
        unknown = set(answer) - set(figure.parameters)
        if unknown:
            faults.append(("MCF_FIGURE_REFERENCE_UNRESOLVED", f"No parameters {sorted(unknown)}."))
        # The values are a stage of their own.
        if not faults and not all(settable(figure.parameters[n], v) for n, v in answer.items()):
            faults.append((invalid, "The answer has a value that the control cannot take."))
    if faults:
        return faults
    if isinstance(figure, Broken):
        figure = None  # its expressions and what needs evaluation are not tested
    # Expressions.
    if kind == "expression":
        scope = Scope({v["id"]: (v["id"], NUMBER) for v in question.get("variables", [])})
        for source in [answer, *(case["answer"] for case in cases)]:
            attempt(faults, lambda: mx.compile_expression(source, scope, NUMBER), "answer")
    if kind == "matrix":
        for source in leaves([answer, *(case["answer"] for case in cases)]):
            attempt(faults, lambda: mx.compile_expression(source, Scope(), NUMBER), "entry")
    if figure and kind in {"manipulative", "observation"}:
        wanted = BOOLEAN if kind == "manipulative" else NUMBER
        for item in question["checks" if kind == "manipulative" else "columns"]:
            if "expression" in item:
                source = item["expression"]
                attempt(faults, lambda: mx.compile_expression(source, figure.scope, wanted), kind)
    if faults:
        return faults
    # Rules that need evaluation.
    if kind == "expression":
        needed = 8 if question.get("variables") else 1
        if any(len(usable_points(question | {"answer": a})) < needed for a in [answer, *(c["answer"] for c in cases)]):
            return [(invalid, "The answer is undefined at too many test points.")]
    if kind == "matrix":
        entries = [matrix_entry(entry, False) for entry in leaves(answer)]
        if None in entries + [matrix_entry(e, False) for c in cases for e in leaves(c["answer"])]:
            return [(invalid, "An entry of an answer is undefined.")]
        tolerance = question.get("tolerance")
        if isinstance(tolerance, dict) and "absolute" not in tolerance and 0 in entries:
            return [(invalid, "A zero entry cannot use relative tolerance alone.")]
    if kind == "manipulative" and figure:
        if evaluate_response(question, answer, figure)["status"] != "correct":
            return [(invalid, "The authored answer does not satisfy every check.")]
        if evaluate_response(question, {}, figure)["status"] == "correct":
            return [(invalid, "The initial state already satisfies every check.")]
    for case in cases:
        response = case["answer"]
        if kind == "expression" and not isinstance(response, str):
            response = js_number(response)
        if evaluate_response(question, response, figure)["status"] == "correct":
            faults.append((invalid, "A feedback case matches the correct answer."))
    return faults


# --- Lesson bodies ------------------------------------------------------------------------

MCF_FENCES = {"mcf-question", "mcf-question-ref", "mcf-figure", "mcf-steps"}


MARKDOWN = MarkdownIt("commonmark")


def scan_body(lines: list[str], start: int = 0) -> tuple[list[dict[str, Any]], int | None]:
    """Split a body into text and MCF fences up to the end marker (Section 10).

    CommonMark decides what is a fence. Returns the segments and the index of the end marker,
    or None if there is none.
    """
    end = start - 1
    while True:
        try:
            end = lines.index(":::mcf-end", end + 1)
        except ValueError:
            return [], None
        fences = [t for t in MARKDOWN.parse("\n".join(lines[start : end + 1])) if t.type == "fence"]
        if not any(t.map[0] <= end - start < t.map[1] for t in fences):
            break
    body = lines[start:end]
    segments: list[dict[str, Any]] = []
    done = 0

    def text(until: int) -> None:
        part = body[done:until]
        while part and not part[0].strip():
            part.pop(0)
        while part and not part[-1].strip():
            part.pop()
        if part:
            segments.append({"info": None, "lines": part})

    for token in fences:
        first, last = token.map
        body[first:last] = [f"\0{line}" for line in body[first:last]]  # hides markers for the check below
    if ":::mcf-activity" in body:
        segments.append({"info": "nested"})
    body = lines[start:end]
    for token in fences:
        if token.level == 0 and token.markup[0] == "`" and token.info.strip() in MCF_FENCES:
            text(token.map[0])
            done = token.map[1]
            content = token.content.removesuffix("\n")
            segments.append({"info": token.info.strip(), "lines": content.split("\n")})
    text(len(body))
    return segments, end


def split_activities(lines: list[str]) -> list[dict[str, Any]]:
    """Activities of a structurally valid lesson, for blocks and downlevel."""
    activities = []
    index = 0
    while index < len(lines):
        if lines[index] != ":::mcf-activity":
            index += 1
            continue
        close = lines.index(":::", index)
        segments, end = scan_body(lines, close + 1)
        header = load("\n".join(lines[index + 1 : close]))
        activities.append({"header": header, "segments": segments, "start": index, "end": end})
        index = (end or len(lines)) + 1
    return activities


def blocks(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Appendix A."""
    result: list[dict[str, Any]] = []
    for segment in segments:
        info, text = segment["info"], "\n".join(segment.get("lines", []))
        if info is None:
            result.append({"kind": "markdown", "content": text})
            continue
        value = load(text)
        if info == "mcf-question":
            result.append({"kind": "question", "id": value["id"]})
        elif info == "mcf-question-ref":
            result.append({"kind": "question_ref", "bank": value["bank"], "question": value["question"]})
        else:
            kind = info.removeprefix("mcf-")
            result.append({"kind": kind, kind: value})
    return result


def check_steps(
    data: Any,
    question_ids: list[str],
    figures: dict[str, Figure | Broken],
    resources: Resources | None = None,
) -> list[Fault]:
    faults: list[Fault] = []
    steps = data.get("steps")
    if isinstance(steps, list) and len(steps) > LIMITS["steps"]:
        faults.append(("MCF_FIGURE_LIMIT_EXCEEDED", "Too many steps."))
    faults += [("MCF_STEPS_INVALID", e.message) for e in schema_errors("steps", data)]
    if faults:
        return faults
    if resources:
        faults += resources.check_rich(pick(data, "title", "introduction", "conclusion") + pick(steps, "title", "content", "hint"))
    ids = [step["id"] for step in steps]
    if len(ids) != len(set(ids)):
        faults.append(("MCF_ID_DUPLICATE", "A step ID occurs more than once."))
    for step in steps:
        shown = step.get("figure")
        if shown:
            if shown["id"] not in figures:
                faults.append(("MCF_FIGURE_REFERENCE_UNRESOLVED", f"No figure {shown['id']!r}."))
            elif (figure := figures[shown["id"]]).parameters is not None:
                for name, value in shown["set"].items():
                    if name not in figure.parameters:
                        faults.append(("MCF_FIGURE_REFERENCE_UNRESOLVED", f"No parameter {name!r}."))
                    elif not settable(figure.parameters[name], value, on_grid=False):
                        faults.append(("MCF_STEPS_INVALID", f"{name} cannot be {value!r}."))
        if "check" in step:
            faults += check_question(step["check"], figures, resources)
            question_ids.append(step["check"].get("id"))
    return faults


def validate_lesson(path: Path, package_rubrics: set[str], resources: Resources) -> list[Any]:
    """Validate a 1.2-rc.1 lesson. Structure is checked as in 1.1."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        return [base.Diagnostic("MCF_LESSON_FRONTMATTER_INVALID", path, str(exc))]
    return [base.Diagnostic(code, path, message) for code, message in check_lesson(text, path, package_rubrics, resources)]


def check_lesson(text: str, path: Path, package_rubrics: set[str], resources: Resources) -> list[Fault]:
    front_code = "MCF_LESSON_FRONTMATTER_INVALID"
    front, lines, problem = split_lesson(text)
    if front is None:
        return [(front_code, problem)]
    faults: list[Fault] = [(front_code, e.message) for e in schema_errors("lesson-frontmatter", front)]
    faults += extension_faults(front) + language_faults(front)
    rubrics = package_rubrics | {r.get("id") for r in front.get("rubrics", []) if isinstance(r, dict)}
    activities: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
        elif line.lstrip().startswith("<!--"):
            while index < len(lines) and "-->" not in lines[index]:
                index += 1
            index += 1
        elif line != ":::mcf-activity":
            faults.append(("MCF_LESSON_CONTENT_OUTSIDE_ACTIVITY", f"Unexpected {line!r}."))
            index += 1
        else:
            if ":::" not in lines[index:]:
                faults.append(("MCF_ACTIVITY_HEADER_INVALID", "Activity header is unterminated."))
                break
            close = lines.index(":::", index)
            try:
                header = load("\n".join(lines[index + 1 : close]))
            except yaml.YAMLError as exc:
                header = str(exc)
            if not isinstance(header, dict):
                faults.append(("MCF_ACTIVITY_HEADER_INVALID", "The header is not one YAML mapping."))
                break
            segments, end = scan_body(lines, close + 1)
            if end is None:
                faults.append(("MCF_ACTIVITY_UNTERMINATED", "Activity is unterminated."))
                break
            activities.append((header, segments))
            index = end + 1
    if not activities and not faults:
        faults.append((front_code, "A lesson needs at least one activity."))
    # Decode the fences first: a question may refer to a figure anywhere in the lesson.
    figures: dict[str, Figure | Broken] = {}
    decoded: list[tuple[dict[str, Any], list[tuple[str, Any]]]] = []
    block_ids: list[str] = []
    nameless = False  # a figure whose ID cannot be read
    for header, segments in activities:
        items: list[tuple[str, Any]] = []
        for segment in segments:
            info = segment["info"]
            if info == "nested":
                faults.append(("MCF_ACTIVITY_NESTED", "Activities cannot be nested."))
            if info is None:
                faults += resources.check_rich("\n".join(segment["lines"]))
            if info not in MCF_FENCES:
                continue
            source = "\n".join(segment["lines"])
            code = {"mcf-figure": "MCF_FIGURE_YAML_INVALID", "mcf-steps": "MCF_STEPS_INVALID"}.get(
                info, "MCF_QUESTION_YAML_INVALID"
            )
            if info in {"mcf-figure", "mcf-steps"} and len(source.encode()) > LIMITS["fence_bytes"]:
                faults.append(("MCF_FIGURE_LIMIT_EXCEEDED", "The fence is too large."))
                continue
            try:
                value = load(source)
            except yaml.YAMLError as exc:
                value = str(exc)
            if not isinstance(value, dict):
                faults.append((code, f"A {info} fence must contain one YAML mapping: {value}"))
                nameless |= info == "mcf-figure"
                continue
            items.append((info, value))
            if info in {"mcf-figure", "mcf-steps"}:
                block_ids.append(value.get("id"))
                faults += extension_faults(value)
            if info == "mcf-figure":
                figure, found = check_figure(value, resources)
                faults += found
                if isinstance(value.get("id"), str):
                    figures[value["id"]] = figure
                else:
                    nameless = True
        decoded.append((header, items))
    faults += duplicates(block_ids, "figure or steps block")
    if len(block_ids) > LIMITS["blocks_per_lesson"]:
        faults.append(("MCF_FIGURE_LIMIT_EXCEEDED", "Too many figures and steps blocks."))
    question_ids: list[str] = []
    check_ids: list[str] = []
    for header, items in decoded:
        faults += check_header(header, rubrics)
        count = 0
        for info, value in items:
            if info == "mcf-question":
                count += 1
                question_ids.append(value.get("id"))
                faults += check_question(value, figures, resources) + extension_faults(value) + language_faults(value)
                if isinstance(value.get("rubric"), str) and value["rubric"] not in rubrics:
                    faults.append(("MCF_RUBRIC_REFERENCE_UNRESOLVED", f"No rubric {value['rubric']!r}."))
            elif info == "mcf-question-ref":
                count += 1
                faults += [("MCF_SCHEMA_INVALID", e.message) for e in schema_errors("question-ref", value)]
            elif info == "mcf-steps":
                faults += check_steps(value, check_ids, figures, resources)
        pool = header.get("question_pool_size")
        if isinstance(pool, int) and pool > count:
            faults.append(("MCF_QUESTION_POOL_INVALID", "The pool is larger than the activity."))
    if nameless:  # A reference to it is no fault of its own.
        faults = [f for f in faults if not f[1].startswith("No figure ")]
    faults += duplicates(question_ids + check_ids, "question")
    faults += duplicates([header.get("id") for header, _ in decoded], "activity")
    if isinstance(front.get("completion"), dict) and not any(c == front_code for c, _ in faults):
        found = base.validate_completion_targets(
            front["completion"], {h.get("id") for h, _ in decoded}, set(question_ids), path
        )
        faults += [(item.code, item.message) for item in found]
    return faults


def split_lesson(text: str) -> tuple[dict[str, Any] | None, list[str], str]:
    if text.startswith("\ufeff") or "\r" in text.replace("\r\n", ""):
        return None, [], "Invalid BOM or lone carriage return."
    lines = text.replace("\r\n", "\n").split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        return None, [], "Frontmatter is absent or unterminated."
    close = lines.index("---", 1)
    try:
        front = load("\n".join(lines[1:close]))
    except yaml.YAMLError as exc:
        return None, [], str(exc)
    if not isinstance(front, dict):
        return None, [], "Frontmatter must be a mapping."
    return front, lines[close + 1 :], ""


def duplicates(names: list[Any], what: str) -> list[Fault]:
    repeated = {n for n in names if isinstance(n, str) and names.count(n) > 1}
    return [("MCF_ID_DUPLICATE", f"The {what} ID {n!r} occurs more than once.") for n in sorted(repeated)]


def extension_faults(value: dict[str, Any]) -> list[Fault]:
    return [(d.code, d.message) for d in base.check_extensions(value, Path("source"), supported=set())]


def language_faults(value: Any) -> list[Fault]:
    if isinstance(value, dict) and value.get("type") == "code":
        value = {k: v for k, v in value.items() if k != "language"}  # a programming language
    return [(d.code, d.message) for d in base.check_languages(value, Path("source"))]


def check_header(header: dict[str, Any], rubrics: set[str]) -> list[Fault]:
    if header.get("type") not in {"notes", "practice", "assessment", "assignment"}:
        return [("MCF_ACTIVITY_TYPE_UNSUPPORTED", f"Unsupported activity type {header.get('type')!r}.")]
    invalid = "MCF_ACTIVITY_HEADER_INVALID"
    faults = [(invalid, e.message) for e in schema_errors("activity", header)]
    faults += extension_faults(header) + language_faults(header)
    submission = header.get("submission")
    if isinstance(submission, dict) and not faults:
        if submission.get("minimum_files", 0) > submission.get("maximum_files", math.inf):
            faults.append((invalid, "minimum_files cannot exceed maximum_files."))
    if isinstance(header.get("rubric"), str) and header["rubric"] not in rubrics:
        faults.append(("MCF_RUBRIC_REFERENCE_UNRESOLVED", f"No rubric {header['rubric']!r}."))
    return faults


def validate_bank(bank: dict[str, Any], path: Path, resources: Resources) -> list[Any]:
    faults = [
        ("MCF_SCHEMA_INVALID", e.message)
        for e in schema_errors("question-bank", bank | {"questions": [0]} if bank.get("questions") else bank)
        if list(e.absolute_path)[:1] != ["questions"] or not bank.get("questions")
    ]
    questions = [q for q in bank.get("questions") or [] if isinstance(q, dict)]
    for question in questions:
        faults += check_question(question, None, resources)
    faults += duplicates([q.get("id") for q in questions], "question")
    return [base.Diagnostic(code, path, message) for code, message in faults]


# --- Features (Section 33.1) ----------------------------------------------------------------


def features_of(questions: list[dict[str, Any]], figures: list[dict[str, Any]], steps: int) -> dict[str, list[str]]:
    found: set[str] = set()
    for figure in figures:
        found |= {"figure"} | {f"figure.{view['type']}" for view in figure["views"]}
        found |= {"figure.model"} if "model" in figure else set()
        found |= {"figure.data"} if "datasets" in figure else set()
    found |= {"steps"} if steps else set()
    found |= {"feedback_cases"} if any("feedback_cases" in q for q in questions) else set()
    return {"question_types": sorted({q["type"] for q in questions}), "features": sorted(found)}


def lesson_features(text: str) -> dict[str, list[str]]:
    questions, figures, steps = [], [], 0
    for activity in split_activities(split_lesson(text)[1]):
        for segment in activity["segments"]:
            if segment["info"] == "mcf-question":
                questions.append(load("\n".join(segment["lines"])))
            elif segment["info"] == "mcf-figure":
                figures.append(load("\n".join(segment["lines"])))
            elif segment["info"] == "mcf-steps":
                steps += 1
                value = load("\n".join(segment["lines"]))
                questions += [s["check"] for s in value["steps"] if "check" in s]
    return features_of(questions, figures, steps)


def fallbacks(text: str, question_types: set[str], features: set[str]) -> list[str]:
    """IDs for which a reader reports MCF_FEATURE_FALLBACK (Section 33.2), sorted."""
    items: list[tuple[str, dict[str, Any]]] = []
    for activity in split_activities(split_lesson(text)[1]):
        for segment in activity["segments"]:
            if segment["info"] in MCF_FENCES - {"mcf-question-ref"}:
                items.append((segment["info"], load("\n".join(segment["lines"]))))
    figures = [value for info, value in items if info == "mcf-figure"]
    shown = {f["id"] for f in figures if set(features_of([], [f], 0)["features"]) <= features}
    result = [f["id"] for f in figures if f["id"] not in shown]
    questions = [value for info, value in items if info == "mcf-question"]
    for info, value in items:
        if info == "mcf-steps":
            questions += [step["check"] for step in value["steps"] if "check" in step]
            result += [value["id"]] if "steps" not in features else []
    for question in questions:
        records = any("expression" in c for c in question.get("columns", []))
        needs = question["type"] == "manipulative" or (question["type"] == "observation" and records)
        if question["type"] not in question_types or (needs and question["figure"] not in shown):
            result.append(question["id"])
    return sorted(result)


# --- Downlevel to 1.1 (Section 36) ------------------------------------------------------------


def js_number(value: float) -> str:
    """ECMAScript Number.prototype.toString."""
    if value == 0:
        return "0"
    if value < 0:
        return "-" + js_number(-value)
    mantissa, _, exponent = repr(float(value)).partition("e")
    whole, _, part = mantissa.partition(".")
    part = "" if part == "0" else part
    digits = (whole + part).lstrip("0")
    point = len(whole) + int(exponent or 0) - (len(whole + part) - len(digits))
    digits = digits.rstrip("0")
    size = len(digits)
    if size <= point <= 21:
        return digits + "0" * (point - size)
    if 0 < point <= 21:
        return digits[:point] + "." + digits[point:]
    if -6 < point <= 0:
        return "0." + "0" * -point + digits
    tail = f"e{'+' if point > 0 else '-'}{abs(point - 1)}"
    return digits[0] + ("." + digits[1:] if size > 1 else "") + tail


def show(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return js_number(value) if isinstance(value, (int, float)) else str(value)


def escape(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"([\\`*_\[\]<>$#|~&])", r"\\\1", text)


def code_span(text: str) -> str:
    ticks = "`" * (max((len(run) for run in re.findall("`+", text)), default=0) + 1)
    pad = " " if text[:1] in {"`", " "} or text[-1:] in {"`", " "} else ""
    return f"{ticks}{pad}{text}{pad}{ticks}"


def code_block(text: str, info: str = "") -> str:
    longest = max((len(run) for run in re.findall("`+", text)), default=0)
    ticks = "`" * max(3, longest + 1)
    return f"{ticks}{info}\n{text.rstrip(chr(10))}\n{ticks}"


def blank(text: str) -> bool:
    return not NOT_BLANK_RE.search(text)


def join(*parts: str | None) -> str:
    return "\n\n".join(part.rstrip() for part in parts if part and not blank(part))


def bullets(items: list[str]) -> str:
    return "\n".join("- " + item.rstrip().replace("\n", "\n  ") for item in items)


def guard(text: str, new: bool = False) -> str:
    """Keep Markdown from becoming MCF structure in a 1.1 reader (Section 36.1).

    `new` text is inserted: its code fences must also end, and none of them is an MCF fence.
    """
    lines = text.split("\n")
    coded: set[int] = set()
    closing = ""
    for token in MARKDOWN.parse(text):
        if token.type != "fence":
            continue
        first, last = token.map
        coded.update(range(first, last))
        if token.info.strip().startswith("mcf-") and (new or not (
            token.level == 0 and token.markup[0] == "`" and token.info.strip() in MCF_FENCES
        )):
            lines[first] = re.sub(r"([`~])\s*mcf-[^`~]*$", r"\1text", lines[first])
        ended = last - first > 1 and re.fullmatch(rf"[\s>]*{re.escape(token.markup)}{token.markup[0]}*\s*", lines[last - 1])
        if last == len(lines) and token.level == 0 and not ended:
            closing = "\n" + token.markup
    for number, line in enumerate(lines):
        if number not in coded and line in {":::", ":::mcf-activity", ":::mcf-end"}:
            lines[number] = "&#58;" + line[1:]
    return "\n".join(lines) + closing


def inserted(text: str | None) -> str | None:
    """One rich value in a body: none of its fences is an MCF fence there."""
    if text is None or blank(text):
        return None
    return guard(text.rstrip(), new=True)


def answer_text(question: dict[str, Any], figure: dict[str, Any] | None = None) -> str:
    kind, answer = question["type"], question.get("answer")
    if kind in {"multiple_choice", "multiple_select"}:
        chosen = answer if isinstance(answer, list) else [answer]
        return "; ".join(o["text"] for o in question["options"] if o["id"] in chosen)
    if kind == "true_false":
        return "True" if answer else "False"
    if kind == "numeric":
        return " ".join([show(answer), *([escape(question["unit"])] if "unit" in question else [])])
    if kind == "short_answer":
        return escape(question.get("answers", [answer])[0])
    if kind == "matching":
        texts = {r["id"]: r["text"] for r in question["responses"]}
        return "; ".join(f"{p['text']} → {texts[answer[p['id']]]}" for p in question["premises"])
    if kind == "ordering":
        texts = {item["id"]: item["text"] for item in question["items"]}
        return " → ".join(texts[item] for item in answer)
    if kind == "expression":
        return code_span(show(answer))
    if kind == "matrix":
        return code_span("[" + "; ".join(", ".join(show(e) for e in row) for row in answer) + "]")
    order = [p["id"] for p in (figure or {}).get("parameters", [])]
    names = sorted(answer, key=lambda n: order.index(n) if n in order else len(order))
    return ", ".join(f"{name} = {show(answer[name])}" for name in names)


def downlevel_figure(figure: dict[str, Any], prefix: str) -> str:
    fallback = figure.get("fallback", {})
    description = escape(figure["description"])
    image = fallback.get("image")
    if image and not image.startswith("asset:"):
        image = prefix + image
    if image and re.search(r"[\s()]", image):
        image = f"<{image}>"
    table = None
    if "table" in fallback:
        cell = lambda v: re.sub(r"\s*\n\s*", " ", show(v)).replace("|", "\\|")  # noqa: E731
        columns, rows = fallback["table"]["columns"], fallback["table"]["rows"]
        lines = [columns, ["---"] * len(columns), *rows]
        table = "\n".join("| " + " | ".join(cell(v) for v in line) + " |" for line in lines)
    return join(
        heading(figure.get("title")),
        f"![{description}]({image})" if image else description,
        table,
        inserted(fallback.get("text")),
        inserted(figure.get("caption")),
    )


def heading(title: str | None) -> str | None:
    return None if title is None or blank(title) else f"**{title.rstrip()}**"


def labelled(label: str, text: str | None) -> str | None:
    return None if text is None or blank(text) else inserted(f"*{label}:* {text}")


def downlevel_steps(data: dict[str, Any], figures: dict[str, Any]) -> str:
    parts: list[str | None] = [heading(data["title"]), inserted(data.get("introduction"))]
    for number, step in enumerate(data["steps"], start=1):
        title = f": {step['title']}" if not blank(step.get("title", "")) else ""
        parts += [heading(f"Step {number}{title}"), inserted(step["content"]), labelled("Hint", step.get("hint"))]
        if check := step.get("check"):
            listed = [i["text"] for k in ("options", "premises", "responses", "items") for i in check.get(k, [])]
            parts += [
                labelled("Check", check["prompt"]),
                inserted(bullets(listed)),
                labelled("Answer", answer_text(check, figures.get(check.get("figure")))),
                inserted(check.get("explanation")),
            ]
    return join(*parts, inserted(data.get("conclusion")))


def downlevel_question(question: dict[str, Any], figures: dict[str, Any]) -> dict[str, Any]:
    kind = question["type"]
    kept = {"id", "prompt", "hint", "required", "learning_outcomes", "extensions"}
    if kind in QUESTION_TYPES - {"expression", "matrix", "manipulative", "observation", "code"}:
        return {k: v for k, v in question.items() if k not in {"feedback_cases", "figure"}}
    result = {k: v for k, v in question.items() if k in kept}
    result["type"] = "open_response"
    result["points"] = 0
    explanation = question.get("explanation")
    if kind == "observation":
        columns = [c["label"] + (f" ({escape(c['unit'])})" if "unit" in c else "") for c in question["columns"]]
        result["prompt"] = join(inserted(question["prompt"]), "*Record:*", bullets(columns))
    elif kind == "code":
        result |= {"type": "essay", "evaluation": question.get("evaluation", "manual")}
        del result["points"]
        result |= {k: question[k] for k in ("points",) if k in question}
        tests = []
        for test in question.get("tests", []):
            shown = [test["description"]] if "description" in test else []
            for key in ("input", "expected"):
                if key in test:
                    text = test[key].replace("\n", "\\n")
                    shown.append(f"{key} {code_span(text) if text else '(empty)'}")
            tests.append("; ".join(shown))
        result["prompt"] = join(
            inserted(question["prompt"]),
            f"*Language:* {escape(question['language'])}",
            code_block(question["starter"], "") if not blank(question.get("starter", "")) else None,
            join("*Tests:*", bullets(tests)) if tests else None,
        )
        if not blank(question.get("solution", "")):
            explanation = join("**Solution:**", code_block(question["solution"]), explanation)
    else:
        figure = figures.get(question.get("figure"))
        explanation = join(f"**Answer:** {answer_text(question, figure)}", explanation)
    if explanation:
        result["explanation"] = explanation
    return result


class Dumper(yaml.SafeDumper):
    """Writes block scalars for long text and quotes what older YAML readers would misread."""


Dumper.yaml_implicit_resolvers = {k: list(v) for k, v in yaml.SafeDumper.yaml_implicit_resolvers.items()}
Dumper.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile(r"^(?:yes|no|on|off|true|false|y|n)$", re.IGNORECASE),
    list("yYnNoOtTfF"),
)
for _tag, _pattern in (
    ("int", r"^(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)$"),
    ("float", r"^[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?$"),
):
    Dumper.add_implicit_resolver(f"tag:yaml.org,2002:{_tag}", re.compile(_pattern), list("-+.0123456789"))
Dumper.add_representer(
    str,
    lambda dumper, text: dumper.represent_scalar(
        "tag:yaml.org,2002:str", text, style="|" if "\n" in text else None
    ),
)


def dump(value: Any) -> str:
    return yaml.dump(value, Dumper=Dumper, allow_unicode=True, sort_keys=False, width=10_000)


def downlevel_lesson(text: str, prefix: str) -> tuple[str, list[dict[str, str]]]:
    """Convert one lesson. `prefix` leads from the lesson's directory to the package root."""
    front, lines, _ = split_lesson(text)
    assert front is not None
    activities = split_activities(lines)
    loaded = [
        [(s, load("\n".join(s["lines"])) if s["info"] else None) for s in activity["segments"]]
        for activity in activities
    ]
    figures = {v["id"]: v for items in loaded for s, v in items if s["info"] == "mcf-figure"}
    report: list[dict[str, str]] = []
    converted: set[str] = set()
    unscored: set[str] = set()
    output: list[str] = []
    for activity, items in zip(activities, loaded):
        body: list[str] = []
        before = after = 0
        for segment, value in items:
            info = segment["info"]
            if info is None:
                body.append(guard("\n".join(segment["lines"])))
            elif info == "mcf-figure":
                body.append(downlevel_figure(value, prefix))
                report.append({"object": value["id"], "type": "figure", "lost": "interaction"})
            elif info == "mcf-steps":
                body.append(downlevel_steps(value, figures))
                report.append({"object": value["id"], "type": "steps", "lost": "step-by-step display"})
            elif info == "mcf-question-ref":
                before, after = before + 1, after + 1
                body.append(code_block(dump(value), info))
            else:
                new = downlevel_question(value, figures)
                scored = lambda q: q.get("points", 1) > 0 and evaluation_mode(q) in {"automatic", "manual"}  # noqa: E731
                before, after = before + scored(value), after + scored(new)
                body.append(code_block(dump(new), info))
                if new == value:
                    continue
                lost = "automatic evaluation" if value["type"] in OBJECTIVE else "structured response"
                if new["type"] == value["type"]:
                    lost = "feedback_cases or figure link"
                elif value["type"] in OBJECTIVE:
                    converted.add(value["id"])
                report.append({"object": value["id"], "type": value["type"], "lost": lost})
        header = dict(activity["header"])
        if before and not after:
            unscored.add(header["id"])
            if header.pop("passing_score", None) is not None:
                report.append({"object": header["id"], "type": header["type"], "lost": "passing_score"})
        output.append(":::mcf-activity\n" + dump(header) + ":::\n\n" + "\n\n".join(body) + "\n\n:::mcf-end\n")

    def relax(expression: dict[str, Any]) -> dict[str, Any]:
        for key in ("all", "any"):
            if key in expression:
                return {key: [relax(child) for child in expression[key]]}
        target = expression.get("question") or expression.get("activity")
        changed = target in (converted if "question" in expression else unscored)
        if expression["requirement"] != "passed" or not changed:
            return expression
        report.append({"object": target, "type": "completion", "lost": "passed condition"})
        key = "question" if "question" in expression else "activity"
        return {key: target, "requirement": "answered" if key == "question" else "attempted"}

    if "completion" in front:
        front["completion"] = relax(front["completion"])
    return "---\n" + dump(front) + "---\n\n" + "\n".join(output), report


def lessons_in_order(source: Path) -> list[Path]:
    """The lesson files as the manifest and the chapters declare them."""
    manifest = load((source / "manifest.yaml").read_text(encoding="utf-8"))
    found = [source / name for name in manifest.get("lessons", [])]
    for chapter in manifest.get("chapters", []):
        folder = source / chapter["source"]
        found += [folder / name for name in load((folder / "chapter.yaml").read_text(encoding="utf-8"))["lessons"]]
    return found


def downlevel_package(source: Path, target: Path) -> list[dict[str, str]]:
    report: list[dict[str, str]] = []
    order = {path: number for number, path in enumerate(lessons_in_order(source))}
    files = [p for p in source.rglob("*") if p.is_file()]
    for path in sorted(files, key=lambda p: (order.get(p, len(order)), p)):
        name = path.relative_to(source)
        out = target / name
        out.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".mcf":
            text, found = downlevel_lesson(path.read_text(encoding="utf-8"), "../" * (len(name.parts) - 1))
            out.write_text(text, encoding="utf-8")
            report += [{"file": name.as_posix(), **entry} for entry in found]
        else:
            out.write_bytes(path.read_bytes())
    manifest = load((source / "manifest.yaml").read_text(encoding="utf-8"))
    if manifest.get("kind") == "question_bank":
        bank = load((source / manifest["entry"]).read_text(encoding="utf-8"))
        converted = [downlevel_question(q, {}) for q in bank["questions"]]
        report += [
            {"file": manifest["entry"], "object": a["id"], "type": a["type"], "lost": "1.2 fields"}
            for a, b in zip(bank["questions"], converted)
            if a != b
        ]
        (target / manifest["entry"]).write_text(dump(bank | {"questions": converted}), encoding="utf-8")
    (target / "manifest.yaml").write_text(dump(manifest | {"mcf": "1.1"}), encoding="utf-8")
    return report
