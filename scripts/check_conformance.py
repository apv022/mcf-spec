#!/usr/bin/env python3
"""Repository-level MCF 1.1 conformance smoke runner.

This runner checks the canonical corpus and expected principal diagnostics. It
is intentionally small enough to audit. Production implementations remain
responsible for every normative rule in the specification.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1]
ID_RE = re.compile(r"^[a-z][a-z0-9._-]*$")
EXTENSION_RE = re.compile(r"^[a-z0-9-]+(?:\.[a-z0-9-]+){2,}$")
FENCE_RE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")


class MCFLoader(yaml.SafeLoader):
    """A duplicate-key-rejecting, JSON-boolean YAML loader."""


# PyYAML defaults to YAML 1.1 boolean spellings. MCF accepts JSON booleans only.
for first, resolvers in list(MCFLoader.yaml_implicit_resolvers.items()):
    MCFLoader.yaml_implicit_resolvers[first] = [
        item for item in resolvers if item[0] != "tag:yaml.org,2002:bool"
    ]
MCFLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile(r"^(?:true|false)$"),
    list("tf"),
)


def construct_mapping(loader: MCFLoader, node: yaml.MappingNode, deep: bool = False) -> dict[str, Any]:
    mapping: dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise yaml.constructor.ConstructorError(
                "while constructing an MCF mapping",
                node.start_mark,
                "mapping keys must be strings",
                key_node.start_mark,
            )
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                "while constructing an MCF mapping",
                node.start_mark,
                f"duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


MCFLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    construct_mapping,
)


@dataclass(frozen=True)
class Diagnostic:
    code: str
    file: Path
    message: str


def load_yaml(path: Path) -> tuple[Any | None, list[Diagnostic]]:
    try:
        return yaml.load(path.read_text(encoding="utf-8"), Loader=MCFLoader), []
    except UnicodeDecodeError as exc:
        return None, [Diagnostic("MCF_YAML_INVALID", path, str(exc))]
    except yaml.constructor.ConstructorError as exc:
        code = "MCF_YAML_DUPLICATE_KEY" if "duplicate key" in str(exc) else "MCF_YAML_INVALID"
        return None, [Diagnostic(code, path, str(exc))]
    except yaml.YAMLError as exc:
        return None, [Diagnostic("MCF_YAML_INVALID", path, str(exc))]


def validate_schema(instance: Any, schema_path: Path, source: Path) -> list[Diagnostic]:
    schema, diagnostics = load_yaml(schema_path)
    if diagnostics:
        raise RuntimeError(f"Invalid repository schema {schema_path}: {diagnostics[0].message}")
    assert isinstance(schema, dict)
    registry = Registry()
    for candidate in (ROOT / "schemas").glob("*.schema.json"):
        candidate_schema, candidate_diagnostics = load_yaml(candidate)
        if candidate_diagnostics or not isinstance(candidate_schema, dict):
            raise RuntimeError(f"Invalid repository schema {candidate}")
        registry = registry.with_resource(
            candidate.resolve().as_uri(),
            Resource.from_contents(candidate_schema),
        )
        if isinstance(candidate_schema.get("$id"), str):
            registry = registry.with_resource(
                candidate_schema["$id"],
                Resource.from_contents(candidate_schema),
            )
    validator = Draft202012Validator(
        schema,
        registry=registry,
        format_checker=FormatChecker(),
    )
    errors = sorted(validator.iter_errors(instance), key=lambda error: list(error.absolute_path))
    return [
        Diagnostic("MCF_SCHEMA_INVALID", source, error.message)
        for error in errors
    ]


def is_safe_path(value: str) -> bool:
    if not value or value.startswith("/") or "\\" in value or "\x00" in value or "//" in value:
        return False
    return all(part not in {"", ".", ".."} for part in value.split("/"))


def check_extensions(value: Any, source: Path) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if not isinstance(value, dict):
        return diagnostics
    extensions = value.get("extensions")
    if isinstance(extensions, dict):
        for name in extensions:
            if not EXTENSION_RE.fullmatch(name):
                diagnostics.append(
                    Diagnostic(
                        "MCF_EXTENSION_NAME_INVALID",
                        source,
                        f"Extension name {name!r} is not reverse-domain namespaced.",
                    )
                )
    return diagnostics


def split_frontmatter(path: Path) -> tuple[dict[str, Any] | None, list[str], list[Diagnostic]]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        return None, [], [Diagnostic("MCF_LESSON_FRONTMATTER_INVALID", path, str(exc))]
    if text.startswith("\ufeff") or "\r" in text.replace("\r\n", ""):
        return None, [], [
            Diagnostic("MCF_LESSON_FRONTMATTER_INVALID", path, "Invalid BOM or lone carriage return.")
        ]
    lines = text.replace("\r\n", "\n").splitlines()
    if not lines or lines[0] != "---":
        return None, lines, [
            Diagnostic("MCF_LESSON_FRONTMATTER_INVALID", path, "First line must be '---'.")
        ]
    try:
        closing = lines.index("---", 1)
    except ValueError:
        return None, lines, [
            Diagnostic("MCF_LESSON_FRONTMATTER_INVALID", path, "Frontmatter is unterminated.")
        ]
    try:
        data = yaml.load("\n".join(lines[1:closing]), Loader=MCFLoader)
    except yaml.YAMLError as exc:
        return None, lines, [Diagnostic("MCF_LESSON_FRONTMATTER_INVALID", path, str(exc))]
    if not isinstance(data, dict):
        return None, lines, [
            Diagnostic("MCF_LESSON_FRONTMATTER_INVALID", path, "Frontmatter must be a mapping.")
        ]
    return data, lines[closing + 1 :], []


def find_end_marker(lines: list[str], start: int) -> int | None:
    fence_character: str | None = None
    fence_length = 0
    for index in range(start, len(lines)):
        line = lines[index]
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(2)
            if fence_character is None:
                fence_character = marker[0]
                fence_length = len(marker)
            elif marker[0] == fence_character and len(marker) >= fence_length and not match.group(3).strip():
                fence_character = None
                fence_length = 0
            continue
        if fence_character is None and line == ":::mcf-end":
            return index
    return None


def extract_questions(body: list[str], path: Path) -> tuple[list[dict[str, Any]], list[Diagnostic]]:
    questions: list[dict[str, Any]] = []
    diagnostics: list[Diagnostic] = []
    index = 0
    while index < len(body):
        line = body[index]
        match = FENCE_RE.match(line)
        if not match or match.group(2)[0] != "`" or match.group(3).strip() != "mcf-question":
            index += 1
            continue
        fence_length = len(match.group(2))
        end = index + 1
        while end < len(body):
            closing = FENCE_RE.match(body[end])
            if (
                closing
                and closing.group(2)[0] == "`"
                and len(closing.group(2)) >= fence_length
                and not closing.group(3).strip()
            ):
                break
            end += 1
        if end == len(body):
            diagnostics.append(
                Diagnostic("MCF_QUESTION_YAML_INVALID", path, "Unterminated mcf-question fence.")
            )
            break
        try:
            question = yaml.load("\n".join(body[index + 1 : end]), Loader=MCFLoader)
        except yaml.YAMLError as exc:
            diagnostics.append(Diagnostic("MCF_QUESTION_YAML_INVALID", path, str(exc)))
            index = end + 1
            continue
        if not isinstance(question, dict):
            diagnostics.append(
                Diagnostic("MCF_QUESTION_YAML_INVALID", path, "Question must be a mapping.")
            )
        else:
            questions.append(question)
        index = end + 1
    return questions, diagnostics


def semantic_question(question: dict[str, Any], path: Path) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    question_type = question.get("type")
    if question_type in {"multiple_choice", "multiple_select"}:
        options = question.get("options", [])
        option_ids = [option.get("id") for option in options if isinstance(option, dict)]
        if len(option_ids) != len(set(option_ids)):
            diagnostics.append(
                Diagnostic("MCF_QUESTION_DUPLICATE_OPTION_ID", path, "Option IDs must be unique.")
            )
        answers = question.get("answer", [])
        if not isinstance(answers, list):
            answers = [answers]
        if any(answer not in option_ids for answer in answers):
            diagnostics.append(
                Diagnostic(
                    "MCF_QUESTION_ANSWER_REFERENCE_INVALID",
                    path,
                    "An answer does not identify an option.",
                )
            )
    if question_type == "ordering":
        item_ids = [
            item.get("id") for item in question.get("items", []) if isinstance(item, dict)
        ]
        if len(item_ids) != len(set(item_ids)):
            diagnostics.append(
                Diagnostic("MCF_QUESTION_DUPLICATE_ITEM_ID", path, "Item IDs must be unique.")
            )
        if sorted(question.get("answer", [])) != sorted(item_ids):
            diagnostics.append(
                Diagnostic(
                    "MCF_QUESTION_ANSWER_REFERENCE_INVALID",
                    path,
                    "Ordering answer must contain every item exactly once.",
                )
            )
    if question_type == "matching":
        premise_ids = [
            item.get("id") for item in question.get("premises", []) if isinstance(item, dict)
        ]
        response_ids = {
            item.get("id") for item in question.get("responses", []) if isinstance(item, dict)
        }
        answer = question.get("answer", {})
        if set(answer) != set(premise_ids) or any(value not in response_ids for value in answer.values()):
            diagnostics.append(
                Diagnostic(
                    "MCF_QUESTION_ANSWER_REFERENCE_INVALID",
                    path,
                    "Matching answer must map every premise to a response.",
                )
            )
        if not question.get("reuse_responses", False) and len(answer.values()) != len(
            set(answer.values())
        ):
            diagnostics.append(
                Diagnostic(
                    "MCF_QUESTION_ANSWER_REFERENCE_INVALID",
                    path,
                    "Matching responses cannot repeat unless reuse_responses is true.",
                )
            )
    if question.get("type") == "numeric" and question.get("answer") == 0:
        tolerance = question.get("tolerance")
        if isinstance(tolerance, dict) and "relative" in tolerance and "absolute" not in tolerance:
            diagnostics.append(
                Diagnostic(
                    "MCF_QUESTION_FIELDS_INVALID",
                    path,
                    "A zero numeric answer cannot use relative tolerance alone.",
                )
            )
    keywords = question.get("keywords")
    minimum_keywords = question.get("minimum_keywords")
    if isinstance(keywords, list) and isinstance(minimum_keywords, int):
        if minimum_keywords > len(keywords):
            diagnostics.append(
                Diagnostic(
                    "MCF_QUESTION_FIELDS_INVALID",
                    path,
                    "minimum_keywords exceeds the keyword count.",
                )
            )
    return diagnostics


def validate_lesson(path: Path, package_rubrics: set[str]) -> list[Diagnostic]:
    frontmatter, lines, diagnostics = split_frontmatter(path)
    if frontmatter is None:
        return diagnostics
    diagnostics += validate_schema(
        frontmatter,
        ROOT / "schemas/lesson-frontmatter.schema.json",
        path,
    )
    diagnostics += check_extensions(frontmatter, path)
    lesson_rubrics = {
        rubric.get("id")
        for rubric in frontmatter.get("rubrics", [])
        if isinstance(rubric, dict)
    }
    known_rubrics = package_rubrics | lesson_rubrics
    activity_ids: set[str] = set()
    question_ids: set[str] = set()
    index = 0
    while index < len(lines):
        if not lines[index].strip():
            index += 1
            continue
        if lines[index].lstrip().startswith("<!--"):
            while index < len(lines) and "-->" not in lines[index]:
                index += 1
            index += 1
            continue
        if lines[index] != ":::mcf-activity":
            diagnostics.append(
                Diagnostic(
                    "MCF_LESSON_CONTENT_OUTSIDE_ACTIVITY",
                    path,
                    f"Unexpected content outside an activity: {lines[index]!r}",
                )
            )
            index += 1
            continue
        header_end = index + 1
        while header_end < len(lines) and lines[header_end] != ":::":
            header_end += 1
        if header_end == len(lines):
            diagnostics.append(
                Diagnostic("MCF_ACTIVITY_HEADER_INVALID", path, "Activity header is unterminated.")
            )
            break
        try:
            header = yaml.load("\n".join(lines[index + 1 : header_end]), Loader=MCFLoader)
        except yaml.YAMLError as exc:
            diagnostics.append(Diagnostic("MCF_ACTIVITY_HEADER_INVALID", path, str(exc)))
            break
        if not isinstance(header, dict):
            diagnostics.append(
                Diagnostic("MCF_ACTIVITY_HEADER_INVALID", path, "Activity header must be a mapping.")
            )
            break
        diagnostics += validate_schema(
            header,
            ROOT / "schemas/activity.schema.json",
            path,
        )
        diagnostics += check_extensions(header, path)
        activity_id = header.get("id")
        if activity_id in activity_ids:
            diagnostics.append(Diagnostic("MCF_ID_DUPLICATE", path, "Duplicate activity ID."))
        elif isinstance(activity_id, str):
            activity_ids.add(activity_id)
        body_end = find_end_marker(lines, header_end + 1)
        if body_end is None:
            diagnostics.append(
                Diagnostic("MCF_ACTIVITY_UNTERMINATED", path, "Activity is unterminated.")
            )
            break
        questions, question_diagnostics = extract_questions(
            lines[header_end + 1 : body_end],
            path,
        )
        diagnostics += question_diagnostics
        for question in questions:
            diagnostics += validate_schema(
                question,
                ROOT / "schemas/question.schema.json",
                path,
            )
            diagnostics += check_extensions(question, path)
            diagnostics += semantic_question(question, path)
            question_id = question.get("id")
            if question_id in question_ids:
                diagnostics.append(Diagnostic("MCF_ID_DUPLICATE", path, "Duplicate question ID."))
            elif isinstance(question_id, str):
                question_ids.add(question_id)
            rubric = question.get("rubric")
            if isinstance(rubric, str) and rubric not in known_rubrics:
                diagnostics.append(
                    Diagnostic(
                        "MCF_RUBRIC_REFERENCE_UNRESOLVED",
                        path,
                        f"Rubric {rubric!r} does not resolve.",
                    )
                )
        rubric = header.get("rubric")
        if isinstance(rubric, str) and rubric not in known_rubrics:
            diagnostics.append(
                Diagnostic(
                    "MCF_RUBRIC_REFERENCE_UNRESOLVED",
                    path,
                    f"Rubric {rubric!r} does not resolve.",
                )
            )
        pool_size = header.get("question_pool_size")
        if isinstance(pool_size, int) and pool_size > len(questions):
            diagnostics.append(
                Diagnostic(
                    "MCF_QUESTION_POOL_INVALID",
                    path,
                    "question_pool_size exceeds the local question count.",
                )
            )
        index = body_end + 1
    completion = frontmatter.get("completion")
    if isinstance(completion, dict):
        diagnostics += validate_completion_targets(completion, activity_ids, question_ids, path)
    return diagnostics


def validate_completion_targets(
    expression: dict[str, Any],
    activity_ids: set[str],
    question_ids: set[str],
    path: Path,
    depth: int = 1,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if depth > 8:
        return [Diagnostic("MCF_COMPLETION_INVALID", path, "Completion nesting exceeds eight.")]
    children = expression.get("all", expression.get("any", []))
    for child in children:
        if "all" in child or "any" in child:
            diagnostics += validate_completion_targets(
                child,
                activity_ids,
                question_ids,
                path,
                depth + 1,
            )
        elif "activity" in child and child["activity"] not in activity_ids:
            diagnostics.append(
                Diagnostic(
                    "MCF_COMPLETION_REFERENCE_UNRESOLVED",
                    path,
                    f"Unknown activity {child['activity']!r}.",
                )
            )
        elif "question" in child and child["question"] not in question_ids:
            diagnostics.append(
                Diagnostic(
                    "MCF_COMPLETION_REFERENCE_UNRESOLVED",
                    path,
                    f"Unknown question {child['question']!r}.",
                )
            )
    return diagnostics


def validate_package(package_root: Path) -> list[Diagnostic]:
    manifest_path = package_root / "manifest.yaml"
    if not manifest_path.is_file():
        return [
            Diagnostic("MCF_PACKAGE_ENTRY_MISSING", manifest_path, "manifest.yaml is missing.")
        ]
    manifest, diagnostics = load_yaml(manifest_path)
    if manifest is None or not isinstance(manifest, dict):
        return diagnostics or [
            Diagnostic("MCF_SCHEMA_INVALID", manifest_path, "Manifest must be a mapping.")
        ]
    version = manifest.get("mcf")
    if version != "1.1":
        return [
            Diagnostic("MCF_VERSION_UNSUPPORTED", manifest_path, f"Unsupported version {version!r}.")
        ]
    schema_path = ROOT / "schemas/manifest.schema.json"
    diagnostics += validate_schema(manifest, schema_path, manifest_path)
    diagnostics += check_extensions(manifest, manifest_path)

    def check_path(value: Any, source: Path) -> Path | None:
        if not isinstance(value, str):
            return None
        if not is_safe_path(value):
            code = "MCF_PATH_TRAVERSAL" if ".." in value.split("/") else "MCF_PATH_INVALID"
            diagnostics.append(Diagnostic(code, source, f"Unsafe path {value!r}."))
            return None
        target = package_root / value
        if not target.exists():
            diagnostics.append(Diagnostic("MCF_FILE_MISSING", source, f"Missing {value!r}."))
            return None
        return target

    package_rubrics = {
        rubric.get("id")
        for rubric in manifest.get("rubrics", [])
        if isinstance(rubric, dict)
    }
    asset_ids: set[str] = set()
    for asset in manifest.get("assets", []):
        if not isinstance(asset, dict):
            continue
        asset_id = asset.get("id")
        if asset_id in asset_ids:
            diagnostics.append(Diagnostic("MCF_ID_DUPLICATE", manifest_path, "Duplicate asset ID."))
        elif isinstance(asset_id, str):
            asset_ids.add(asset_id)
        for field in ("source",):
            check_path(asset.get(field), manifest_path)
        for field in ("transcript", "audio_description"):
            resource = asset.get(field)
            if isinstance(resource, dict):
                check_path(resource.get("source"), manifest_path)
        for field in ("captions", "alternates"):
            for resource in asset.get(field, []):
                if isinstance(resource, dict):
                    check_path(resource.get("source"), manifest_path)

    kind = manifest.get("kind", "course")
    if kind == "course":
        for chapter_item in manifest.get("chapters", []):
            if not isinstance(chapter_item, dict):
                continue
            chapter_dir = check_path(chapter_item.get("source"), manifest_path)
            if chapter_dir is None or not chapter_dir.is_dir():
                continue
            chapter_path = chapter_dir / "chapter.yaml"
            chapter, chapter_diagnostics = load_yaml(chapter_path)
            diagnostics += chapter_diagnostics
            if not isinstance(chapter, dict):
                diagnostics.append(
                    Diagnostic("MCF_PACKAGE_ENTRY_MISSING", chapter_path, "chapter.yaml is missing.")
                )
                continue
            diagnostics += validate_schema(
                chapter,
                ROOT / "schemas/chapter.schema.json",
                chapter_path,
            )
            diagnostics += check_extensions(chapter, chapter_path)
            for lesson in chapter.get("lessons", []):
                if not isinstance(lesson, str) or not is_safe_path(lesson):
                    diagnostics.append(Diagnostic("MCF_PATH_INVALID", chapter_path, "Unsafe lesson path."))
                    continue
                lesson_path = chapter_dir / lesson
                if not lesson_path.is_file():
                    diagnostics.append(Diagnostic("MCF_FILE_MISSING", chapter_path, f"Missing {lesson!r}."))
                else:
                    diagnostics += validate_lesson(lesson_path, package_rubrics)
    elif kind == "module":
        for lesson_item in manifest.get("lessons", []):
            if isinstance(lesson_item, dict):
                lesson_path = check_path(lesson_item.get("source"), manifest_path)
                if lesson_path and lesson_path.is_file():
                    diagnostics += validate_lesson(lesson_path, package_rubrics)
    elif kind == "lesson":
        lesson_path = check_path(manifest.get("entry"), manifest_path)
        if lesson_path and lesson_path.is_file():
            diagnostics += validate_lesson(lesson_path, package_rubrics)
    elif kind == "question_bank":
        bank_path = check_path(manifest.get("entry"), manifest_path)
        if bank_path and bank_path.is_file():
            bank, bank_diagnostics = load_yaml(bank_path)
            diagnostics += bank_diagnostics
            if isinstance(bank, dict):
                diagnostics += validate_schema(
                    bank,
                    ROOT / "schemas/question-bank.schema.json",
                    bank_path,
                )
                for question in bank.get("questions", []):
                    if isinstance(question, dict):
                        diagnostics += semantic_question(question, bank_path)
    return diagnostics


def run_suite() -> int:
    suite, diagnostics = load_yaml(ROOT / "conformance/suite.yaml")
    if diagnostics or not isinstance(suite, dict):
        print("Cannot load conformance/suite.yaml", file=sys.stderr)
        return 2
    failures = 0
    for schema_path in sorted((ROOT / "schemas").glob("*.schema.json")):
        schema, schema_diagnostics = load_yaml(schema_path)
        if schema_diagnostics or not isinstance(schema, dict):
            failures += 1
            print(f"FAIL schema {schema_path.relative_to(ROOT)}: cannot parse")
            continue
        try:
            Draft202012Validator.check_schema(schema)
        except Exception as exc:
            failures += 1
            print(f"FAIL schema {schema_path.relative_to(ROOT)}: {exc}")
        else:
            print(f"PASS schema {schema_path.relative_to(ROOT)}")

    catalog, catalog_diagnostics = load_yaml(ROOT / suite["error_catalog"])
    if catalog_diagnostics or not isinstance(catalog, dict):
        print("FAIL error catalog: cannot parse")
        return 2
    catalog_codes = {
        entry["code"]
        for group in ("errors", "warnings")
        for entry in catalog.get(group, [])
    }
    expected_codes = {
        code
        for case in suite["invalid"]
        for code in case["expected"]
    }
    unknown_codes = expected_codes - catalog_codes
    if unknown_codes:
        failures += 1
        print(f"FAIL suite uses unknown error codes: {sorted(unknown_codes)}")
    for case in suite["valid"]:
        path = ROOT / case["path"]
        found = validate_package(path)
        if found:
            failures += 1
            print(f"FAIL valid {case['path']}")
            for diagnostic in found:
                print(f"  {diagnostic.code}: {diagnostic.file.relative_to(ROOT)}: {diagnostic.message}")
        else:
            print(f"PASS valid {case['path']}")
    for case in suite["invalid"]:
        path = ROOT / case["path"]
        found = validate_package(path)
        found_codes = {diagnostic.code for diagnostic in found}
        expected = set(case["expected"])
        if not expected.issubset(found_codes):
            failures += 1
            print(f"FAIL invalid {case['path']}: expected {sorted(expected)}, got {sorted(found_codes)}")
        else:
            print(f"PASS invalid {case['path']}: {', '.join(sorted(expected))}")
    if failures:
        print(f"\n{failures} conformance case(s) failed.")
        return 1
    print("\nAll canonical conformance cases passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("package", nargs="?", type=Path)
    args = parser.parse_args()
    if args.package:
        diagnostics = validate_package(args.package.resolve())
        for diagnostic in diagnostics:
            print(f"{diagnostic.code}: {diagnostic.file}: {diagnostic.message}")
        return 1 if diagnostics else 0
    return run_suite()


if __name__ == "__main__":
    sys.exit(main())
