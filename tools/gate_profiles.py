#!/usr/bin/env python3
"""Validate the two writer context packages and their runtime CORE byte copy."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROFILES = {
    "semantic-cores-devwriter": ("PROFILE.md", "CORE.md"),
    "semantic-cores-writer-baseline": ("PROFILE.md",),
}


class ProfileError(ValueError):
    """A package defect, including its location."""


def _fail(code: str, path: object, detail: str) -> None:
    raise ProfileError(f"{code}: {path}: {detail}")


def _read(path: Path) -> bytes:
    if path.is_symlink():
        _fail("PACKAGE_SHAPE", path, "symlinks are not allowed")
    try:
        return path.read_bytes()
    except OSError as error:
        _fail("READ_ERROR", path, str(error))


def _inventory(path: Path, expected: set[str]) -> None:
    if path.is_symlink():
        _fail("PACKAGE_SHAPE", path, "symlinks are not allowed")
    try:
        actual = {entry.name for entry in path.iterdir()}
    except OSError as error:
        _fail("READ_ERROR", path, str(error))
    if actual != expected:
        _fail(
            "PACKAGE_SHAPE",
            path,
            f"missing={sorted(expected - actual)}, extra={sorted(actual - expected)}",
        )


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def _compare(actual: object, expected: object, location: str) -> None:
    # Strict types also reject JSON true/1.0 as schema_version 1.
    if type(actual) is not type(expected):
        _fail("MANIFEST_SHAPE", location, f"expected {expected!r}, got {actual!r}")
    if isinstance(expected, dict):
        missing = sorted(expected.keys() - actual.keys())
        extra = sorted(actual.keys() - expected.keys())
        if missing or extra:
            _fail("MANIFEST_SHAPE", location, f"missing={missing}, extra={extra}")
        for key, value in expected.items():
            _compare(actual[key], value, f"{location}.{key}")
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            _fail("MANIFEST_SHAPE", location, f"expected {expected!r}, got {actual!r}")
        for index, value in enumerate(expected):
            _compare(actual[index], value, f"{location}[{index}]")
    elif actual != expected:
        _fail("MANIFEST_SHAPE", location, f"expected {expected!r}, got {actual!r}")


def gate(project: Path) -> None:
    """Refuse any deviation from the two standalone package definitions."""
    runtime_path = project / "cores" / "developer-writer" / "CORE.md"
    runtime_core = _read(runtime_path)
    for name, modules in PROFILES.items():
        package = project / "agents" / "profiles" / name
        _inventory(package, {"agent-context.json", "context"})
        _inventory(package / "context", set(modules))
        manifest_path = package / "agent-context.json"
        raw_manifest = _read(manifest_path)
        try:
            manifest = json.loads(raw_manifest, object_pairs_hook=_unique_object)
        except (ValueError, UnicodeDecodeError) as error:
            _fail("MANIFEST_INVALID", manifest_path, str(error))
        expected = {
            "schema_version": 1,
            "name": name,
            "version": "1.0.0",
            "context": {
                "modules": [
                    {"path": module, "class": "root", "environments": ["codex_cli"]}
                    for module in modules
                ],
            },
        }
        _compare(manifest, expected, str(manifest_path))
        identity_path = package / "context" / "PROFILE.md"
        if _read(identity_path) != f"Profile: {name}\n".encode():
            _fail(
                "IDENTITY_DRIFT", identity_path, f"expected one line: Profile: {name}"
            )
        if "CORE.md" in modules:
            core_path = package / "context" / "CORE.md"
            packaged_core = _read(core_path)
            if packaged_core != runtime_core:
                _fail("CORE_DRIFT", core_path, f"bytes differ from {runtime_path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="repository root (default: the checkout containing this tool)",
    )
    args = parser.parse_args(argv)
    try:
        gate(args.project)
    except ProfileError as error:
        print(error, file=sys.stderr)
        return 1
    print("OK: writer profile packages match; CORE.md bytes identical")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
