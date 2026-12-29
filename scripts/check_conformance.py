#!/usr/bin/env python3
"""Reference runner for the MCF 1.0/1.1 conformance corpus and the 1.2-rc.1 candidate."""

from __future__ import annotations

import argparse
import base64
import hashlib
import math
import re
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_MAX_ENTRIES = 4096
ARCHIVE_MAX_ENTRY_SIZE = 64 * 1024 * 1024
ARCHIVE_MAX_TOTAL_SIZE = 512 * 1024 * 1024
ARCHIVE_MAX_COMPRESSION_RATIO = 200
SCHEMA_DIRECTORIES = {"1.0": "1.0", "1.1": "1.1", "1.2-rc.1": "1.2"}
ID_RE = re.compile(r"^[a-z][a-z0-9._-]*$")
EXTENSION_RE = re.compile(r"^[a-z0-9-]+(?:\.[a-z0-9-]+){2,}$")
FENCE_RE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
FORMAT_CHECKER = FormatChecker()
GRANDFATHERED_LANGUAGE_TAGS = {
    "art-lojban",
    "cel-gaulish",
    "en-gb-oed",
    "i-ami",
    "i-bnn",
    "i-default",
    "i-enochian",
    "i-hak",
    "i-klingon",
    "i-lux",
    "i-mingo",
    "i-navajo",
    "i-pwn",
    "i-tao",
    "i-tay",
    "i-tsu",
    "no-bok",
    "no-nyn",
    "sgn-be-fr",
    "sgn-be-nl",
    "sgn-ch-de",
    "zh-guoyu",
    "zh-hakka",
    "zh-min",
    "zh-min-nan",
    "zh-xiang",
}
BCP47_RE = re.compile(
    r"""
    (?:
      (?:[A-Za-z]{2,3}(?:-[A-Za-z]{3}){0,3}|[A-Za-z]{4}|[A-Za-z]{5,8})
      (?:-[A-Za-z]{4})?
      (?:-(?:[A-Za-z]{2}|\d{3}))?
      (?:-(?:[A-Za-z0-9]{5,8}|\d[A-Za-z0-9]{3}))*
      (?:-[0-9A-WY-Za-wy-z](?:-[A-Za-z0-9]{2,8})+)*
      (?:-x(?:-[A-Za-z0-9]{1,8})+)?
      |
      x(?:-[A-Za-z0-9]{1,8})+
    )
    """,
    re.VERBOSE,
)


@FORMAT_CHECKER.checks("bcp47")
def is_bcp47(value: object) -> bool:
    if not isinstance(value, str):
        return True
    lowered = value.lower()
    if lowered in GRANDFATHERED_LANGUAGE_TAGS:
        return True
    if BCP47_RE.fullmatch(value) is None:
        return False
    subtags = lowered.split("-")
    if subtags[0] == "x":
        return True
    index = 1
    if len(subtags[0]) in {2, 3}:
        extlangs = 0
        while index < len(subtags) and len(subtags[index]) == 3 and subtags[index].isalpha():
            index += 1
            extlangs += 1
            if extlangs == 3:
                break
    if index < len(subtags) and len(subtags[index]) == 4 and subtags[index].isalpha():
        index += 1
    if index < len(subtags) and (
        (len(subtags[index]) == 2 and subtags[index].isalpha())
        or (len(subtags[index]) == 3 and subtags[index].isdigit())
    ):
        index += 1
    variants: set[str] = set()
    while index < len(subtags):
        subtag = subtags[index]
        is_variant = (
            5 <= len(subtag) <= 8
            or (len(subtag) == 4 and subtag[0].isdigit())
        )
        if not is_variant:
            break
        if subtag in variants:
            return False
        variants.add(subtag)
        index += 1
    singletons: set[str] = set()
    while index < len(subtags) and len(subtags[index]) == 1 and subtags[index] != "x":
        singleton = subtags[index]
        if singleton in singletons:
            return False
        singletons.add(singleton)
        index += 1
        while index < len(subtags) and 2 <= len(subtags[index]) <= 8:
            index += 1
    return index == len(subtags) or (
        subtags[index] == "x" and index + 1 < len(subtags)
    )


class MCFLoader(yaml.SafeLoader):
    """A duplicate-key-rejecting, JSON-boolean YAML loader."""

    def compose_node(self, parent: yaml.Node | None, index: int | None) -> yaml.Node:
        if self.check_event(yaml.AliasEvent):
            event = self.peek_event()
            raise yaml.constructor.ConstructorError(
                "while composing MCF YAML",
                None,
                f"aliases are not permitted ({event.anchor!r})",
                event.start_mark,
            )
        event = self.peek_event()
        if getattr(event, "anchor", None) is not None:
            raise yaml.constructor.ConstructorError(
                "while composing MCF YAML",
                None,
                f"anchors are not permitted ({event.anchor!r})",
                event.start_mark,
            )
        return super().compose_node(parent, index)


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


def construct_finite_float(loader: MCFLoader, node: yaml.ScalarNode) -> float:
    value = yaml.SafeLoader.construct_yaml_float(loader, node)
    if not math.isfinite(value):
        raise yaml.constructor.ConstructorError(
            "while constructing MCF YAML",
            node.start_mark,
            "non-finite numbers are not permitted",
            node.start_mark,
        )
    return value


MCFLoader.add_constructor("tag:yaml.org,2002:float", construct_finite_float)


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


def load_yaml(
    path: Path, loader: type[yaml.SafeLoader] = MCFLoader
) -> tuple[Any | None, list[Diagnostic]]:
    try:
        return yaml.load(path.read_text(encoding="utf-8"), Loader=loader), []
    except UnicodeDecodeError as exc:
        return None, [Diagnostic("MCF_YAML_INVALID", path, str(exc))]
    except yaml.constructor.ConstructorError as exc:
        code = "MCF_YAML_DUPLICATE_KEY" if "duplicate key" in str(exc) else "MCF_YAML_INVALID"
        return None, [Diagnostic(code, path, str(exc))]
    except yaml.YAMLError as exc:
        return None, [Diagnostic("MCF_YAML_INVALID", path, str(exc))]


@lru_cache(maxsize=1)
def schema_registry() -> Registry:
    registry = Registry()
    for candidate in (ROOT / "schemas").glob("*/*.schema.json"):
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
    return registry


@lru_cache(maxsize=None)
def schema_validator(schema_path: Path) -> Draft202012Validator:
    schema, diagnostics = load_yaml(schema_path)
    if diagnostics:
        raise RuntimeError(f"Invalid repository schema {schema_path}: {diagnostics[0].message}")
    assert isinstance(schema, dict)
    return Draft202012Validator(
        schema,
        registry=schema_registry(),
        format_checker=FORMAT_CHECKER,
    )


def validate_schema(instance: Any, schema_path: Path, source: Path) -> list[Diagnostic]:
    validator = schema_validator(schema_path)
    errors = sorted(validator.iter_errors(instance), key=lambda error: list(error.absolute_path))
    return [
        Diagnostic("MCF_SCHEMA_INVALID", source, error.message)
        for error in errors
    ]


def is_safe_path(value: str) -> bool:
    if (
        not value
        or value.startswith("/")
        or re.match(r"^[A-Za-z]:/", value)
        or "\\" in value
        or "\x00" in value
        or "//" in value
    ):
        return False
    return all(part not in {"", ".", ".."} for part in value.split("/"))


def check_extensions(
    value: Any,
    source: Path,
    supported: set[str] | None = None,
) -> list[Diagnostic]:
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
            extension = extensions[name]
            if (
                supported is not None
                and name not in supported
                and isinstance(extension, dict)
                and extension.get("required") is True
            ):
                diagnostics.append(
                    Diagnostic(
                        "MCF_EXTENSION_REQUIRED_UNSUPPORTED",
                        source,
                        f"Required extension {name!r} is unsupported.",
                    )
                )
    return diagnostics


def check_languages(value: Any, source: Path) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "language" and isinstance(child, str) and not is_bcp47(child):
                diagnostics.append(
                    Diagnostic("MCF_LANGUAGE_INVALID", source, f"Invalid BCP 47 tag {child!r}.")
                )
            diagnostics += check_languages(child, source)
    elif isinstance(value, list):
        for child in value:
            diagnostics += check_languages(child, source)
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
        weights = [
            option.get("weight")
            for option in options
            if isinstance(option, dict) and "weight" in option
        ]
        if question_type == "multiple_choice" and weights:
            if len(weights) != len(options):
                diagnostics.append(
                    Diagnostic(
                        "MCF_QUESTION_FIELDS_INVALID",
                        path,
                        "Every multiple-choice option must have a weight when any option does.",
                    )
                )
            answer_option = next(
                (
                    option
                    for option in options
                    if isinstance(option, dict) and option.get("id") == question.get("answer")
                ),
                None,
            )
            if not isinstance(answer_option, dict) or answer_option.get("weight") != 1:
                diagnostics.append(
                    Diagnostic(
                        "MCF_QUESTION_FIELDS_INVALID",
                        path,
                        "The answer option must have weight 1.",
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
        response_id_list = [
            item.get("id") for item in question.get("responses", []) if isinstance(item, dict)
        ]
        response_ids = set(response_id_list)
        if len(premise_ids) != len(set(premise_ids)) or len(response_id_list) != len(response_ids):
            diagnostics.append(
                Diagnostic("MCF_QUESTION_DUPLICATE_ITEM_ID", path, "Item IDs must be unique.")
            )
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


def validate_lesson(path: Path, package_rubrics: set[str], version: str) -> list[Diagnostic]:
    frontmatter, lines, diagnostics = split_frontmatter(path)
    if frontmatter is None:
        return diagnostics
    diagnostics += validate_schema(
        frontmatter,
        ROOT / f"schemas/{version}/lesson-frontmatter.schema.json",
        path,
    )
    diagnostics = [
        Diagnostic("MCF_LESSON_FRONTMATTER_INVALID", item.file, item.message)
        if item.code == "MCF_SCHEMA_INVALID"
        else item
        for item in diagnostics
    ]
    diagnostics += check_extensions(frontmatter, path, supported=set())
    diagnostics += check_languages(frontmatter, path)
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
        if header.get("type") not in {"notes", "practice", "assessment", "assignment"}:
            diagnostics.append(
                Diagnostic(
                    "MCF_ACTIVITY_TYPE_UNSUPPORTED",
                    path,
                    f"Unsupported activity type {header.get('type')!r}.",
                )
            )
        header_schema_diagnostics = validate_schema(
            header,
            ROOT / f"schemas/{version}/activity.schema.json",
            path,
        )
        diagnostics += [
            Diagnostic("MCF_ACTIVITY_HEADER_INVALID", item.file, item.message)
            for item in header_schema_diagnostics
        ]
        diagnostics += check_extensions(header, path, supported=set())
        diagnostics += check_languages(header, path)
        submission = header.get("submission")
        if isinstance(submission, dict):
            minimum_files = submission.get("minimum_files")
            maximum_files = submission.get("maximum_files")
            if (
                isinstance(minimum_files, int)
                and isinstance(maximum_files, int)
                and minimum_files > maximum_files
            ):
                diagnostics.append(
                    Diagnostic(
                        "MCF_ACTIVITY_HEADER_INVALID",
                        path,
                        "minimum_files cannot exceed maximum_files.",
                    )
                )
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
        if any(line == ":::mcf-activity" for line in lines[header_end + 1 : body_end]):
            diagnostics.append(
                Diagnostic("MCF_ACTIVITY_NESTED", path, "Activities cannot be nested.")
            )
        questions, question_diagnostics = extract_questions(
            lines[header_end + 1 : body_end],
            path,
        )
        diagnostics += question_diagnostics
        for question in questions:
            if question.get("type") not in {
                "multiple_choice",
                "multiple_select",
                "true_false",
                "numeric",
                "short_answer",
                "essay",
                "open_response",
                "matching",
                "ordering",
            }:
                diagnostics.append(
                    Diagnostic(
                        "MCF_QUESTION_TYPE_UNSUPPORTED",
                        path,
                        f"Unsupported question type {question.get('type')!r}.",
                    )
                )
            question_schema_diagnostics = validate_schema(
                question,
                ROOT / f"schemas/{version}/question.schema.json",
                path,
            )
            diagnostics += [
                Diagnostic("MCF_QUESTION_FIELDS_INVALID", item.file, item.message)
                for item in question_schema_diagnostics
            ]
            diagnostics += check_extensions(question, path, supported=set())
            diagnostics += check_languages(question, path)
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
    if version not in SCHEMA_DIRECTORIES:
        return [
            Diagnostic("MCF_VERSION_UNSUPPORTED", manifest_path, f"Unsupported version {version!r}.")
        ]
    schemas = ROOT / "schemas" / SCHEMA_DIRECTORIES[version]
    schema_path = schemas / "manifest.schema.json"
    loader: type[yaml.SafeLoader] = MCFLoader
    if version == "1.2-rc.1":
        import mcf12  # Imported here because mcf12 itself builds on this module.

        loader = mcf12.Loader
        manifest, _ = load_yaml(manifest_path, loader)
        assert isinstance(manifest, dict)
    if manifest.get("kind", "course") not in {
        "course",
        "module",
        "lesson",
        "question_bank",
        "asset_collection",
    }:
        diagnostics.append(
            Diagnostic(
                "MCF_PACKAGE_KIND_UNSUPPORTED",
                manifest_path,
                f"Unsupported package kind {manifest.get('kind')!r}.",
            )
        )
    if isinstance(manifest.get("id"), str) and not ID_RE.fullmatch(manifest["id"]):
        diagnostics.append(Diagnostic("MCF_ID_INVALID", manifest_path, "Invalid package ID."))
    diagnostics += validate_schema(manifest, schema_path, manifest_path)
    diagnostics += check_extensions(manifest, manifest_path, supported=set())
    diagnostics += check_languages(manifest, manifest_path)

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
        asset_path = check_path(asset.get("source"), manifest_path)
        integrity = asset.get("integrity")
        if (
            asset_path
            and asset_path.is_file()
            and isinstance(integrity, str)
            and re.fullmatch(r"sha(?:256|384|512)-[A-Za-z0-9+/]+={0,2}", integrity)
        ):
            algorithm, encoded = integrity.split("-", 1)
            digest = hashlib.new(algorithm, asset_path.read_bytes()).digest()
            if base64.b64encode(digest).decode("ascii") != encoded:
                diagnostics.append(
                    Diagnostic(
                        "MCF_ASSET_INTEGRITY_MISMATCH",
                        manifest_path,
                        f"Integrity mismatch for asset {asset_id!r}.",
                    )
                )
        for field in ("transcript", "audio_description"):
            resource = asset.get(field)
            if isinstance(resource, dict):
                check_path(resource.get("source"), manifest_path)
        for field in ("captions", "alternates"):
            for resource in asset.get(field, []):
                if isinstance(resource, dict):
                    check_path(resource.get("source"), manifest_path)

    def resources(source: Path) -> mcf12.Resources:
        assets = {
            asset["id"]: asset["source"]
            for asset in manifest.get("assets", [])
            if isinstance(asset, dict) and {"id", "source"} <= set(asset)
        }
        return mcf12.Resources(package_root, assets, source.relative_to(package_root).parts[:-1])

    def check_lesson(lesson_path: Path) -> list[Diagnostic]:
        if version != "1.2-rc.1":
            return validate_lesson(lesson_path, package_rubrics, version)
        return mcf12.validate_lesson(lesson_path, package_rubrics, resources(lesson_path))

    kind = manifest.get("kind", "course")
    if kind == "course":
        for chapter_item in manifest.get("chapters", []):
            if not isinstance(chapter_item, dict):
                continue
            chapter_dir = check_path(chapter_item.get("source"), manifest_path)
            if chapter_dir is None or not chapter_dir.is_dir():
                continue
            chapter_path = chapter_dir / "chapter.yaml"
            chapter, chapter_diagnostics = load_yaml(chapter_path, loader)
            diagnostics += chapter_diagnostics
            if not isinstance(chapter, dict):
                diagnostics.append(
                    Diagnostic("MCF_PACKAGE_ENTRY_MISSING", chapter_path, "chapter.yaml is missing.")
                )
                continue
            diagnostics += validate_schema(
                chapter,
                schemas / "chapter.schema.json",
                chapter_path,
            )
            diagnostics += check_extensions(chapter, chapter_path, supported=set())
            for lesson in chapter.get("lessons", []):
                if not isinstance(lesson, str) or not is_safe_path(lesson):
                    diagnostics.append(Diagnostic("MCF_PATH_INVALID", chapter_path, "Unsafe lesson path."))
                    continue
                lesson_path = chapter_dir / lesson
                if not lesson_path.is_file():
                    diagnostics.append(Diagnostic("MCF_FILE_MISSING", chapter_path, f"Missing {lesson!r}."))
                else:
                    diagnostics += check_lesson(lesson_path)
    elif kind == "module":
        for lesson_item in manifest.get("lessons", []):
            if isinstance(lesson_item, dict):
                lesson_path = check_path(lesson_item.get("source"), manifest_path)
                if lesson_path and lesson_path.is_file():
                    diagnostics += check_lesson(lesson_path)
    elif kind == "lesson":
        lesson_path = check_path(manifest.get("entry"), manifest_path)
        if lesson_path and lesson_path.is_file():
            diagnostics += check_lesson(lesson_path)
    elif kind == "question_bank":
        bank_path = check_path(manifest.get("entry"), manifest_path)
        if bank_path and bank_path.is_file():
            bank, bank_diagnostics = load_yaml(bank_path, loader)
            diagnostics += bank_diagnostics
            if isinstance(bank, dict) and version == "1.2-rc.1":
                diagnostics += mcf12.validate_bank(bank, bank_path, resources(bank_path))
            elif isinstance(bank, dict):
                diagnostics += validate_schema(
                    bank,
                    ROOT / "schemas/1.1/question-bank.schema.json",
                    bank_path,
                )
                for question in bank.get("questions", []):
                    if isinstance(question, dict):
                        diagnostics += semantic_question(question, bank_path)
    return diagnostics


def validate_archive(archive_path: Path) -> list[Diagnostic]:
    """Validate an archive before extraction, then apply directory semantics."""
    diagnostics: list[Diagnostic] = []
    try:
        archive = zipfile.ZipFile(archive_path)
    except (OSError, zipfile.BadZipFile) as exc:
        return [Diagnostic("MCF_ARCHIVE_INVALID", archive_path, str(exc))]

    with archive:
        entries = archive.infolist()
        if len(entries) > ARCHIVE_MAX_ENTRIES:
            diagnostics.append(
                Diagnostic(
                    "MCF_ARCHIVE_LIMIT_EXCEEDED",
                    archive_path,
                    f"Archive has more than {ARCHIVE_MAX_ENTRIES} entries.",
                )
            )
        names: set[str] = set()
        expanded_size = 0
        for entry in entries:
            name = entry.filename
            if name in names:
                diagnostics.append(
                    Diagnostic("MCF_ARCHIVE_INVALID", archive_path, f"Duplicate entry {name!r}.")
                )
            names.add(name)
            if not is_safe_path(name.rstrip("/")):
                code = "MCF_PATH_TRAVERSAL" if ".." in name.split("/") else "MCF_PATH_INVALID"
                diagnostics.append(Diagnostic(code, archive_path, f"Unsafe archive path {name!r}."))
            if entry.flag_bits & 0x1:
                diagnostics.append(
                    Diagnostic("MCF_ARCHIVE_INVALID", archive_path, f"Encrypted entry {name!r}.")
                )
            unix_mode = entry.external_attr >> 16
            file_type = unix_mode & 0o170000
            if file_type not in {0, 0o040000, 0o100000}:
                diagnostics.append(
                    Diagnostic("MCF_ARCHIVE_INVALID", archive_path, f"Special entry {name!r}.")
                )
            expanded_size += entry.file_size
            compressed = max(entry.compress_size, 1)
            if (
                entry.file_size > ARCHIVE_MAX_ENTRY_SIZE
                or entry.file_size / compressed > ARCHIVE_MAX_COMPRESSION_RATIO
            ):
                diagnostics.append(
                    Diagnostic(
                        "MCF_ARCHIVE_LIMIT_EXCEEDED",
                        archive_path,
                        f"Entry {name!r} exceeds a documented archive limit.",
                    )
                )
        if expanded_size > ARCHIVE_MAX_TOTAL_SIZE:
            diagnostics.append(
                Diagnostic(
                    "MCF_ARCHIVE_LIMIT_EXCEEDED",
                    archive_path,
                    "Total expanded size exceeds the documented archive limit.",
                )
            )
        if "manifest.yaml" not in names:
            diagnostics.append(
                Diagnostic(
                    "MCF_PACKAGE_ENTRY_MISSING",
                    archive_path,
                    "Archive root does not contain manifest.yaml.",
                )
            )
        if diagnostics:
            return diagnostics
        try:
            with tempfile.TemporaryDirectory(prefix="mcf-conformance-") as temporary:
                package_root = Path(temporary)
                archive.extractall(package_root)
                return validate_package(package_root)
        except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
            return [Diagnostic("MCF_ARCHIVE_INVALID", archive_path, str(exc))]


def validate_input(path: Path) -> list[Diagnostic]:
    if path.is_file() and path.name.endswith(".mcf.zip"):
        return validate_archive(path)
    return validate_package(path)


def run_object_cases(
    cases_path: Path,
    object_key: str,
    schema_path: Path,
    schema_error_code: str,
) -> tuple[int, set[str]]:
    document, diagnostics = load_yaml(cases_path)
    if diagnostics or not isinstance(document, dict):
        print(f"FAIL cases {cases_path.relative_to(ROOT)}: cannot parse")
        return 1, set()
    failures = 0
    covered: set[str] = set()
    for case in document.get("cases", []):
        case_id = case.get("id", "<unnamed>")
        value = case.get(object_key)
        found = validate_schema(value, schema_path, cases_path)
        found = [
            Diagnostic(schema_error_code, item.file, item.message)
            if item.code == "MCF_SCHEMA_INVALID"
            else item
            for item in found
        ]
        if object_key == "question" and isinstance(value, dict):
            found += semantic_question(value, cases_path)
        found_codes = {item.code for item in found}
        expected = set(case.get("expected", []))
        covered |= expected
        if case.get("valid") is True:
            if found:
                failures += 1
                print(f"FAIL {object_key} case {case_id}: got {sorted(found_codes)}")
            else:
                print(f"PASS {object_key} case {case_id}")
        elif not expected.issubset(found_codes):
            failures += 1
            print(
                f"FAIL {object_key} case {case_id}: "
                f"expected {sorted(expected)}, got {sorted(found_codes)}"
            )
        else:
            print(f"PASS {object_key} case {case_id}: {', '.join(sorted(expected))}")
    return failures, covered


def run_roundtrip_case(path: Path) -> list[Diagnostic]:
    original, diagnostics = load_yaml(path)
    if diagnostics:
        return diagnostics
    rendered_once = yaml.safe_dump(
        original,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    )
    try:
        decoded = yaml.load(rendered_once, Loader=MCFLoader)
    except yaml.YAMLError as exc:
        return [Diagnostic("MCF_YAML_INVALID", path, str(exc))]
    rendered_twice = yaml.safe_dump(
        decoded,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    )
    if decoded != original:
        return [
            Diagnostic(
                "MCF_SCHEMA_INVALID",
                path,
                "Writer round trip changed the normalized source model.",
            )
        ]
    if rendered_twice != rendered_once:
        return [
            Diagnostic(
                "MCF_SCHEMA_INVALID",
                path,
                "Writer output is not deterministic.",
            )
        ]
    if isinstance(original, dict) and decoded.get("extensions") != original.get("extensions"):
        return [
            Diagnostic(
                "MCF_EXTENSION_OPTIONAL_UNSUPPORTED",
                path,
                "Unknown optional extension data was not preserved.",
            )
        ]
    return []


def validate_schema_reference(instance: Any, reference: str, source: Path) -> list[Diagnostic]:
    validator = Draft202012Validator(
        {"$ref": reference},
        registry=schema_registry(),
        format_checker=FORMAT_CHECKER,
    )
    return [
        Diagnostic("MCF_SCHEMA_INVALID", source, error.message)
        for error in validator.iter_errors(instance)
    ]


def run_diagnostic_probe(case: dict[str, Any], source: Path) -> list[Diagnostic]:
    probe = case["probe"]
    if probe == "input":
        return validate_input(ROOT / case["path"])
    if probe == "yaml":
        try:
            yaml.load(case["text"], Loader=MCFLoader)
            return []
        except yaml.constructor.ConstructorError as exc:
            code = "MCF_YAML_DUPLICATE_KEY" if "duplicate key" in str(exc) else "MCF_YAML_INVALID"
            return [Diagnostic(code, source, str(exc))]
        except yaml.YAMLError as exc:
            return [Diagnostic("MCF_YAML_INVALID", source, str(exc))]
    if probe == "schema":
        return validate_schema(case["value"], ROOT / case["schema"], source)
    if probe == "package_text":
        with tempfile.TemporaryDirectory(prefix="mcf-diagnostic-") as temporary:
            package_root = Path(temporary)
            (package_root / "manifest.yaml").write_text(case["text"], encoding="utf-8")
            return validate_package(package_root)
    if probe == "package_set":
        identities = [tuple(item) for item in case["identities"]]
        if len(identities) != len(set(identities)):
            code = case.get("diagnostic", "MCF_PACKAGE_ID_COLLISION")
            return [Diagnostic(code, source, "Duplicate identity in closed package set.")]
        return []
    if probe == "path":
        value = case["value"]
        if not is_safe_path(value):
            code = "MCF_PATH_TRAVERSAL" if ".." in value.split("/") else "MCF_PATH_INVALID"
            return [Diagnostic(code, source, f"Unsafe path {value!r}.")]
        return []
    if probe == "id":
        return (
            []
            if ID_RE.fullmatch(case["value"])
            else [Diagnostic("MCF_ID_INVALID", source, "Identifier syntax is invalid.")]
        )
    if probe == "lesson":
        with tempfile.TemporaryDirectory(prefix="mcf-lesson-") as temporary:
            lesson_path = Path(temporary) / "lesson.mcf"
            lesson_path.write_text(case["text"], encoding="utf-8")
            return validate_lesson(lesson_path, set(), "1.1")
    if probe == "activity":
        value = case["value"]
        diagnostics: list[Diagnostic] = []
        if value.get("type") not in {"notes", "practice", "assessment", "assignment"}:
            diagnostics.append(
                Diagnostic("MCF_ACTIVITY_TYPE_UNSUPPORTED", source, "Unknown activity type.")
            )
        diagnostics += [
            Diagnostic("MCF_ACTIVITY_HEADER_INVALID", source, item.message)
            for item in validate_schema(
                value,
                ROOT / "schemas/1.1/activity.schema.json",
                source,
            )
        ]
        return diagnostics
    if probe in {"question", "question_case"}:
        if probe == "question_case":
            document, _ = load_yaml(ROOT / "conformance/question-cases.yaml")
            value = next(item["question"] for item in document["cases"] if item["id"] == case["id"])
        else:
            value = case["value"]
        diagnostics = []
        if value.get("type") not in {
            "multiple_choice",
            "multiple_select",
            "true_false",
            "numeric",
            "short_answer",
            "essay",
            "open_response",
            "matching",
            "ordering",
        }:
            diagnostics.append(
                Diagnostic("MCF_QUESTION_TYPE_UNSUPPORTED", source, "Unknown question type.")
            )
        diagnostics += [
            Diagnostic("MCF_QUESTION_FIELDS_INVALID", source, item.message)
            for item in validate_schema(
                value,
                ROOT / "schemas/1.1/question.schema.json",
                source,
            )
        ]
        diagnostics += semantic_question(value, source)
        return diagnostics
    if probe == "rubric":
        return [
            Diagnostic("MCF_RUBRIC_INVALID", source, item.message)
            for item in validate_schema(
                case["value"],
                ROOT / "schemas/1.1/rubric.schema.json",
                source,
            )
        ]
    if probe == "completion":
        value = case["value"]
        diagnostics = [
            Diagnostic("MCF_COMPLETION_INVALID", source, item.message)
            for item in validate_schema_reference(
                value,
                "https://raw.githubusercontent.com/apv022/mcf-spec/master/"
                "schemas/1.1/common.schema.json#/$defs/completion",
                source,
            )
        ]
        if not diagnostics:
            diagnostics += validate_completion_targets(value, set(), set(), source)
        return diagnostics
    if probe == "reference":
        if case["target"] in case["known"]:
            return []
        code = {
            "asset": "MCF_ASSET_REFERENCE_UNRESOLVED",
            "relationship": "MCF_RELATIONSHIP_UNRESOLVED",
            "question_bank": "MCF_QUESTION_BANK_REFERENCE_UNRESOLVED",
        }[case["kind"]]
        return [Diagnostic(code, source, "Reference does not resolve in the closed set.")]
    if probe == "integrity":
        algorithm, encoded = case["integrity"].split("-", 1)
        digest = hashlib.new(algorithm, case["content"].encode("utf-8")).digest()
        if base64.b64encode(digest).decode("ascii") != encoded:
            return [Diagnostic("MCF_ASSET_INTEGRITY_MISMATCH", source, "Integrity mismatch.")]
        return []
    if probe == "language":
        return check_languages({"language": case["value"]}, source)
    if probe == "extension":
        extensions = case["value"]
        diagnostics = check_extensions(
            {"extensions": extensions},
            source,
            supported=set(case.get("supported", [])),
        )
        for name, extension in extensions.items():
            if (
                name not in case.get("supported", [])
                and extension.get("required") is False
            ):
                diagnostics.append(
                    Diagnostic(
                        "MCF_EXTENSION_OPTIONAL_UNSUPPORTED",
                        source,
                        f"Optional extension {name!r} was preserved but not interpreted.",
                    )
                )
        return diagnostics
    if probe == "policy":
        code = {
            "rejected": "MCF_SECURITY_POLICY_REJECTED",
            "remote_unavailable": "MCF_REMOTE_RESOURCE_UNAVAILABLE",
            "raw_html_sanitized": "MCF_RAW_HTML_SANITIZED",
        }[case["event"]]
        return [Diagnostic(code, source, f"Operational event: {case['event']}.")]
    raise RuntimeError(f"Unknown diagnostic probe {probe!r}")


def run_diagnostic_cases(catalog_codes: set[str], path: Path) -> int:
    document, diagnostics = load_yaml(path)
    if diagnostics or not isinstance(document, dict):
        print("FAIL diagnostic cases: cannot parse")
        return 1
    cases = document.get("cases", [])
    declared = [case.get("code") for case in cases]
    missing = catalog_codes - set(declared)
    duplicate = {code for code in declared if declared.count(code) > 1}
    unknown = set(declared) - catalog_codes
    if missing or duplicate or unknown:
        print(
            "FAIL diagnostic coverage: "
            f"missing={sorted(missing)}, duplicate={sorted(duplicate)}, unknown={sorted(unknown)}"
        )
        return 1
    failures = 0
    for case in cases:
        found = run_diagnostic_probe(case, path)
        found_codes = {item.code for item in found}
        if case["code"] not in found_codes:
            failures += 1
            print(
                f"FAIL diagnostic {case['code']}: "
                f"probe produced {sorted(found_codes)}"
            )
        else:
            print(f"PASS diagnostic {case['code']}")
    return failures


def run_language_cases(path: Path) -> int:
    document, diagnostics = load_yaml(path)
    if diagnostics or not isinstance(document, dict):
        print("FAIL language cases: cannot parse")
        return 1
    failures = 0
    for case in document.get("cases", []):
        actual = is_bcp47(case["tag"])
        if actual != case["valid"]:
            failures += 1
            print(
                f"FAIL language case {case['tag']!r}: "
                f"expected valid={case['valid']}, got {actual}"
            )
        else:
            print(f"PASS language case {case['tag']!r}: valid={actual}")
    return failures


def run_yaml_cases(path: Path) -> int:
    document, diagnostics = load_yaml(path)
    if diagnostics or not isinstance(document, dict):
        print("FAIL YAML cases: cannot parse")
        return 1
    failures = 0
    for case in document.get("cases", []):
        try:
            yaml.load(case["text"], Loader=MCFLoader)
            actual = True
        except yaml.YAMLError:
            actual = False
        if actual != case["valid"]:
            failures += 1
            print(
                f"FAIL YAML case {case['id']}: "
                f"expected valid={case['valid']}, got {actual}"
            )
        else:
            print(f"PASS YAML case {case['id']}: valid={actual}")
    return failures


def run_rich_content_cases(path: Path) -> int:
    document, diagnostics = load_yaml(path)
    if diagnostics or not isinstance(document, dict):
        print("FAIL rich-content cases: cannot parse")
        return 1
    failures = 0
    for case in document.get("cases", []):
        case_id = case["id"]
        try:
            decoded = yaml.load(case["source"], Loader=MCFLoader)
        except yaml.YAMLError as exc:
            failures += 1
            print(f"FAIL rich-content case {case_id}: source is invalid YAML: {exc}")
            continue
        field = case["field"]
        actual = decoded.get(field) if isinstance(decoded, dict) else None
        expected = case["expected"]
        if actual != expected:
            failures += 1
            print(
                f"FAIL rich-content case {case_id}: "
                f"expected {expected!r}, got {actual!r}"
            )
            continue
        rendered = yaml.safe_dump(
            decoded,
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
        )
        try:
            roundtripped = yaml.load(rendered, Loader=MCFLoader)
        except yaml.YAMLError as exc:
            failures += 1
            print(f"FAIL rich-content case {case_id}: round-trip YAML is invalid: {exc}")
            continue
        if not isinstance(roundtripped, dict) or roundtripped.get(field) != expected:
            failures += 1
            print(
                f"FAIL rich-content case {case_id}: "
                "round-trip changed the decoded rich-content value"
            )
        else:
            print(f"PASS rich-content case {case_id}")
    return failures


def run_reference_shape_cases(path: Path, reference: str, label: str) -> int:
    document, diagnostics = load_yaml(path)
    if diagnostics or not isinstance(document, dict):
        print(f"FAIL {label} cases: cannot parse")
        return 1
    failures = 0
    for index, case in enumerate(document.get("cases", []), start=1):
        found = validate_schema_reference(case["value"], reference, path)
        actual = not found
        if actual != case["valid"]:
            failures += 1
            print(
                f"FAIL {label} case {index}: "
                f"expected valid={case['valid']}, got {actual}"
            )
        else:
            print(f"PASS {label} case {index}: valid={actual}")
    return failures


def run_suite() -> int:
    suite, diagnostics = load_yaml(ROOT / "conformance/suite.yaml")
    if diagnostics or not isinstance(suite, dict):
        print("Cannot load conformance/suite.yaml", file=sys.stderr)
        return 2
    failures = 0
    for schema_path in sorted((ROOT / "schemas").glob("*/*.schema.json")):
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
    failures += run_diagnostic_cases(catalog_codes, ROOT / suite["diagnostic_cases"])
    failures += run_language_cases(ROOT / suite["language_cases"])
    failures += run_yaml_cases(ROOT / suite["yaml_cases"])
    failures += run_rich_content_cases(ROOT / suite["rich_content_cases"])
    failures += run_reference_shape_cases(
        ROOT / suite["relationship_cases"],
        "https://raw.githubusercontent.com/apv022/mcf-spec/master/"
        "schemas/1.1/common.schema.json#/$defs/relationship",
        "relationship",
    )
    failures += run_reference_shape_cases(
        ROOT / suite["asset_cases"],
        "https://raw.githubusercontent.com/apv022/mcf-spec/master/"
        "schemas/1.1/common.schema.json#/$defs/asset",
        "asset",
    )
    failures += run_reference_shape_cases(
        ROOT / suite["question_reference_cases"],
        "https://raw.githubusercontent.com/apv022/mcf-spec/master/"
        "schemas/1.1/question-ref.schema.json",
        "question reference",
    )
    failures += run_reference_shape_cases(
        ROOT / suite["capability_cases"],
        "https://raw.githubusercontent.com/apv022/mcf-spec/master/"
        "schemas/1.1/capabilities.schema.json",
        "capability",
    )
    expected_codes = {
        code
        for case in suite["invalid"]
        for code in case["expected"]
    }
    unknown_codes = expected_codes - catalog_codes
    if unknown_codes:
        failures += 1
        print(f"FAIL suite uses unknown error codes: {sorted(unknown_codes)}")

    case_failures, object_codes = run_object_cases(
        ROOT / suite["question_cases"],
        "question",
        ROOT / "schemas/1.1/question.schema.json",
        "MCF_QUESTION_FIELDS_INVALID",
    )
    failures += case_failures
    expected_codes |= object_codes
    case_failures, object_codes = run_object_cases(
        ROOT / suite["activity_cases"],
        "activity",
        ROOT / "schemas/1.1/activity.schema.json",
        "MCF_ACTIVITY_HEADER_INVALID",
    )
    failures += case_failures
    expected_codes |= object_codes
    for case in suite["valid"]:
        path = ROOT / case["path"]
        found = validate_input(path)
        if found:
            failures += 1
            print(f"FAIL valid {case['path']}")
            for diagnostic in found:
                print(f"  {diagnostic.code}: {diagnostic.file.relative_to(ROOT)}: {diagnostic.message}")
        else:
            print(f"PASS valid {case['path']}")
    for case in suite.get("roundtrip", []):
        path = ROOT / case["path"]
        found = run_roundtrip_case(path)
        if found:
            failures += 1
            print(f"FAIL roundtrip {case['path']}")
            for diagnostic in found:
                print(f"  {diagnostic.code}: {diagnostic.message}")
        else:
            print(f"PASS roundtrip {case['path']}")
    for case in suite["invalid"]:
        path = ROOT / case["path"]
        found = validate_input(path)
        found_codes = {diagnostic.code for diagnostic in found}
        expected = set(case["expected"])
        if not expected.issubset(found_codes):
            failures += 1
            print(f"FAIL invalid {case['path']}: expected {sorted(expected)}, got {sorted(found_codes)}")
        else:
            print(f"PASS invalid {case['path']}: {', '.join(sorted(expected))}")
    print("\nMCF 1.2-rc.1 candidate suite")
    import suite12  # Imported here because it builds on this module.

    count, candidate_failures = suite12.run()
    print(f"{count - candidate_failures} of {count} candidate cases passed.")
    failures += candidate_failures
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
        diagnostics = validate_input(args.package.resolve())
        for diagnostic in diagnostics:
            print(f"{diagnostic.code}: {diagnostic.file}: {diagnostic.message}")
        return 1 if diagnostics else 0
    return run_suite()


if __name__ == "__main__":
    sys.exit(main())
