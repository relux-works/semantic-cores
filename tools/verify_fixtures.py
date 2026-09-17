#!/usr/bin/env python3
"""Verify an offline fixture directory against its pinned manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any


class VerificationError(ValueError):
    """A named, fail-closed fixture verification error."""

    def __init__(self, code: str, detail: str, source: str | None = None) -> None:
        self.code = code
        self.detail = detail
        self.source = source
        super().__init__(self.__str__())

    def __str__(self) -> str:
        if self.source:
            return f"{self.code}: {self.source}: {self.detail}"
        return f"{self.code}: {self.detail}"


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
    if root.is_symlink():
        raise VerificationError("SYMLINK_NOT_ALLOWED", "fixture root")
    if not root.exists():
        raise VerificationError("FIXTURE_ROOT_MISSING", "fixture directory does not exist", str(root))
    if not root.is_dir():
        raise VerificationError("FIXTURE_ROOT_INVALID", "fixture path is not a directory", str(root))

    manifest_path = root / "manifest.json"
    if manifest_path.is_symlink():
        raise VerificationError("SYMLINK_NOT_ALLOWED", "manifest.json")
    try:
        document = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise VerificationError("MANIFEST_MISSING", "manifest.json") from error
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise VerificationError("MANIFEST_INVALID", str(error)) from error

    if not isinstance(document, dict):
        # Keep the original compact diagnostic stable at the CLI boundary.
        raise VerificationError("MANIFEST_INVALID", "top-level JSON value must be an object")
    missing = sorted(MANIFEST_REQUIRED_FIELDS - document.keys())
    if missing:
        raise VerificationError("MANIFEST_FIELD_MISSING", ", ".join(missing))
    if type(document["schema_version"]) is not int or document["schema_version"] != 1:
        raise VerificationError("MANIFEST_INVALID", "unsupported schema")
    for field in ("source_repository", "pinned_date"):
        if not isinstance(document[field], str) or not document[field].strip():
            raise VerificationError("MANIFEST_INVALID", f"{field} must be a non-empty string")

    pinned_commit = document["pinned_commit"]
    if not isinstance(pinned_commit, str) or SHA1_RE.fullmatch(pinned_commit) is None:
        raise VerificationError(
            "PINNED_COMMIT_INVALID",
            "pinned_commit must be a 40-character hexadecimal Git commit",
        )
    if not isinstance(document["files"], list):
        raise VerificationError("MANIFEST_INVALID", "files must be a list")
    return document


def _safe_relative_path(value: object, source: str, field: str) -> PurePosixPath:
    if not isinstance(value, str) or not value:
        raise VerificationError("FILE_ENTRY_INVALID", f"{field} must be a non-empty string", source)
    if "\x00" in value:
        if field == "path":
            raise VerificationError("FILE_PATH_INVALID", "embedded NUL in path")
        raise VerificationError("FILE_PATH_INVALID", f"embedded NUL in {field}")
    if "\\" in value:
        raise VerificationError("FILE_PATH_INVALID", f"{field} must use POSIX separators", source)
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or "." in path.parts or ".." in path.parts:
        raise VerificationError("FILE_PATH_INVALID", f"unsafe relative {field} {value!r}", source)
    if path.as_posix() != value:
        raise VerificationError("FILE_PATH_INVALID", f"non-canonical relative {field} {value!r}", source)
    return path


def _validate_entries(manifest: dict[str, Any], manifest_path: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    for index, raw in enumerate(manifest["files"]):
        source = f"{manifest_path}[files][{index}]"
        if not isinstance(raw, dict) or not FILE_REQUIRED_FIELDS.issubset(raw):
            raise VerificationError("FILE_ENTRY_INVALID", "required field missing")
        if (
            not isinstance(raw["path"], str)
            or not isinstance(raw["language"], str)
            or not isinstance(raw["sha256"], str)
            or type(raw["size_bytes"]) is not int
            or raw["size_bytes"] < 0
            or not isinstance(raw["source_path"], str)
        ):
            raise VerificationError("FILE_ENTRY_INVALID", "invalid field type")

        relative = _safe_relative_path(raw["path"], source, "path")
        path_text = relative.as_posix()
        if len(relative.parts) != 2:
            raise VerificationError("FILE_PATH_INVALID", f"{path_text!r} must be language/filename", source)
        if path_text in ROOT_RESERVED_FILES:
            raise VerificationError("FILE_PATH_INVALID", f"{path_text!r} is reserved", source)
        if path_text in seen_paths:
            raise VerificationError("DUPLICATE_PATH", f"path {path_text!r} appears more than once", source)
        seen_paths.add(path_text)

        language = raw["language"]
        if not language.strip():
            raise VerificationError("FILE_ENTRY_INVALID", "language must be a non-empty string", source)
        if relative.parts[0] != language:
            raise VerificationError("LANGUAGE_MISMATCH", f"path {path_text!r} is not under {language!r}", source)

        digest = raw["sha256"]
        if SHA256_RE.fullmatch(digest) is None:
            raise VerificationError("FILE_ENTRY_INVALID", "sha256 must be 64 hexadecimal characters", source)

        _safe_relative_path(raw["source_path"], source, "source_path")
        entries.append(dict(raw))
    return entries


def _fixture_paths(root: Path) -> set[str]:
    paths: set[str] = set()

    def fail_on_walk_error(error: OSError) -> None:
        path = error.filename or "<unknown>"
        raise VerificationError("DIRECTORY_READ_ERROR", path)

    for directory, directories, files in os.walk(root, followlinks=False, onerror=fail_on_walk_error):
        directory_path = Path(directory)
        for name in [*directories, *files]:
            path = directory_path / name
            relative = path.relative_to(root)
            if path.is_symlink():
                raise VerificationError("SYMLINK_NOT_ALLOWED", relative.as_posix())
            if not path.is_file():
                continue
            relative_text = relative.as_posix()
            if relative_text not in ROOT_RESERVED_FILES:
                paths.add(relative_text)
    return paths


def verify(root: Path) -> int:
    """Verify all declared bytes and the complete fixture inventory offline."""

    manifest = _load_manifest(root)
    entries = _validate_entries(manifest, root / "manifest.json")
    declared_paths = {entry["path"] for entry in entries}

    actual_paths = _fixture_paths(root)
    unexpected = sorted(actual_paths - declared_paths)
    if unexpected:
        raise VerificationError("UNMANIFESTED_FILE", unexpected[0])
    missing = sorted(declared_paths - actual_paths)
    if missing:
        raise VerificationError("FILE_MISSING", missing[0])

    for entry in entries:
        relative = PurePosixPath(entry["path"])
        fixture = root.joinpath(*relative.parts)
        candidate = root
        for part in relative.parts:
            candidate /= part
            if candidate.is_symlink():
                raise VerificationError("SYMLINK_NOT_ALLOWED", entry["path"])
        try:
            data = fixture.read_bytes()
        except FileNotFoundError as error:
            raise VerificationError("FILE_MISSING", entry["path"]) from error
        except OSError as error:
            raise VerificationError("FILE_UNREADABLE", f"{entry['path']}: {error}") from error

        actual_size = len(data)
        if actual_size != entry["size_bytes"]:
            raise VerificationError(
                "SIZE_MISMATCH",
                f"{entry['path']}: expected {entry['size_bytes']}, got {actual_size}",
            )
        actual_digest = hashlib.sha256(data).hexdigest()
        if actual_digest.lower() != entry["sha256"].lower():
            raise VerificationError(
                "SHA256_MISMATCH",
                f"{entry['path']}: expected {entry['sha256']}, got {actual_digest}",
            )
    return len(entries)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path("fixtures/blog"))
    args = parser.parse_args(argv)
    try:
        count = verify(args.root)
        manifest = _load_manifest(args.root)
    except VerificationError as error:
        print(error, file=sys.stderr)
        return 1

    print(f"OK: verified {count} fixtures at pinned commit {manifest['pinned_commit']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
