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
    samples: tuple[Sample, ...]
    document: dict[str, Any]


@dataclass(frozen=True)
class SampleSide:
    """One side of a contrastive sample: a concrete text and its declared symptoms."""

    text: str
    symptoms: tuple[str, ...]


@dataclass(frozen=True)
class Sample:
    """A contrastive pair: one text that fails an invariant and its precise rewrite.

    ``language`` is the language both texts are written in.  ``held_out`` marks a
    pair written on a subject the invariant was not extracted from, so a case can
    show that the invariant travels beyond the paragraph that motivated it.
    """

    sample_id: str
    language: str
    held_out: bool
    violating: SampleSide
    satisfying: SampleSide


REQUIRED_CASE_FIELDS = frozenset({"id", "label", "taxonomy", "prompt"})
REQUIRED_SAMPLE_FIELDS = frozenset({"id", "language", "held_out", "violating", "satisfying"})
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


def _sample_text(value: object, source: str, location: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CaseValidationError(
            "MALFORMED_SAMPLE", source, f"{location} must be a non-empty string"
        )
    return value


def _sample_side(value: object, source: str, location: str, *, require_symptoms: bool) -> SampleSide:
    """Validate one side of a contrastive sample.

    The violating side must declare which symptoms of the failure class it
    carries, so a control can never claim a violation it does not name.  The
    satisfying side may not declare symptoms at all: a rewrite that still
    carries one is not a rewrite.
    """

    if not isinstance(value, dict):
        raise CaseValidationError("MALFORMED_SAMPLE", source, f"{location} must be an object")
    text = _sample_text(value.get("text"), source, f"{location}.text")
    raw_symptoms = value.get("symptoms")
    if raw_symptoms is None:
        if require_symptoms:
            raise CaseValidationError(
                "MALFORMED_SAMPLE",
                source,
                f"{location}.symptoms must list the symptoms this text carries",
            )
        return SampleSide(text, ())
    if not require_symptoms:
        raise CaseValidationError(
            "MALFORMED_SAMPLE",
            source,
            f"{location}.symptoms is not allowed on a satisfying text",
        )
    if not isinstance(raw_symptoms, list) or not raw_symptoms:
        raise CaseValidationError(
            "MALFORMED_SAMPLE",
            source,
            f"{location}.symptoms must be a non-empty list of readable symptom names",
        )
    symptoms: list[str] = []
    for index, symptom in enumerate(raw_symptoms):
        if not isinstance(symptom, str) or not symptom.strip():
            raise CaseValidationError(
                "MALFORMED_SAMPLE",
                source,
                f"{location}.symptoms[{index}] must be a non-empty readable name",
            )
        if symptom in symptoms:
            raise CaseValidationError(
                "MALFORMED_SAMPLE", source, f"{location}.symptoms duplicates {symptom!r}"
            )
        symptoms.append(symptom)
    return SampleSide(text, tuple(symptoms))


def _validate_samples(value: object, source: str) -> tuple[Sample, ...]:
    """Validate the optional contrastive-sample block of one case, fail closed."""

    if not isinstance(value, list) or not value:
        raise CaseValidationError(
            "MALFORMED_SAMPLE", source, "$.samples must be a non-empty list of contrastive pairs"
        )
    samples: list[Sample] = []
    seen: set[str] = set()
    for index, entry in enumerate(value):
        location = f"$.samples[{index}]"
        if not isinstance(entry, dict):
            raise CaseValidationError("MALFORMED_SAMPLE", source, f"{location} must be an object")
        missing = sorted(REQUIRED_SAMPLE_FIELDS - entry.keys())
        if missing:
            raise CaseValidationError(
                "MALFORMED_SAMPLE",
                source,
                f"{location} is missing required field(s): {', '.join(missing)}",
            )
        sample_id = entry["id"]
        if not isinstance(sample_id, str) or not sample_id.strip():
            raise CaseValidationError(
                "MALFORMED_SAMPLE", source, f"{location}.id must be a non-empty string"
            )
        if sample_id in seen:
            raise CaseValidationError(
                "DUPLICATE_SAMPLE_ID", source, f"sample id {sample_id!r} already appears in this case"
            )
        seen.add(sample_id)
        language = entry["language"]
        if not isinstance(language, str) or not language.strip():
            raise CaseValidationError(
                "MALFORMED_SAMPLE", source, f"{location}.language must be a non-empty string"
            )
        held_out = entry["held_out"]
        if not isinstance(held_out, bool):
            raise CaseValidationError(
                "MALFORMED_SAMPLE", source, f"{location}.held_out must be true or false"
            )
        violating = _sample_side(
            entry["violating"], source, f"{location}.violating", require_symptoms=True
        )
        satisfying = _sample_side(
            entry["satisfying"], source, f"{location}.satisfying", require_symptoms=False
        )
        samples.append(Sample(sample_id, language, held_out, violating, satisfying))
    return tuple(samples)


def validate_case_document(document: object, source: str | Path) -> Case:
    """Validate one decoded case and return its normalized fields.

    The stable case shape is the documented
    ``id``/``label``/``taxonomy``/``prompt`` object.  ``label`` identifies
    whether the case is a positive control or a planted negative control.
    Additional fields are allowed for expected judgments and future eval
    metadata, but every value still remains free of contract IDs.  The optional
    ``samples`` field carries contrastive pairs of concrete texts and is
    validated in full when present, so a malformed pair is a refusal rather
    than an ignored field.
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

    samples: tuple[Sample, ...] = ()
    if "samples" in document:
        samples = _validate_samples(document["samples"], source_text)

    _validate_no_contract_ids(document, source_text)
    return Case(Path(source), case_id, label, tuple(taxonomy_keys), samples, document)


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
