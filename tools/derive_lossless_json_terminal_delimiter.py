#!/usr/bin/env python3
"""Derive a JSON artifact only when one terminal delimiter is provably extra."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def reject_duplicate_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def strict_load(value: bytes) -> object:
    text = value.decode("utf-8")
    decoder = json.JSONDecoder(object_pairs_hook=reject_duplicate_pairs)
    parsed, end = decoder.raw_decode(text)
    if text[end:].strip():
        raise json.JSONDecodeError("Extra data", text, end)
    return parsed


def derive(source: Path, destination: Path, provenance: Path) -> None:
    original = source.read_bytes()
    if not original.endswith(b"}"):
        raise ValueError(f"{source}: expected one terminal object delimiter")
    try:
        strict_load(original)
    except json.JSONDecodeError as error:
        if error.msg != "Extra data":
            raise ValueError(f"{source}: refusal; malformed JSON is not trailing extra data: {error}") from error
    except ValueError as error:
        raise ValueError(f"{source}: refusal; duplicate key or malformed JSON: {error}") from error
    else:
        raise ValueError(f"{source}: refusal; original JSON is already valid")

    derived = original[:-1]
    try:
        parsed = strict_load(derived)
    except (json.JSONDecodeError, ValueError) as error:
        raise ValueError(f"{source}: refusal; deleting one final byte does not yield valid JSON: {error}") from error
    if not isinstance(parsed, dict) or set(parsed) != {"document", "instances"}:
        raise ValueError(f"{source}: refusal; derived value is not the exact judge-slice shape")

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(derived)
    record = {
        "schema_version": "1.0-lossless-terminal-delimiter",
        "source": str(source.resolve()),
        "source_sha256": digest(original),
        "derived": str(destination.resolve()),
        "derived_sha256": digest(derived),
        "changed_bytes": 1,
        "deleted_byte_offset": len(original) - 1,
        "deleted_byte_utf8": "}",
        "original_raw_used": True,
        "semantic_values_changed": False,
        "judgment_fields_filled": False,
        "uniqueness_proof": "Original strict JSON failed only with Extra data; duplicate keys were rejected; deleting exactly the final byte produced fully consumed JSON with the exact document/instances container.",
    }
    provenance.parent.mkdir(parents=True, exist_ok=True)
    provenance.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--provenance", required=True, type=Path)
    args = parser.parse_args()
    try:
        derive(args.source, args.destination, args.provenance)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"LOSSLESS_DERIVATION_REFUSED: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
