#!/usr/bin/env python3
"""Resolve eval cases to taxonomy IDs and print a coverage report."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.case_schema import Case, CaseValidationError, validate_case_directory
from tools.contracts import is_contract_id


class ResolverError(ValueError):
    """A named, fail-closed resolver error."""

    def __init__(self, code: str, source: str, detail: str) -> None:
        self.code = code
        self.source = source
        self.detail = detail
        super().__init__(f"{code}: {source}: {detail}")


@dataclass(frozen=True)
class TaxonomyEntry:
    contract_id: str
    key: str
    description: str


def _load_json(path: Path, code: str) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ResolverError(f"{code}_MISSING", str(path), "file does not exist") from error
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ResolverError(f"{code}_INVALID", str(path), str(error)) from error


def _taxonomy_entries(document: object, path: Path) -> list[object]:
    if isinstance(document, list):
        return document
    if isinstance(document, dict):
        for field in ("contracts", "taxonomy"):
            entries = document.get(field)
            if isinstance(entries, list):
                return entries
    raise ResolverError(
        "TAXONOMY_INVALID",
        str(path),
        "top-level JSON must be an array or an object containing a contracts array",
    )


def load_taxonomy(path: Path) -> tuple[TaxonomyEntry, ...]:
    """Load and validate taxonomy entries, rejecting ambiguous joins."""

    document = _load_json(path, "TAXONOMY")
    raw_entries = _taxonomy_entries(document, path)
    entries: list[TaxonomyEntry] = []
    keys: dict[str, int] = {}
    ids: dict[str, int] = {}

    for index, raw in enumerate(raw_entries):
        source = f"{path}[{index}]"
        if not isinstance(raw, dict):
            raise ResolverError(
                "TAXONOMY_ENTRY_INVALID", source, "entry must be an object"
            )
        missing = sorted({"id", "key", "description"} - raw.keys())
        if missing:
            raise ResolverError(
                "TAXONOMY_ENTRY_INVALID", source, f"missing field(s): {', '.join(missing)}"
            )

        contract_id = raw["id"]
        if not isinstance(contract_id, str) or not is_contract_id(contract_id):
            raise ResolverError(
                "INVALID_CONTRACT_ID", source, "id does not match the canonical contract-ID pattern"
            )
        key = raw["key"]
        if not isinstance(key, str) or not key.strip():
            raise ResolverError("TAXONOMY_ENTRY_INVALID", source, "key must be a non-empty string")
        if is_contract_id(key):
            raise ResolverError(
                "TAXONOMY_KEY_INVALID", source, "readable key must not be a contract ID"
            )
        description = raw["description"]
        if not isinstance(description, str) or not description.strip():
            raise ResolverError(
                "TAXONOMY_ENTRY_INVALID", source, "description must be a non-empty string"
            )

        if key in keys:
            raise ResolverError(
                "DUPLICATE_TAXONOMY_KEY",
                source,
                f"readable key {key!r} already appears at entry {keys[key]}",
            )
        if contract_id in ids:
            raise ResolverError(
                "DUPLICATE_CONTRACT_ID",
                source,
                f"contract ID {contract_id!r} already appears at entry {ids[contract_id]}",
            )
        keys[key] = index
        ids[contract_id] = index
        entries.append(TaxonomyEntry(contract_id, key, description))

    return tuple(entries)


def _core_path(value: str) -> Path:
    candidate = Path(value)
    if candidate.exists() or candidate.is_absolute():
        return candidate
    return Path("cores") / value


def _case_report(case: Case, cases_dir: Path, key_to_entry: dict[str, TaxonomyEntry]) -> dict[str, Any]:
    return {
        "file": case.path.relative_to(cases_dir).as_posix(),
        "id": case.case_id,
        "taxonomy": list(case.taxonomy_keys),
        "contract_ids": [key_to_entry[key].contract_id for key in case.taxonomy_keys],
    }


def resolve(core: Path) -> dict[str, Any]:
    """Resolve one core and return a deterministic, JSON-serializable report."""

    taxonomy = load_taxonomy(core / "taxonomy.json")
    cases_dir = core / "cases"
    try:
        cases = validate_case_directory(cases_dir)
    except CaseValidationError as error:
        raise ResolverError(error.code, error.source, error.detail) from error

    key_to_entry = {entry.key: entry for entry in taxonomy}
    resolved_cases: list[dict[str, Any]] = []
    case_ids_by_contract: dict[str, list[str]] = {
        entry.contract_id: [] for entry in taxonomy
    }
    for case in cases:
        unknown = [key for key in case.taxonomy_keys if key not in key_to_entry]
        if unknown:
            raise ResolverError(
                "UNKNOWN_KEY",
                str(case.path),
                f"readable taxonomy key {unknown[0]!r} is not defined in taxonomy.json",
            )
        resolved_cases.append(_case_report(case, cases_dir, key_to_entry))
        for key in case.taxonomy_keys:
            case_ids_by_contract[key_to_entry[key].contract_id].append(case.case_id)

    contract_reports = []
    for entry in taxonomy:
        case_ids = case_ids_by_contract[entry.contract_id]
        contract_reports.append(
            {
                "id": entry.contract_id,
                "key": entry.key,
                "description": entry.description,
                "case_ids": case_ids,
                "case_count": len(case_ids),
            }
        )

    covered = [entry.contract_id for entry in taxonomy if case_ids_by_contract[entry.contract_id]]
    uncovered = [entry.contract_id for entry in taxonomy if not case_ids_by_contract[entry.contract_id]]
    return {
        "core": core.name,
        "cases": resolved_cases,
        "contracts": contract_reports,
        "coverage": {
            "covered_contract_ids": covered,
            "uncovered_contract_ids": uncovered,
            "covered_count": len(covered),
            "total_count": len(taxonomy),
            "ratio": f"{len(covered)}/{len(taxonomy)}",
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "core",
        nargs="?",
        default="cores/developer-writer",
        help="core directory or core name below cores/",
    )
    parser.add_argument("--output", "-o", type=Path, help="also write the JSON report to this path")
    args = parser.parse_args(argv)

    try:
        report = resolve(_core_path(args.core))
        encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output is not None:
            try:
                args.output.write_text(encoded, encoding="utf-8")
            except OSError as error:
                raise ResolverError("REPORT_WRITE_ERROR", str(args.output), str(error)) from error
    except ResolverError as error:
        print(error, file=sys.stderr)
        return 1

    print(encoded, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
