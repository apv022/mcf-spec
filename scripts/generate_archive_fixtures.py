#!/usr/bin/env python3
"""Generate byte-reproducible ZIP fixtures used by the conformance suite."""

from __future__ import annotations

import shutil
import warnings
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "fixtures/archives"
FIXED_TIME = (2025, 1, 1, 0, 0, 0)


def entry(name: str, data: bytes, mode: int = 0o100644) -> tuple[zipfile.ZipInfo, bytes]:
    info = zipfile.ZipInfo(name, FIXED_TIME)
    info.create_system = 3
    info.external_attr = mode << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    return info, data


def write(name: str, entries: list[tuple[zipfile.ZipInfo, bytes]]) -> None:
    with zipfile.ZipFile(
        OUTPUT / name,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
        strict_timestamps=True,
    ) as archive:
        for info, data in entries:
            archive.writestr(info, data)


def main() -> None:
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True)

    source = ROOT / "fixtures/valid/lesson"
    valid_entries = [
        entry(path.relative_to(source).as_posix(), path.read_bytes())
        for path in sorted(source.rglob("*"))
        if path.is_file()
    ]
    write("valid-lesson.mcf.zip", valid_entries)
    write("missing-manifest.mcf.zip", [entry("readme.txt", b"not a package\n")])
    write(
        "path-traversal.mcf.zip",
        [
            entry("manifest.yaml", (source / "manifest.yaml").read_bytes()),
            entry("../escape.txt", b"escape\n"),
        ],
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        duplicate = entry("manifest.yaml", (source / "manifest.yaml").read_bytes())
        write("duplicate-entry.mcf.zip", [duplicate, duplicate])
    write(
        "special-entry.mcf.zip",
        [
            entry("manifest.yaml", (source / "manifest.yaml").read_bytes()),
            entry("link", b"lesson.mcf", 0o120777),
        ],
    )
    write(
        "limit-exceeded.mcf.zip",
        [
            entry("manifest.yaml", (source / "manifest.yaml").read_bytes()),
            entry("compressed-bomb.bin", b"\0" * (256 * 1024)),
        ],
    )


if __name__ == "__main__":
    main()
