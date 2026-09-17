#!/usr/bin/env python3
"""Verify an offline fixture directory against its pinned manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any


class VerificationError(ValueError):
    """A named, fail-closed fixture verification error."""

    def __init__(self, code: str, source: str, detail: str) -> None:
        self.code = code
        self.source = source
        self.detail = detail
        super().__init__(f"{code}: {source}: {detail}")


MANIFEST_REQUIRED_FIELDS = frozenset(
    {"schema_version", "source_repository", "pinned_commit", "pinned_date", "files"}
)
FILE_REQUIRED_FIELDS = frozenset(
    {"path", "language", "sha256", "size_bytes", "source_path"}
)
SHA1_RE = re.compile(r"[0-9a-fA-F]{40}")
SHA256_RE = re.compile(r"[0-9a-fA-F]{64}")
ROOT_RESERVED_FILES = frozenset({"manifest.json", "README.md"})


def _load_manifest(root: Path) -> dict[str, Any]:
    if not root.exists():
        raise VerificationError("FIXTURE_ROOT_MISSING", str(root), "fixture directory does not exist")
    if not root.is_dir():
        raise VerificationError("FIXTURE_ROOT_INVALID", str(root), "fixture path is not a directory")

    manifest_path = root / "manifest.json"
    try:
        document = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise VerificationError("MANIFEST_MISSING", str(manifest_path), "file does not exist") from error
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise VerificationError("MANIFEST_INVALID", str(manifest_path), str(error)) from error

    if not isinstance(document, dict):
        raise VerificationError("MANIFEST_INVALID", str(manifest_path), "top-level JSON value must be an object")
    missing = sorted(MANIFEST_REQUIRED_FIELDS - document.keys())
    if missing:
        raise VerificationError(
            "MANIFEST_INVALID", str(manifest_path), f"missing field(s): {', '.join(missing)}"
        )
    if type(document["schema_version"]) is not int or document["schema_version"] != 1:
        raise VerificationError("MANIFEST_INVALID", str(manifest_path), "schema_version must be integer 1")
    for field in ("source_repository", "pinned_date"):
        if not isinstance(document[field], str) or not document[field].strip():
            raise VerificationError("MANIFEST_INVALID", str(manifest_path), f"{field} must be a non-empty string")

    pinned_commit = document["pinned_commit"]
    if not isinstance(pinned_commit, str) or SHA1_RE.fullmatch(pinned_commit) is None:
        raise VerificationError(
            "PINNED_COMMIT_INVALID",
            str(manifest_path),
            "pinned_commit must be a 40-character hexadecimal Git commit",
        )
    if not isinstance(document["files"], list):
        raise VerificationError("MANIFEST_INVALID", str(manifest_path), "files must be a list")
    return document


def _safe_relative_path(value: object, source: str, field: str) -> PurePosixPath:
    if not isinstance(value, str) or not value:
        raise VerificationError("FILE_ENTRY_INVALID", source, f"{field} must be a non-empty string")
    if "\\" in value:
        raise VerificationError("FILE_PATH_INVALID", source, f"{field} must use POSIX separators")
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or "." in path.parts or ".." in path.parts:
        raise VerificationError("FILE_PATH_INVALID", source, f"unsafe relative {field} {value!r}")
    if path.as_posix() != value:
        raise VerificationError("FILE_PATH_INVALID", source, f"non-canonical relative {field} {value!r}")
    return path


def _validate_entries(manifest: dict[str, Any], manifest_path: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    for index, raw in enumerate(manifest["files"]):
        source = f"{manifest_path}[files][{index}]"
        if not isinstance(raw, dict):
            raise VerificationError("FILE_ENTRY_INVALID", source, "entry must be an object")
        missing = sorted(FILE_REQUIRED_FIELDS - raw.keys())
        if missing:
            raise VerificationError("FILE_ENTRY_INVALID", source, f"missing field(s): {', '.join(missing)}")

        relative = _safe_relative_path(raw["path"], source, "path")
        path_text = relative.as_posix()
        if path_text in ROOT_RESERVED_FILES:
            raise VerificationError("FILE_PATH_INVALID", source, f"{path_text!r} is reserved")
        if path_text in seen_paths:
            raise VerificationError("DUPLICATE_PATH", source, f"path {path_text!r} appears more than once")
        seen_paths.add(path_text)

        language = raw["language"]
        if not isinstance(language, str) or not language.strip():
            raise VerificationError("FILE_ENTRY_INVALID", source, "language must be a non-empty string")
        if relative.parts[0] != language:
            raise VerificationError("LANGUAGE_MISMATCH", source, f"path {path_text!r} is not under {language!r}")

        digest = raw["sha256"]
        if not isinstance(digest, str) or SHA256_RE.fullmatch(digest) is None:
            raise VerificationError("FILE_ENTRY_INVALID", source, "sha256 must be 64 hexadecimal characters")

        size = raw["size_bytes"]
        if type(size) is not int or size < 0:
            raise VerificationError("FILE_ENTRY_INVALID", source, "size_bytes must be a non-negative integer")

        _safe_relative_path(raw["source_path"], source, "source_path")
        entries.append(dict(raw))
    return entries


def _fixture_paths(root: Path) -> set[str]:
    paths: set[str] = set()
    for path in root.rglob("*"):
        if path.is_file() and not path.is_symlink():
            relative = path.relative_to(root).as_posix()
            if relative not in ROOT_RESERVED_FILES:
                paths.add(relative)
        elif path.is_symlink():
            paths.add(path.relative_to(root).as_posix())
    return paths


def verify(root: Path) -> int:
    """Verify all declared bytes and the complete fixture inventory offline."""

    manifest = _load_manifest(root)
    entries = _validate_entries(manifest, root / "manifest.json")
    declared_paths = {entry["path"] for entry in entries}

    unexpected = sorted(_fixture_paths(root) - declared_paths)
    if unexpected:
        raise VerificationError("UNMANIFESTED_FILE", str(root), unexpected[0])
    missing = sorted(declared_paths - _fixture_paths(root))
    if missing:
        raise VerificationError("FILE_MISSING", str(root), missing[0])

    for entry in entries:
        relative = PurePosixPath(entry["path"])
        fixture = root.joinpath(*relative.parts)
        if fixture.is_symlink():
            raise VerificationError("FILE_UNSAFE", str(fixture), "fixture files must not be symlinks")
        try:
            data = fixture.read_bytes()
        except OSError as error:
            raise VerificationError("FILE_UNREADABLE", str(fixture), str(error)) from error
        actual_size = len(data)
        if actual_size != entry["size_bytes"]:
            raise VerificationError(
                "SIZE_MISMATCH",
                str(fixture),
                f"expected {entry['size_bytes']}, got {actual_size}",
            )
        actual_digest = hashlib.sha256(data).hexdigest()
        if actual_digest.lower() != entry["sha256"].lower():
            raise VerificationError(
                "SHA256_MISMATCH",
                str(fixture),
                f"expected {entry['sha256']}, got {actual_digest}",
            )
    return len(entries)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path("fixtures/blog"))
    args = parser.parse_args(argv)
    try:
        count = verify(args.root)
    except VerificationError as error:
        print(error, file=sys.stderr)
        return 1

    print(f"OK: verified {count} fixtures at pinned commit {json.loads((args.root / 'manifest.json').read_text(encoding='utf-8'))['pinned_commit']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
