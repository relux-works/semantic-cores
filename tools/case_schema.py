"""Validation shared by the case validator and taxonomy resolver."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.contracts import find_contract_ids


class CaseValidationError(ValueError):
    """A named, fail-closed case validation error."""

    def __init__(self, code: str, source: str, detail: str) -> None:
        self.code = code
        self.source = source
        self.detail = detail
        super().__init__(f"{code}: {source}: {detail}")


@dataclass(frozen=True)
class Case:
    """A validated case document with its source path."""

    path: Path
    case_id: str
    label: str
    taxonomy_keys: tuple[str, ...]
    document: dict[str, Any]


REQUIRED_CASE_FIELDS = frozenset({"id", "label", "taxonomy", "prompt"})
CONTROL_LABELS = frozenset({"positive", "negative"})
_CONTRACT_ID_FIELD = re.compile(r"^contract[_ -]?ids?$", re.IGNORECASE)


def _validate_no_contract_ids(value: object, source: str, location: str = "$<root>") -> None:
    """Reject IDs in both case values and metadata field names."""

    if isinstance(value, dict):
        for key, nested in value.items():
            if not isinstance(key, str):
                raise CaseValidationError(
                    "MALFORMED_CASE", source, f"object key at {location} is not a string"
                )
            if _CONTRACT_ID_FIELD.fullmatch(key):
                raise CaseValidationError(
                    "CONTRACT_ID_IN_CASE",
                    source,
                    f"reserved contract-ID field {key!r} is not allowed",
                )
            _validate_no_contract_ids(nested, source, f"{location}.{key}")
        return

    if isinstance(value, list):
        for index, nested in enumerate(value):
            _validate_no_contract_ids(nested, source, f"{location}[{index}]")
        return

    if isinstance(value, str):
        ids = find_contract_ids(value)
        if ids:
            raise CaseValidationError(
                "CONTRACT_ID_IN_CASE",
                source,
                f"{ids[0]} found at {location}; cases use readable taxonomy keys only",
            )


def validate_case_document(document: object, source: str | Path) -> Case:
    """Validate one decoded case and return its normalized fields.

    The stable case shape is the documented
    ``id``/``label``/``taxonomy``/``prompt`` object.  ``label`` identifies
    whether the case is a positive control or a planted negative control.
    Additional fields are allowed for expected judgments and future eval
    metadata, but every value still remains free of contract IDs.
    """

    source_text = str(source)
    if not isinstance(document, dict):
        raise CaseValidationError(
            "MALFORMED_CASE", source_text, "top-level JSON value must be an object"
        )

    missing = sorted(REQUIRED_CASE_FIELDS - document.keys())
    if missing:
        raise CaseValidationError(
            "MALFORMED_CASE", source_text, f"missing required field(s): {', '.join(missing)}"
        )

    case_id = document["id"]
    if not isinstance(case_id, str) or not case_id.strip():
        raise CaseValidationError("MALFORMED_CASE", source_text, "id must be a non-empty string")

    label = document["label"]
    if not isinstance(label, str) or label not in CONTROL_LABELS:
        expected = ", ".join(sorted(CONTROL_LABELS))
        raise CaseValidationError(
            "INVALID_CASE_LABEL",
            source_text,
            f"label must be one of: {expected}",
        )

    taxonomy = document["taxonomy"]
    if not isinstance(taxonomy, list) or not taxonomy:
        raise CaseValidationError(
            "MALFORMED_CASE", source_text, "taxonomy must be a non-empty list of readable keys"
        )

    taxonomy_keys: list[str] = []
    for index, key in enumerate(taxonomy):
        if not isinstance(key, str) or not key.strip():
            raise CaseValidationError(
                "MALFORMED_CASE",
                source_text,
                f"taxonomy[{index}] must be a non-empty readable key",
            )
        if key in taxonomy_keys:
            raise CaseValidationError(
                "MALFORMED_CASE", source_text, f"duplicate taxonomy key {key!r}"
            )
        taxonomy_keys.append(key)

    prompt = document["prompt"]
    if not isinstance(prompt, str) or not prompt.strip():
        raise CaseValidationError(
            "MALFORMED_CASE", source_text, "prompt must be a non-empty string"
        )

    _validate_no_contract_ids(document, source_text)
    return Case(Path(source), case_id, label, tuple(taxonomy_keys), document)


def load_case_file(path: Path) -> Case:
    """Read and validate one UTF-8 JSON case file."""

    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CaseValidationError("MALFORMED_CASE", str(path), str(error)) from error
    return validate_case_document(document, path)


def validate_case_directory(cases_dir: Path) -> tuple[Case, ...]:
    """Validate all JSON cases below *cases_dir* in deterministic order."""

    if not cases_dir.exists():
        raise CaseValidationError("CASES_MISSING", str(cases_dir), "cases directory does not exist")
    if not cases_dir.is_dir():
        raise CaseValidationError("CASES_INVALID", str(cases_dir), "cases path is not a directory")

    paths = sorted(
        (path for path in cases_dir.rglob("*.json") if path.is_file()),
        key=lambda path: path.relative_to(cases_dir).as_posix(),
    )
    cases: list[Case] = []
    seen_ids: dict[str, Path] = {}
    for path in paths:
        case = load_case_file(path)
        previous = seen_ids.get(case.case_id)
        if previous is not None:
            raise CaseValidationError(
                "DUPLICATE_CASE_ID",
                str(path),
                f"case id {case.case_id!r} already appears in {previous}",
            )
        seen_ids[case.case_id] = path
        cases.append(case)
    return tuple(cases)
