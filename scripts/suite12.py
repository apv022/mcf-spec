"""Runs conformance/1.2/suite.yaml against the reference implementation in mcf12.py."""

from __future__ import annotations

import json
import re
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

import check_conformance as base
import mcf12
import mcf_expression as mx

ROOT = base.ROOT
CASES = ROOT / "conformance/1.2"
UNDEFINED = "undefined"

# One result: (group, case ID, problem or None).
Result = tuple[str, str, str | None]


def load(name: str) -> Any:
    text = (CASES / name).read_text(encoding="utf-8")
    return json.loads(text) if name.endswith(".json") else mcf12.load(text)


def close(actual: Any, expected: Any, absolute: float = 1e-12, relative: float = 1e-9) -> bool:
    """Compare results; None and "undefined" both mean undefined."""
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and set(actual) == set(expected)
            and all(close(actual[k], expected[k], absolute, relative) for k in expected)
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(close(a, e, absolute, relative) for a, e in zip(actual, expected))
        )
    if expected is None or expected == UNDEFINED:
        return actual is None
    if isinstance(expected, bool) or isinstance(actual, bool) or actual is None:
        return actual is expected
    return abs(actual - expected) <= absolute + relative * abs(expected)


def codes_problem(faults: list[tuple[str, str]], case: dict[str, Any]) -> str | None:
    found, wanted = sorted({code for code, _ in faults}), sorted(case.get("expected", []))
    if found == wanted:
        return None
    return f"expected {wanted}, got {found} {[message for _, message in faults][:2]}"


def context_figure(case: dict[str, Any]) -> mcf12.Figure:
    data = {
        "parameters": [
            {"id": name, "value": value, "type": "boolean" if isinstance(value, bool) else "number"}
            for name, value in case.get("values", {}).items()
        ],
        "definitions": case.get("definitions", []),
    }
    datasets = {d["id"]: mcf12.Dataset(d["columns"], d["rows"]) for d in case.get("datasets", [])}
    figure = mcf12.Figure(data, datasets)
    for item in data["definitions"]:
        figure.define(item)
    return figure


def expression_cases() -> Iterator[Result]:
    document = load("expression-cases.json")
    for group in ("authored", "context", "limits", "learner"):
        for case in document[group]:
            try:
                figure = context_figure(case)
                if group == "learner":
                    actual: Any = mx.evaluate(case["source"], case["values"], learner=True)
                else:
                    actual = figure.value(case["source"], figure.environment())
                outcome = "value"
            except mx.ExpressionError as exc:
                actual, outcome = str(exc), "invalid"
            except mx.ExpressionLimit as exc:
                actual, outcome = str(exc), "limit"
            wanted = next((k for k in ("invalid", "limit") if case.get(k)), "value")
            ok = outcome == wanted and (wanted != "value" or close(actual, case["expected"]))
            problem = None if ok else f"expected {case.get('expected', wanted)}, got {actual!r}"
            yield f"expression {group}", case["id"], problem


def model_cases() -> Iterator[Result]:
    for case in load("model-cases.json")["cases"]:
        figure, faults = mcf12.check_figure(case["figure"], mcf12.Resources())
        if isinstance(figure, mcf12.Broken):
            yield "model", case["id"], f"invalid: {faults}"
            continue
        run = figure.run(case.get("parameters"))
        problem = None
        if (run.status, len(run.points)) != (case["status"], case["points"]):
            problem = f"got {run.status} with {len(run.points)} points"
        else:
            for sample in case["samples"]:
                t, states = run.points[sample["n"]]
                if not close([t, *states.values()], sample["values"], 1e-9, 1e-7):
                    problem = f"point {sample['n']}: got {[t, *states.values()]}"
        yield "model", case["id"], problem


def mark_cases() -> Iterator[Result]:
    for case in load("mark-cases.yaml")["cases"]:
        figure, faults = mcf12.check_figure(case["figure"], mcf12.Resources())
        if isinstance(figure, mcf12.Broken):
            yield "mark", case["id"], f"invalid: {faults}"
            continue
        actual = mcf12.evaluate_mark(
            figure, 0, case["mark"], case.get("parameters"), case.get("cursor"), case.get("samples")
        )
        yield "mark", case["id"], None if close(actual, case["expect"]) else f"got {actual}"


def figure_cases() -> Iterator[Result]:
    for case in load("figure-cases.yaml")["cases"]:
        _, faults = mcf12.check_figure(case["figure"], mcf12.Resources())
        yield "figure", case["id"], codes_problem(faults, case)
    for case in load("limit-cases.json")["cases"]:
        _, faults = mcf12.check_figure(case["figure"], mcf12.Resources())
        expected = [] if case["valid"] else ["MCF_FIGURE_LIMIT_EXCEEDED"]
        yield "limit", case["id"], codes_problem(faults, {"expected": expected})


def lesson_figures(document: dict[str, Any]) -> dict[str, mcf12.Figure | mcf12.Broken]:
    return {f["id"]: mcf12.check_figure(f, mcf12.Resources())[0] for f in document["figures"]}


def question_cases() -> Iterator[Result]:
    document = load("question-cases.yaml")
    figures = lesson_figures(document)
    for case in document["cases"]:
        yield "question", case["id"], codes_problem(mcf12.check_question(case["question"], figures), case)
    # Every 1.1 question keeps its result; 1.1 cases list a subset of the codes.
    old, _ = base.load_yaml(ROOT / "conformance/question-cases.yaml")
    for case in old["cases"]:
        found = {code for code, _ in mcf12.check_question(case["question"], {})}
        wanted = set(case.get("expected", []))
        ok = wanted <= found if wanted else not found
        yield "question 1.1", case["id"], None if ok else f"expected {wanted}, got {found}"


def evaluation_cases() -> Iterator[Result]:
    document = load("evaluation-cases.yaml")
    figures = lesson_figures(document)
    for case in document["cases"]:
        question = case["question"]
        faults = mcf12.check_question(question, figures)
        if faults:
            yield "evaluation", case["id"], f"the question is invalid: {faults}"
            continue
        for number, item in enumerate(case["responses"], start=1):
            figure = figures.get(question.get("figure"))
            actual = mcf12.evaluate_response(question, item["response"], figure)
            status, fraction = item["result"]
            wanted = {"status": status, "fraction": fraction, "feedback": item.get("feedback", [])}
            ok = (actual["status"], actual["feedback"]) == (status, wanted["feedback"])
            ok = ok and close(actual["fraction"], fraction, 1e-12, 0)
            yield "evaluation", f"{case['id']}/{number}", None if ok else f"wanted {wanted}, got {actual}"


def steps_cases() -> Iterator[Result]:
    document = load("steps-cases.yaml")
    figures = lesson_figures(document)
    for case in document["cases"]:
        yield "steps", case["id"], codes_problem(mcf12.check_steps(case["steps"], [], figures), case)


def text_cases() -> Iterator[Result]:
    document = load("text-cases.yaml")

    def same(group: str, case: str, actual: Any, wanted: Any) -> Result:
        return group, case, None if actual == wanted else f"expected {wanted!r}, got {actual!r}"

    for case in document["labels"]:
        runs = [[run["script"], run["text"]] for run in mcf12.parse_label(case["source"])]
        yield same("label", case["id"], runs, case["runs"])
    for case in document["counts"]:
        text = case["text"]
        actual = [len(mcf12.words(text)), mcf12.count_sentences(text)]
        actual += [mcf12.keywords_found(text, case.get("find", []))]
        wanted = [case["words"], case["sentences"], case.get("keywords", 0)]
        yield same("count", case["id"], actual, wanted)
    for case in document["normalization"]:
        actual = mcf12.normalize_answer(case["text"], case["options"])
        yield same("normalization", case["id"], actual, case["expected"])
    for case in document["csv"]:
        try:
            rows: Any = mcf12.parse_csv(case["text"], case["columns"])
        except ValueError:
            rows = "invalid"
        yield same("csv", case["id"], rows, "invalid" if case.get("invalid") else case["rows"])
    for case in document["scalars"]:
        try:
            decoded = mcf12.load(case["text"])["v"]
            invalid = False
        except yaml.YAMLError:
            decoded, invalid = None, True
        actual = [invalid, decoded, isinstance(decoded, str)]
        wanted = [case.get("invalid", False), case.get("json"), isinstance(case.get("json"), str)]
        yield same("scalar", case["text"], actual, wanted)


def lesson_text(case: dict[str, Any]) -> str:
    if "lesson" in case:
        return case["lesson"]
    head = "---\nid: lesson\ntitle: Lesson\n---\n:::mcf-activity\ntype: practice\nid: a\n:::\n"
    return head + case["body"].rstrip("\n") + "\n:::mcf-end\n"


def lesson_cases() -> Iterator[Result]:
    document = load("lesson-cases.yaml")
    for case in document["cases"]:
        text = lesson_text(case)
        problem = codes_problem(
            mcf12.check_lesson(text, Path(case["id"]), set(), mcf12.Resources()), case
        )
        if not problem and "blocks" in case:
            segments = mcf12.split_activities(mcf12.split_lesson(text)[1])[0]["segments"]
            actual = mcf12.blocks(segments)
            problem = None if actual == case["blocks"] else f"blocks are {actual}"
        if not problem and "features" in case:
            wanted = {key: case[key] for key in ("question_types", "features")}
            actual_features = mcf12.lesson_features(text)
            problem = None if actual_features == wanted else f"features are {actual_features}"
        yield "lesson", case["id"], problem
    for case in document["fallbacks"]:
        text, reader = lesson_text(case), case["reader"]
        faults = mcf12.check_lesson(text, Path(case["id"]), set(), mcf12.Resources())
        actual_ids = mcf12.fallbacks(text, set(reader["question_types"]), set(reader["features"]))
        ok = not faults and actual_ids == case["fallback"]
        yield "fallback", case["id"], None if ok else f"got {actual_ids} {faults}"


def capability_cases() -> Iterator[Result]:
    for case in load("capability-cases.yaml")["cases"]:
        ok = (not mcf12.schema_errors("capabilities", case["value"])) == case["valid"]
        yield "capability", case["id"], None if ok else f"expected valid={case['valid']}"


class CoreLoader(mcf12.Loader):
    """Plain scalars of the YAML 1.2 core schema, as a 1.1 reader may read them."""


for _tag, _pattern in (
    ("null", r"^(?:null|Null|NULL)$"),
    ("bool", r"^(?:true|True|TRUE|false|False|FALSE)$"),
    ("int", r"^(?:0o[0-7]+|0x[0-9a-fA-F]+)$"),
):
    CoreLoader.add_implicit_resolver(f"tag:yaml.org,2002:{_tag}", re.compile(_pattern), None)
CoreLoader.add_constructor("tag:yaml.org,2002:int", lambda loader, node: int(node.value, 0 if node.value[1:2] in {"x", "o"} else 10))
CoreLoader.add_constructor("tag:yaml.org,2002:bool", lambda loader, node: node.value.lower() == "true")


def core_load(text: str) -> Any:
    return yaml.load(text, Loader=CoreLoader)


def normalized(root: Path, load: Any = mcf12.load) -> dict[str, Any]:
    """Files of a package in a form that ignores how YAML was written."""
    result: dict[str, Any] = {}
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        name = path.relative_to(root).as_posix()
        if path.suffix in {".yaml", ".yml"}:
            result[name] = load(path.read_text(encoding="utf-8"))
        elif path.suffix == ".mcf":
            front, lines, _ = mcf12.split_lesson(path.read_text(encoding="utf-8"))
            activities = [
                (
                    activity["header"],
                    [
                        load("\n".join(s["lines"])) if s["info"] else "\n".join(s["lines"])
                        for s in activity["segments"]
                    ],
                )
                for activity in mcf12.split_activities(lines)
            ]
            result[name] = (front, activities)
        else:
            result[name] = path.read_bytes()
    return result


def package_cases(suite: dict[str, Any]) -> Iterator[Result]:
    for case in suite["packages"]:
        found = base.validate_input(ROOT / case["path"])
        yield "package", case["path"], codes_problem([(d.code, d.message) for d in found], case)
    for case in suite["downlevel"]:
        with tempfile.TemporaryDirectory(prefix="mcf-downlevel-") as temporary:
            target = Path(temporary) / "package"
            report = mcf12.downlevel_package(ROOT / case["input"], target)
            problem = codes_problem([(d.code, d.message) for d in base.validate_input(target)], {})
            if not problem and normalized(target, core_load) != normalized(target):
                problem = "a 1.1 reader would decode some YAML differently"
            if not problem and "expected" in case:
                actual, wanted = normalized(target), normalized(ROOT / case["expected"])
                different = [n for n in sorted({*actual, *wanted}) if actual.get(n) != wanted.get(n)]
                problem = f"files differ: {different}" if different else None
            named = [{k: v for k, v in entry.items() if k != "lost"} for entry in report]
            if not problem and "report" in case and named != case["report"]:
                problem = f"report is {report}"
        yield "downlevel", case["input"], problem


def catalog_cases(suite: dict[str, Any], covered: set[str]) -> Iterator[Result]:
    old, _ = base.load_yaml(ROOT / "conformance/error-codes.yaml")
    new = load("error-codes.yaml")
    ok = all(new[group][: len(old[group])] == old[group] for group in ("errors", "warnings"))
    yield "catalog", "every 1.1 code is unchanged", None if ok else "the catalogs differ"
    for entry in [e for group in ("errors", "warnings", "info") for e in new[group]]:
        if entry.get("since") == "1.2":
            problem = None if entry["code"] in covered else "no case triggers this code"
            yield "diagnostic", entry["code"], problem


def triggered(document: Any) -> set[str]:
    """Codes that a case file expects."""
    if isinstance(document, dict):
        own = {c for c in document.get("expected", []) if isinstance(c, str)} if isinstance(document.get("expected"), list) else set()
        own |= {"MCF_FEATURE_FALLBACK"} if document.get("fallback") else set()
        return own.union(*(triggered(v) for v in document.values()))
    if isinstance(document, list):
        return set().union(*(triggered(v) for v in document))
    return set()


def run() -> tuple[int, int]:
    """Print every result; return the numbers of cases and failures."""
    suite = load("suite.yaml")
    covered = {"MCF_FIGURE_LIMIT_EXCEEDED"}  # limit-cases.json states it once for the whole file
    for name in suite["cases"]:
        covered |= triggered(load(name))
    groups = [
        expression_cases(), model_cases(), mark_cases(), figure_cases(), question_cases(),
        evaluation_cases(), steps_cases(), text_cases(), lesson_cases(), capability_cases(),
        package_cases(suite), catalog_cases(suite, covered),
    ]  # fmt: skip
    counts: dict[str, int] = {}
    failures = 0
    for results in groups:
        for group, case, problem in results:
            counts[group] = counts.get(group, 0) + 1
            if problem:
                failures += 1
                print(f"FAIL 1.2 {group} {case}: {problem}")
    for group, count in counts.items():
        print(f"RAN  1.2 {group}: {count} case(s)")
    return sum(counts.values()), failures
