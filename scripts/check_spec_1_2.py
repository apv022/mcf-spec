"""Compares the text of MCF 1.2-rc.1 with its schemas, limits, error catalog, and reference checker.

It finds lists that differ, not sentences that are wrong. Also runs the few limit cases that are too
large for a case file. Run by `make check`.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

import mcf12
import mcf_expression as mx

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "versions/1.2-rc.1/spec/MCF.md").read_text(encoding="utf-8")
problems: list[str] = []


def section(title: str) -> str:
    start = TEXT.index(f"\n{title}")
    level = re.match(r"#+", title)[0]  # type: ignore[index]
    end = re.search(rf"\n#{{1,{len(level)}}} ", TEXT[start + 1 :])
    return TEXT[start : start + 1 + end.start()] if end else TEXT[start:]


def rows(text: str) -> list[list[str]]:
    """Cells of all table rows; a pipe inside a code span does not separate."""
    lines = [line for line in text.splitlines() if line.startswith("| ")]
    return [[c.strip() for c in re.findall(r"(?:`[^`]*`|[^|`])+", line)][:4] for line in lines]


def code(text: str) -> list[str]:
    return re.findall(r"`([^`]+)`", text)


def same(what: str, *sets: object) -> None:
    first = set(sets[0])  # type: ignore[call-overload]
    for other in sets[1:]:
        if set(other) != first:  # type: ignore[call-overload]
            problems.append(f"{what}: {sorted(first ^ set(other))} on one side only")  # type: ignore[call-overload]


def schema(name: str) -> dict:
    return json.loads((ROOT / f"schemas/1.2/{name}.schema.json").read_text(encoding="utf-8"))


# Limits: the numbers of the table in Section 35, as a list, are those of limits.yaml.
stated = []
for row in rows(section("## 35. Canonical limits"))[1:]:
    stated += [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", row[1])]
if sorted(stated) != sorted(mcf12.LIMITS.values()):
    problems.append(f"limits: text {sorted(stated)}, limits.yaml {sorted(mcf12.LIMITS.values())}")
same(
    "limits of the expression language",
    [mx.MAX_CHARACTERS, mx.MAX_NODES, mx.MAX_PARENTHESES, mx.MAX_TERMS, mx.MAX_OPERATIONS],
    [mcf12.LIMITS[k] for k in ("expression_characters", "expression_nodes", "expression_parentheses", "loop_terms", "expression_operations")],
)

# Error codes: the table in Section 37 and every code that the text names.
catalog = yaml.safe_load((ROOT / "conformance/1.2/error-codes.yaml").read_text(encoding="utf-8"))
severities = {"errors": "error", "warnings": "warning", "info": "info"}
entries = {e["code"]: (severities[g], e.get("since")) for g in severities for e in catalog[g]}
table = {code(row[0])[0]: row[1] for row in rows(section("## 37. Diagnostics")) if code(row[0])}
same("codes added in 1.2", table.items(), [(c, s) for c, (s, since) in entries.items() if since == "1.2"])
unknown = set(re.findall(r"MCF_[A-Z_]+[A-Z]", TEXT)) - set(entries)
if unknown:
    problems.append(f"codes that are not in the catalog: {sorted(unknown)}")

# Types and features.
question, figure, capabilities = schema("question"), schema("figure")["$defs"], schema("capabilities")["properties"]
matrix = section("### 13.1 Evaluation matrix").split("Activity evaluation modes")[0]
same(
    "question types",
    {code(row[0])[0] for row in rows(matrix) if code(row[0])},
    question["$defs"]["common"]["properties"]["type"]["enum"],
    capabilities["question_types"]["items"]["enum"],
    mcf12.QUESTION_TYPES,
)
same("view types", code(section("## 29. Views").split("Types are")[1].split(". ")[0]), figure["view"]["properties"]["type"]["enum"], mcf12.VIEW_TYPES)


def mark_types(title: str) -> set[str]:
    cells = [row[0] for row in rows(section(title).split("| Type | Fields")[1])]
    return {name for cell in cells for name in code(cell)}


same("plane marks", mark_types("### 29.1 `plot`"), figure["planeMark"]["properties"]["type"]["enum"], mcf12.PLANE_MARKS)
same("space marks", mark_types("### 29.2 `space`"), figure["spaceMark"]["properties"]["type"]["enum"], mcf12.SPACE_MARKS)
listed = section("## 20. Capability").split("`features` uses")[1].split("Listing one")[0]
same("features", code(listed), capabilities["features"]["items"]["enum"])
same(
    "reserved names",
    " ".join(code(section("## Appendix B.").replace("\n", " "))).split(),
    schema("common")["$defs"]["name"]["not"]["enum"],
    mx.RESERVED,
)
functions = {re.match(r"\w+", name)[0] for row in rows(section("### 27.5 Functions")) for name in code(row[0])}  # type: ignore[index]
same("functions", functions, mx.FUNCTIONS)

# Fields: the tables of Sections 28, 30, and 31 against the properties of the schemas.
steps = schema("steps")
for title, definition in (
    ("### 28.1 Figure fields", schema("figure")),
    ("### 28.2 Parameters", figure["parameter"]),
    ("### 28.3 Definitions", figure["definition"]),
):
    wanted = [name for row in rows(section(title))[1:] for name in code(row[0])]
    same(title, wanted, definition["properties"])
same("## 31. Worked examples", {n for row in rows(section("## 31. Worked examples")) for n in code(row[0])},
     set(steps["properties"]) | set(steps["properties"]["steps"]["items"]["properties"]))  # fmt: skip

def fields(definition: dict) -> set[str]:
    """Properties of a schema, those of its allOf parts included."""
    return set(definition.get("properties", {})).union(*(fields(part) for part in definition.get("allOf", [])))


common = fields(question["$defs"]["common"]) | {"type"}
for title, kind in (("### 14.10 Expression", "expression"), ("### 14.11 Matrix", "matrix"), ("### 14.12 Manipulative", "manipulative"),
                    ("### 14.13 Observation", "observation"), ("### 14.14 Code", "code")):  # fmt: skip
    named = {name for row in rows(section(title))[1:] for name in code(row[0])}
    same(title, named - {"figure"}, fields(question["$defs"][kind]) - common - {"feedback_cases"})
shared = fields(figure["markCommon"]) | {"type", "fill"}  # `fill` is in the table of common fields
for title, prefix in (("### 29.1 `plot`", "plane"), ("### 29.2 `space`", "space")):
    for row in rows(section(title).split("| Type | Fields")[1]):
        for kind in code(row[0]):
            missing = fields(figure[f"{prefix}_{kind}"]) - shared - set(code(row[1]))
            if missing:
                problems.append(f"{prefix} mark {kind}: the text does not name {sorted(missing)}")

# Limits whose cases would be too large for a file.
view = "views: [{type: table, columns: [{label: c, expression: 1}], repeat: {index: i, from: 1, to: 1}}]"


def lesson(body: str) -> set[str]:
    text = "---\nid: l\ntitle: L\n---\n:::mcf-activity\ntype: notes\nid: a\n:::\n" + body + ":::mcf-end\n"
    return {c for c, _ in mcf12.check_lesson(text, Path("generated"), set(), mcf12.Resources())}


def fence(name: str, extra: str = "") -> str:
    return f"```mcf-figure\nid: {name}\ndescription: D\n{view}\n{extra}\n```\n"


def rows_of(count: int) -> str:
    return "datasets: [{id: d, columns: [u], rows: [" + ",".join(["[1]"] * count) + "]}]"


limit = {"MCF_FIGURE_LIMIT_EXCEEDED"}
size = mcf12.LIMITS["fence_bytes"] - len(fence("f").encode()) + len("```mcf-figure\n\n```\n")
blocks = mcf12.LIMITS["blocks_per_lesson"]
for what, body, codes in (
    ("largest fence", fence("f", "#" * size), set()),
    ("fence too large", fence("f", "#" * (size + 1)), limit),
    ("most blocks", "".join(fence(f"f{i}") for i in range(blocks)), set()),
    ("too many blocks", "".join(fence(f"f{i}") for i in range(blocks + 1)), limit),
    ("most rows", fence("f", rows_of(mcf12.LIMITS["dataset_rows"])), set()),
    ("too many rows", fence("f", rows_of(mcf12.LIMITS["dataset_rows"] + 1)), limit),
):
    if lesson(body) != codes:
        problems.append(f"{what}: {sorted(lesson(body))}")

for problem in problems:
    print(f"FAIL {problem}")
print("The text, schemas, limits, and codes of 1.2-rc.1 " + ("disagree." if problems else "agree."))
sys.exit(bool(problems))
