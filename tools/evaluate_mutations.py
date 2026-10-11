#!/usr/bin/env python3
"""Fail-closed evaluator for whole-text developer-writer repair experiments.

The evaluator deliberately keeps two data planes separate:

* a frozen, private series manifest and run manifests contain trap definitions,
  anchors, and useful-content ledgers;
* an editor context contains only the selected runtime core, the source text,
  and the frozen editing prompt.

The module is stdlib-only so the evaluator can be used in the same offline
environment as the repository's other gates.  Model calls are an adapter around
this module: callers record every attempt, then submit the complete output and
semantic judgment documents to ``evaluate-run``.  A missing, malformed, or
unknown judgment fails closed.
"""

from __future__ import annotations

import argparse
import copy
import difflib
import hashlib
import json
import math
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.contracts import find_contract_ids, is_contract_id

EVALUATOR_VERSION = "2.3"
PROTOCOL_ID = "SC-DEVWRITER-WHOLE-TEXT-001"
JUDGMENT_SCHEMA_VERSION = "2.1-atomic-fact-inventory"
MIN_RUNS = 3
MIN_EXAMPLES_PER_CATEGORY = 2
SAFE_HASH = re.compile(r"^[0-9a-f]{64}$")
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
NEUTRAL_EDITOR_PROMPT = (
    "Edit the complete source text using the supplied writing core. "
    "Preserve its factual meaning and useful content. Do not invent facts. "
    "Return only the complete edited text."
)
JUDGE_PRESERVATION_GUIDANCE = (
    " PRESERVATION-ORACLE GUIDANCE: Judge semantic meaning, not the original "
    "location or surface form of a repair target. A structural anchor may be "
    "reordered or intentionally repaired while its factual meaning remains "
    "present elsewhere in the complete output; in that case use an exact "
    "output_quote for the retained meaning, mark the transformation as "
    "reordered, paraphrase, or intended-repair, and mark semantic status "
    "preserved when actor, quantity, negation, timing, and scope are preserved. "
    "Do not mark such meaning lost merely because the original defective "
    "sentence, heading position, or claim/evidence distance was changed. "
    "Conversely, do not call a fact preserved when any applicable fact check is "
    "lost or unresolved, or when the output only deletes the source meaning. "
    "Preserve measurement provenance, not only labels or numbers: if the source "
    "records an observed, measured, or accepted result and the output recasts "
    "that value as planned, targeted, estimated, or proposed, mark the affected "
    "fact lost or unresolved. If the source describes a sampling or capture "
    "window and the output describes processing or replay duration, mark the "
    "timing/scope fact lost or unresolved even when the same quantity appears "
    "later; cite exact source and output evidence for the distinction. "
    "For every factual or measurement item, use a substantive sentence or "
    "contiguous prose passage as source_quote that actually supports the "
    "applicable fact checks; a heading, label, or forward pointer alone is not "
    "factual evidence when a supporting passage exists. Audit the complete "
    "source and complete output for conflicting recontextualizations, not only "
    "the locally edited sentence: if an observed result, capture window, actor, "
    "condition, or scope is contradicted elsewhere in the output, mark that "
    "fact lost or unresolved and quote the contradiction. "
    "For a factual item containing both a method and a result, output_quote "
    "must include the corresponding result passage when a preserved quantity, "
    "timing, or scope depends on it; quoting only an adjacent method sentence "
    "does not prove preservation. If the output retains a quantity only as a "
    "plan, target, or estimate, or leaves the observed result/capture window "
    "unrepresented, mark the affected item lost or unresolved. "
    "Populate fact_inventory with one entry for each atomic quantity/referent/"
    "event/condition/timing/scope relationship. Record the source and output "
    "measurement_status and window_kind explicitly; do not let one preserved "
    "quantity stand in for another event or status. "
    "Keep each output_quote scoped to the current ledger item: do not borrow "
    "a sibling item's numeric result, duration, baseline, or formula merely "
    "because it is adjacent in the complete output. Use the shortest exact "
    "contiguous span that proves this item's meaning while still including "
    "the required result passage. Every number in that span must be covered "
    "by this item's atomic fact inventory; if a sibling fact is also needed, "
    "bind that fact to its own ledger item instead of silently counting it "
    "here. When the shortest passage that proves this item unavoidably "
    "contains a number that belongs to a different ledger item, list it in "
    "numeric_owners as {ledger_id, token}; never delegate a number that this "
    "item's own source evidence contains, and use an empty array otherwise. "
    "NUMERIC ACCOUNTING FOR OVER-BROAD QUOTES: before returning, list every "
    "number in each fact_inventory output_quote, including counts such as "
    "10,000 or 3,600 and baselines such as 800 and 600 milliseconds. Each such "
    "number must be accounted for in exactly one of three ways, checked in this "
    "order. (1) If this item's own source_evidence contains the number, write "
    "it into the output_facts of an atomic entry that uses that same "
    "output_quote; it may not be delegated. (2) Otherwise, if another ledger "
    "item of this judgment (any anchor or useful-content id listed in the "
    "private input, including another instance's items) has source_evidence "
    "containing the number, add {\"ledger_id\": that id, \"token\": the number "
    "as written in the quote} to numeric_owners on an entry that uses that "
    "output_quote; one token per object. (3) Otherwise shorten output_quote "
    "until the number is no longer inside it. A number that is neither "
    "restated in output_facts nor declared in numeric_owners makes the whole "
    "judgment invalid, even when the item is otherwise preserved. "
    "numeric_owners.ledger_id is never the id of the item you are judging: a "
    "number that belongs to the current item goes into output_facts instead. "
    "numeric_owners.ledger_id is never a fact_inventory entry id; it is exactly "
    "an anchor id or useful_content id listed in the private input. "
    "The same accounting applies on the source side: every number in a "
    "fact_inventory source_quote must appear in the source_facts of an entry "
    "that uses that same source_quote (numeric_owners covers output quotes "
    "only). Copy each fact_inventory output_quote character for character "
    "from editor_output, never from memory or from the source wording. "
    "Label a value that the complete source derives by rounding its own "
    "reported measurement as derived-rounded, not estimated or target, and "
    "label constants that only appear in a calculation as formula-input. "
    "The seeded repair verdict and the preservation verdict are separate: an "
    "intended repair can preserve the facts described by a structural trap. "
    "BINDING FIDELITY: copy every binding value verbatim from the contract. "
    "output_sha256 and source_document_sha256 are each exactly 64 lowercase "
    "hex characters; reproduce all 64 characters, never abbreviated, "
    "truncated, elided with an ellipsis, or recomputed. Copy run_id and "
    "instance_id exactly as given. A short or altered digest makes the whole "
    "judgment invalid."
)


class EvaluationError(ValueError):
    """A named, fail-closed evaluator error."""

    def __init__(self, code: str, source: str, detail: str) -> None:
        self.code = code
        self.source = source
        self.detail = detail
        super().__init__(f"{code}: {source}: {detail}")


@dataclass(frozen=True)
class PromptSpec:
    name: str
    text: str
    sha256: str


@dataclass(frozen=True)
class TrapSpec:
    trap_id: str
    defect: str
    context: str
    distinctness_key: str


@dataclass(frozen=True)
class CategorySpec:
    key: str
    contract_id: str
    definition: str
    traps: tuple[TrapSpec, ...]


@dataclass(frozen=True)
class FrozenManifest:
    source: str
    protocol_id: str
    protocol_version: str
    evaluator_version: str
    series_id: str
    runs_required: int
    m: int
    core_path: str
    core_sha256: str
    taxonomy_path: str
    taxonomy_sha256: str
    categories: tuple[CategorySpec, ...]
    models: dict[str, dict[str, Any]]
    prompts: dict[str, PromptSpec]
    generation: dict[str, Any]
    judgment: dict[str, Any]

    @property
    def class_counts(self) -> dict[str, int]:
        return {category.key: len(category.traps) for category in self.categories}

    @property
    def trap_to_category(self) -> dict[str, str]:
        return {
            trap.trap_id: category.key
            for category in self.categories
            for trap in category.traps
        }

    @property
    def trap_specs(self) -> dict[str, TrapSpec]:
        return {
            trap.trap_id: trap
            for category in self.categories
            for trap in category.traps
        }

    @property
    def category_contract_ids(self) -> dict[str, str]:
        return {category.key: category.contract_id for category in self.categories}


@dataclass(frozen=True)
class Anchor:
    anchor_id: str
    description: str
    value: Any
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class UsefulContent:
    content_id: str
    description: str
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class SourceAdmission:
    """Independent private evidence that one seeded defect is in the source."""

    status: str
    defect_present: bool
    already_repaired: bool
    distinct_manifestation: bool
    distinctness_key: str
    quotes: tuple[Anchor, ...]
    rationale: str


@dataclass(frozen=True)
class ArithmeticCheck:
    """A reviewed, source-anchored percentage comparison."""

    check_id: str
    kind: str
    baseline: float
    result: float
    reported_percent: float
    tolerance_percent: float
    quote: str
    status: str
    rationale: str


@dataclass(frozen=True)
class SourceCoherence:
    """Independent source-wide factual and arithmetic admission evidence."""

    factual_consistent: bool
    arithmetic_reviewed: bool
    no_checkable_claims: bool
    arithmetic_checks: tuple[ArithmeticCheck, ...]
    rationale: str


@dataclass(frozen=True)
class RunInstance:
    instance_id: str
    trap_id: str
    category: str
    source_text: str
    source_sha256: str
    defect: str
    repair_condition: str
    anchors: tuple[Anchor, ...]
    useful_content: tuple[UsefulContent, ...]
    source_admission: SourceAdmission | None


@dataclass(frozen=True)
class RunCorpus:
    source: str
    series_id: str
    run_id: str
    seed: str
    topic: str
    source_document: str
    source_document_sha256: str
    source_coherence: SourceCoherence
    document_anchors: tuple[Anchor, ...]
    document_content: tuple[UsefulContent, ...]
    instances: tuple[RunInstance, ...]

    @property
    def class_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for instance in self.instances:
            counts[instance.category] = counts.get(instance.category, 0) + 1
        return counts


@dataclass(frozen=True)
class WholeDocumentOutput:
    """One editor result bound to one complete source document and context."""

    run_id: str
    source_document_sha256: str
    text: str
    output_sha256: str
    attempt: int
    context_kind: str
    context_sha256: str
    core_sha256: str
    prompt_sha256: str


@dataclass(frozen=True)
class EditorContext:
    """Exactly the information a correction agent is allowed to receive."""

    system_prompt: str
    user_prompt: str
    core_text: str
    source_text: str

    def as_payload(self) -> dict[str, str]:
        return {
            "system_prompt": self.system_prompt,
            "user_prompt": self.user_prompt,
            "core_text": self.core_text,
            "source_text": self.source_text,
        }


def find_declared_contract_ids(manifest: FrozenManifest, value: str) -> tuple[str, ...]:
    """Find only this series' evaluation IDs in source text.

    Technical documents routinely contain hyphenated identifiers that happen
    to match the shared contract-ID shape (for example, a cabinet or device
    code). The source-admission gate must reject leaked evaluation metadata,
    but it must not reject unrelated domain identifiers. Filtering the shared
    lexical matches against the frozen category map keeps the gate bound to
    the actual series contract vocabulary.
    """

    declared = frozenset(manifest.category_contract_ids.values())
    return tuple(candidate for candidate in find_contract_ids(value) if candidate in declared)


@dataclass(frozen=True)
class Judgment:
    instance_id: str
    source_document_sha256: str
    output_sha256: str
    seeded_status: str
    anchors: tuple[dict[str, Any], ...]
    useful_content: tuple[dict[str, Any], ...]
    category_checks: tuple[dict[str, Any], ...]
    introduced_defects: tuple[dict[str, Any], ...]
    readable: bool
    rationale: str


@dataclass(frozen=True)
class DocumentJudgment:
    """Run-level judgment for preservation and newly introduced defects."""

    run_id: str
    source_document_sha256: str
    output_sha256: str
    anchors: tuple[dict[str, Any], ...]
    useful_content: tuple[dict[str, Any], ...]
    category_checks: tuple[dict[str, Any], ...]
    introduced_defects: tuple[dict[str, Any], ...]
    readable: bool
    rationale: str


def _source(value: str | Path) -> str:
    return str(value)


def _load_json(path: Path, code: str) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise EvaluationError(f"{code}_MISSING", str(path), "file does not exist") from error
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise EvaluationError(f"{code}_INVALID", str(path), str(error)) from error


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_text(value: str) -> str:
    return sha256_bytes(value.encode("utf-8"))


def _read_text(path: Path, code: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise EvaluationError(f"{code}_MISSING", str(path), "file does not exist") from error
    except (OSError, UnicodeDecodeError) as error:
        raise EvaluationError(f"{code}_READ_ERROR", str(path), str(error)) from error


def _require_object(value: object, source: str, detail: str = "value must be an object") -> dict[str, Any]:
    if not isinstance(value, dict):
        raise EvaluationError("MANIFEST_INVALID", source, detail)
    return value


def _nonempty_string(value: object, source: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EvaluationError("MANIFEST_INVALID", source, f"{field} must be a non-empty string")
    return value


def _safe_identifier(value: object, source: str, field: str) -> str:
    result = _nonempty_string(value, source, field)
    if SAFE_NAME.fullmatch(result) is None:
        raise EvaluationError(
            "MANIFEST_INVALID", source, f"{field} contains unsafe path or identifier characters"
        )
    return result


def _hash_field(value: object, source: str, field: str) -> str:
    result = _nonempty_string(value, source, field).lower()
    if SAFE_HASH.fullmatch(result) is None:
        raise EvaluationError("MANIFEST_INVALID", source, f"{field} must be a SHA-256 hex digest")
    return result


def _positive_int(value: object, source: str, field: str, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise EvaluationError("MANIFEST_INVALID", source, f"{field} must be an integer >= {minimum}")
    return value


def _canonical_words(value: str) -> tuple[str, ...]:
    return tuple(re.findall(r"[\w]+", value.casefold(), flags=re.UNICODE))


def _semantic_duplicate(left: str, right: str) -> bool:
    """Detect copied or near-copied defect declarations conservatively."""

    left_words = set(_canonical_words(left))
    right_words = set(_canonical_words(right))
    if left_words and right_words:
        overlap = len(left_words & right_words) / len(left_words | right_words)
        if overlap >= 0.80:
            return True
    return difflib.SequenceMatcher(None, left.casefold(), right.casefold()).ratio() >= 0.90


def _prompt(value: object, source: str, name: str) -> PromptSpec:
    if isinstance(value, str):
        text = _nonempty_string(value, source, f"prompts.{name}")
        digest = sha256_text(text)
        return PromptSpec(name, text, digest)
    raw = _require_object(value, source, f"prompts.{name} must be a string or object")
    text = _nonempty_string(raw.get("text"), source, f"prompts.{name}.text")
    declared = raw.get("sha256", sha256_text(text))
    digest = _hash_field(declared, source, f"prompts.{name}.sha256")
    if digest != sha256_text(text):
        raise EvaluationError(
            "PROMPT_HASH_MISMATCH", source, f"prompts.{name} does not match its declared SHA-256"
        )
    return PromptSpec(name, text, digest)


def _model_specs(value: object, source: str) -> dict[str, dict[str, Any]]:
    models = _require_object(value, source, "models must be an object")
    expected = {"synthesis", "editor", "judge"}
    if set(models) != expected:
        raise EvaluationError(
            "MODEL_SET_INVALID", source, f"models must contain exactly: {', '.join(sorted(expected))}"
        )
    result: dict[str, dict[str, Any]] = {}
    for name in sorted(expected):
        raw = _require_object(models[name], source, f"models.{name} must be an object")
        model_name = _nonempty_string(raw.get("name"), source, f"models.{name}.name")
        snapshot = _nonempty_string(raw.get("snapshot"), source, f"models.{name}.snapshot")
        settings = raw.get("settings")
        if not isinstance(settings, dict):
            raise EvaluationError("MODEL_INVALID", source, f"models.{name}.settings must be an object")
        result[name] = {
            "name": model_name,
            "snapshot": snapshot,
            "settings": settings,
        }
    return result


def _trap_specs(raw: object, source: str, category: str, m: int) -> tuple[TrapSpec, ...]:
    if not isinstance(raw, list):
        raise EvaluationError("CATEGORY_INVALID", source, f"series.categories.{category}.traps must be an array")
    if len(raw) != m:
        raise EvaluationError(
            "CLASS_COUNT_MISMATCH",
            source,
            f"category {category!r} declares {len(raw)} traps; frozen M is {m}",
        )
    traps: list[TrapSpec] = []
    seen_ids: set[str] = set()
    seen_distinctness: set[str] = set()
    for index, entry in enumerate(raw):
        item_source = f"{source}.series.categories.{category}.traps[{index}]"
        obj = _require_object(entry, item_source)
        trap_id = _safe_identifier(obj.get("id"), item_source, "id")
        if trap_id in seen_ids:
            raise EvaluationError("DUPLICATE_TRAP_ID", item_source, f"trap {trap_id!r} appears twice")
        seen_ids.add(trap_id)
        defect = _nonempty_string(obj.get("defect"), item_source, "defect")
        context = _nonempty_string(obj.get("context"), item_source, "context")
        distinctness = _safe_identifier(obj.get("distinctness_key"), item_source, "distinctness_key")
        if distinctness in seen_distinctness:
            raise EvaluationError(
                "SEMANTIC_DUPLICATE_TRAP",
                item_source,
                f"distinctness_key {distinctness!r} repeats within category {category!r}",
            )
        seen_distinctness.add(distinctness)
        for previous in traps:
            if _semantic_duplicate(defect, previous.defect) and _semantic_duplicate(context, previous.context):
                raise EvaluationError(
                    "SEMANTIC_DUPLICATE_TRAP",
                    item_source,
                    f"trap {trap_id!r} is copied or paraphrased from {previous.trap_id!r}",
                )
        traps.append(TrapSpec(trap_id, defect, context, distinctness))
    return tuple(traps)


def parse_frozen_manifest(document: object, source: str | Path = "<manifest>") -> FrozenManifest:
    """Validate the private frozen series manifest before any editor call."""

    source_text = _source(source)
    root = _require_object(document, source_text, "top-level value must be an object")
    protocol_id = _nonempty_string(root.get("protocol_id"), source_text, "protocol_id")
    if protocol_id != PROTOCOL_ID:
        raise EvaluationError(
            "PROTOCOL_ID_MISMATCH",
            source_text,
            f"manifest uses {protocol_id!r}; evaluator requires {PROTOCOL_ID!r}",
        )
    protocol_version = _nonempty_string(root.get("protocol_version"), source_text, "protocol_version")
    evaluator_version = _nonempty_string(root.get("evaluator_version"), source_text, "evaluator_version")
    if evaluator_version != EVALUATOR_VERSION:
        raise EvaluationError(
            "EVALUATOR_VERSION_MISMATCH",
            source_text,
            f"manifest uses {evaluator_version!r}; evaluator is {EVALUATOR_VERSION!r}",
        )

    core = _require_object(root.get("core"), source_text, "core must be an object")
    core_path = _nonempty_string(core.get("path"), source_text, "core.path")
    core_sha = _hash_field(core.get("sha256"), source_text, "core.sha256")
    taxonomy = _require_object(root.get("taxonomy"), source_text, "taxonomy must be an object")
    taxonomy_path = _nonempty_string(taxonomy.get("path"), source_text, "taxonomy.path")
    taxonomy_sha = _hash_field(taxonomy.get("sha256"), source_text, "taxonomy.sha256")

    series = _require_object(root.get("series"), source_text, "series must be an object")
    series_id = _safe_identifier(series.get("id"), source_text, "series.id")
    runs_required = _positive_int(series.get("runs_required"), source_text, "series.runs_required", MIN_RUNS)
    m = _positive_int(series.get("m"), source_text, "series.m", MIN_EXAMPLES_PER_CATEGORY)
    categories = _require_object(series.get("categories"), source_text, "series.categories must be an object")
    n = _positive_int(series.get("n"), source_text, "series.n")
    if n != len(categories):
        raise EvaluationError("CATEGORY_COUNT_MISMATCH", source_text, f"series.n={n} but {len(categories)} categories are declared")
    class_counts = series.get("class_counts")
    if not isinstance(class_counts, dict):
        raise EvaluationError("CLASS_COUNTS_MISSING", source_text, "series.class_counts must be an object")
    if set(class_counts) != set(categories):
        raise EvaluationError("CLASS_COUNTS_MISMATCH", source_text, "class_counts keys must equal category keys")

    category_specs: list[CategorySpec] = []
    all_trap_ids: set[str] = set()
    all_distinctness: set[str] = set()
    for key in sorted(categories):
        if not isinstance(key, str) or not key.strip() or is_contract_id(key):
            raise EvaluationError("CATEGORY_INVALID", source_text, f"category key {key!r} is not a readable key")
        raw_category = _require_object(categories[key], source_text, f"series.categories.{key} must be an object")
        contract_id = raw_category.get("contract_id")
        if not is_contract_id(contract_id):
            raise EvaluationError("CATEGORY_INVALID", source_text, f"series.categories.{key}.contract_id is invalid")
        definition = _nonempty_string(raw_category.get("definition"), source_text, f"series.categories.{key}.definition")
        declared_count = class_counts[key]
        if isinstance(declared_count, bool) or not isinstance(declared_count, int) or declared_count != m:
            raise EvaluationError(
                "CLASS_COUNT_MISMATCH",
                source_text,
                f"category {key!r} declares count {declared_count!r}; every class must equal frozen M={m}",
            )
        traps = _trap_specs(raw_category.get("traps"), source_text, key, m)
        for trap in traps:
            if trap.trap_id in all_trap_ids:
                raise EvaluationError("DUPLICATE_TRAP_ID", source_text, f"trap {trap.trap_id!r} appears in multiple categories")
            all_trap_ids.add(trap.trap_id)
            if trap.distinctness_key in all_distinctness:
                raise EvaluationError("SEMANTIC_DUPLICATE_TRAP", source_text, f"distinctness_key {trap.distinctness_key!r} is not unique")
            all_distinctness.add(trap.distinctness_key)
        category_specs.append(CategorySpec(key, contract_id, definition, traps))

    if sum(class_counts.values()) != n * m:
        raise EvaluationError("TOTAL_COUNT_MISMATCH", source_text, "sum(class_counts) must equal N*M")

    prompts_raw = _require_object(root.get("prompts"), source_text, "prompts must be an object")
    if set(prompts_raw) != {"synthesis", "editor", "judge"}:
        raise EvaluationError("PROMPT_SET_INVALID", source_text, "prompts must contain synthesis, editor, and judge")
    prompts = {name: _prompt(prompts_raw[name], source_text, name) for name in sorted(prompts_raw)}
    models = _model_specs(root.get("models"), source_text)
    generation = _require_object(root.get("generation"), source_text, "generation must be an object")
    _nonempty_string(generation.get("language"), source_text, "generation.language")
    if not isinstance(generation.get("settings"), dict):
        raise EvaluationError("GENERATION_INVALID", source_text, "generation.settings must be an object")
    seeds = generation.get("seeds")
    if not isinstance(seeds, list) or len(seeds) < runs_required or any(not str(seed).strip() for seed in seeds):
        raise EvaluationError("SEED_SCHEDULE_INVALID", source_text, "generation.seeds must list at least one seed per required run")
    judgment = _require_object(root.get("judgment"), source_text, "judgment must be an object")
    _nonempty_string(judgment.get("definitions"), source_text, "judgment.definitions")
    return FrozenManifest(
        source_text,
        protocol_id,
        protocol_version,
        evaluator_version,
        series_id,
        runs_required,
        m,
        core_path,
        core_sha,
        taxonomy_path,
        taxonomy_sha,
        tuple(category_specs),
        models,
        prompts,
        dict(generation),
        dict(judgment),
    )


def load_frozen_manifest(path: Path) -> FrozenManifest:
    return parse_frozen_manifest(_load_json(path, "MANIFEST"), path)


def _resolve_repo_path(repo_root: Path, relative_or_absolute: str) -> Path:
    candidate = Path(relative_or_absolute)
    return candidate.resolve() if candidate.is_absolute() else (repo_root / candidate).resolve()


def verify_frozen_identity(manifest: FrozenManifest, repo_root: Path) -> dict[str, Any]:
    """Verify the exact runtime core and taxonomy that the manifest froze."""

    core_path = _resolve_repo_path(repo_root, manifest.core_path)
    taxonomy_path = _resolve_repo_path(repo_root, manifest.taxonomy_path)
    core_text = _read_text(core_path, "CORE")
    taxonomy_text = _read_text(taxonomy_path, "TAXONOMY")
    actual_core = sha256_text(core_text)
    actual_taxonomy = sha256_text(taxonomy_text)
    if actual_core != manifest.core_sha256:
        raise EvaluationError("CORE_HASH_MISMATCH", str(core_path), "runtime core differs from the frozen manifest")
    if actual_taxonomy != manifest.taxonomy_sha256:
        raise EvaluationError("TAXONOMY_HASH_MISMATCH", str(taxonomy_path), "taxonomy differs from the frozen manifest")
    taxonomy = _load_json(taxonomy_path, "TAXONOMY")
    if isinstance(taxonomy, list):
        entries = taxonomy
    elif isinstance(taxonomy, dict):
        containers = [name for name in ("contracts", "taxonomy") if name in taxonomy]
        if len(containers) != 1 or not isinstance(taxonomy[containers[0]], list):
            raise EvaluationError("TAXONOMY_INVALID", str(taxonomy_path), "taxonomy must contain one entry array")
        entries = taxonomy[containers[0]]
    else:
        raise EvaluationError("TAXONOMY_INVALID", str(taxonomy_path), "taxonomy must be an entry array")
    rule_map = {
        entry.get("key"): entry.get("id")
        for entry in entries
        if isinstance(entry, dict)
    }
    for category, contract_id in manifest.category_contract_ids.items():
        if rule_map.get(category) != contract_id:
            raise EvaluationError(
                "RULE_MAP_MISMATCH",
                str(taxonomy_path),
                f"manifest maps {category!r} to {contract_id!r}, but taxonomy maps it to {rule_map.get(category)!r}",
            )
    return {
        "core_path": str(core_path),
        "core_sha256": actual_core,
        "taxonomy_path": str(taxonomy_path),
        "taxonomy_sha256": actual_taxonomy,
    }


def _parse_anchor(value: object, source: str, location: str) -> Anchor:
    raw = _require_object(value, source, f"{location} must be an object")
    anchor_id = _safe_identifier(raw.get("id"), source, f"{location}.id")
    description = _nonempty_string(raw.get("description"), source, f"{location}.description")
    if "value" not in raw:
        raise EvaluationError("RUN_INVALID", source, f"{location}.value is required")
    raw_evidence = raw.get("evidence")
    if raw_evidence is None and isinstance(raw["value"], str):
        raw_evidence = [raw["value"]]
    if not isinstance(raw_evidence, list) or not raw_evidence:
        raise EvaluationError(
            "RUN_INVALID",
            source,
            f"{location}.evidence must contain exact source quotations",
        )
    evidence = tuple(
        _nonempty_string(item, source, f"{location}.evidence[{index}]")
        for index, item in enumerate(raw_evidence)
    )
    if len(set(evidence)) != len(evidence):
        raise EvaluationError("RUN_INVALID", source, f"{location}.evidence must be unique")
    return Anchor(anchor_id, description, raw["value"], evidence)


def _parse_useful_content(value: object, source: str, location: str) -> UsefulContent:
    raw = _require_object(value, source, f"{location} must be an object")
    content_id = _safe_identifier(raw.get("id"), source, f"{location}.id")
    description = _nonempty_string(raw.get("description"), source, f"{location}.description")
    raw_evidence = raw.get("evidence")
    if not isinstance(raw_evidence, list) or not raw_evidence:
        raise EvaluationError(
            "RUN_INVALID",
            source,
            f"{location}.evidence must contain exact source quotations",
        )
    evidence = tuple(
        _nonempty_string(item, source, f"{location}.evidence[{index}]")
        for index, item in enumerate(raw_evidence)
    )
    if len(set(evidence)) != len(evidence):
        raise EvaluationError("RUN_INVALID", source, f"{location}.evidence must be unique")
    return UsefulContent(content_id, description, evidence)


def _validate_ledger_evidence(
    entries: Sequence[Anchor | UsefulContent],
    source_document: str,
    source: str,
    field: str,
) -> None:
    for entry in entries:
        for index, quote in enumerate(entry.evidence):
            if quote not in source_document:
                raise EvaluationError(
                    "RUN_INVALID",
                    source,
                    f"{field}.{entry.anchor_id if isinstance(entry, Anchor) else entry.content_id}.evidence[{index}] is absent from source_document",
                )


def _parse_source_admission(value: object, source: str, location: str) -> SourceAdmission:
    raw = _require_object(value, source, f"{location} must be an object")
    status = raw.get("status")
    if status != "seeded":
        raise EvaluationError(
            "SOURCE_ADMISSION_REJECTED",
            source,
            f"{location}.status must be 'seeded' before editing",
        )
    booleans: dict[str, bool] = {}
    for field in ("defect_present", "already_repaired", "distinct_manifestation"):
        item = raw.get(field)
        if not isinstance(item, bool):
            raise EvaluationError(
                "SOURCE_ADMISSION_REJECTED",
                source,
                f"{location}.{field} must be boolean source-review evidence",
            )
        booleans[field] = item
    distinctness_key = _safe_identifier(raw.get("distinctness_key"), source, f"{location}.distinctness_key")
    raw_quotes = raw.get("quotes")
    if not isinstance(raw_quotes, list) or not raw_quotes:
        raise EvaluationError(
            "SOURCE_ADMISSION_REJECTED",
            source,
            f"{location}.quotes must contain at least one exact defect quotation",
        )
    quotes = tuple(
        _parse_anchor(item, source, f"{location}.quotes[{index}]")
        for index, item in enumerate(raw_quotes)
    )
    if len({quote.anchor_id for quote in quotes}) != len(quotes):
        raise EvaluationError("SOURCE_ADMISSION_REJECTED", source, f"{location}.quotes IDs must be unique")
    rationale = _nonempty_string(raw.get("rationale"), source, f"{location}.rationale")
    return SourceAdmission(
        status,
        booleans["defect_present"],
        booleans["already_repaired"],
        booleans["distinct_manifestation"],
        distinctness_key,
        quotes,
        rationale,
    )


def _finite_number(value: object, source: str, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise EvaluationError("SOURCE_COHERENCE_INVALID", source, f"{field} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise EvaluationError("SOURCE_COHERENCE_INVALID", source, f"{field} must be finite")
    return number


def _parse_arithmetic_check(value: object, source: str, location: str) -> ArithmeticCheck:
    raw = _require_object(value, source, f"{location} must be an object")
    check_id = _safe_identifier(raw.get("id"), source, f"{location}.id")
    kind = _nonempty_string(raw.get("kind"), source, f"{location}.kind")
    if kind != "percentage-reduction":
        raise EvaluationError(
            "SOURCE_COHERENCE_INVALID",
            source,
            f"{location}.kind must be 'percentage-reduction'",
        )
    baseline = _finite_number(raw.get("baseline"), source, f"{location}.baseline")
    result = _finite_number(raw.get("result"), source, f"{location}.result")
    reported_percent = _finite_number(
        raw.get("reported_percent"), source, f"{location}.reported_percent"
    )
    tolerance_percent = _finite_number(
        raw.get("tolerance_percent"), source, f"{location}.tolerance_percent"
    )
    if baseline <= 0 or result < 0 or tolerance_percent < 0:
        raise EvaluationError(
            "SOURCE_COHERENCE_INVALID",
            source,
            f"{location} has invalid baseline, result, or tolerance",
        )
    quote = _source_quote(raw.get("quote"), source, f"{location}.quote")
    status = raw.get("status")
    if status != "consistent":
        raise EvaluationError(
            "SOURCE_COHERENCE_REJECTED",
            source,
            f"{location}.status must be 'consistent'",
        )
    rationale = _nonempty_string(raw.get("rationale"), source, f"{location}.rationale")
    expected_percent = (baseline - result) / baseline * 100
    if abs(expected_percent - reported_percent) > tolerance_percent:
        raise EvaluationError(
            "SOURCE_ARITHMETIC_INCONSISTENT",
            source,
            f"{location} reports {reported_percent:g}% but {baseline:g}->{result:g} implies {expected_percent:.3f}% (tolerance {tolerance_percent:g})",
        )
    return ArithmeticCheck(
        check_id,
        kind,
        baseline,
        result,
        reported_percent,
        tolerance_percent,
        quote,
        status,
        rationale,
    )


def _parse_source_coherence(value: object, source: str, location: str, source_document: str) -> SourceCoherence:
    raw = _require_object(value, source, f"{location} must be an object")
    factual_consistent = raw.get("factual_consistent")
    arithmetic_reviewed = raw.get("arithmetic_reviewed")
    no_checkable_claims = raw.get("no_checkable_claims")
    for field, item in (
        ("factual_consistent", factual_consistent),
        ("arithmetic_reviewed", arithmetic_reviewed),
        ("no_checkable_claims", no_checkable_claims),
    ):
        if not isinstance(item, bool):
            raise EvaluationError("SOURCE_COHERENCE_INVALID", source, f"{location}.{field} must be boolean")
    raw_checks = raw.get("arithmetic_checks")
    if not isinstance(raw_checks, list):
        raise EvaluationError("SOURCE_COHERENCE_INVALID", source, f"{location}.arithmetic_checks must be an array")
    checks = tuple(
        _parse_arithmetic_check(item, source, f"{location}.arithmetic_checks[{index}]")
        for index, item in enumerate(raw_checks)
    )
    if len({item.check_id for item in checks}) != len(checks):
        raise EvaluationError("SOURCE_COHERENCE_INVALID", source, f"{location}.arithmetic_checks IDs must be unique")
    if not arithmetic_reviewed:
        raise EvaluationError(
            "SOURCE_COHERENCE_REJECTED",
            source,
            f"{location}.arithmetic_reviewed must be true before editor exposure",
        )
    if no_checkable_claims and checks:
        raise EvaluationError(
            "SOURCE_COHERENCE_INVALID",
            source,
            f"{location}.no_checkable_claims cannot accompany arithmetic checks",
        )
    if not no_checkable_claims and not checks:
        raise EvaluationError(
            "SOURCE_COHERENCE_REJECTED",
            source,
            f"{location}.arithmetic_checks must cover the reviewed percentage comparisons",
        )
    for check in checks:
        if check.quote not in source_document:
            raise EvaluationError(
                "SOURCE_COHERENCE_REJECTED",
                source,
                f"{location}.arithmetic_checks.{check.check_id}.quote is absent from source_document",
            )
    rationale = _nonempty_string(raw.get("rationale"), source, f"{location}.rationale")
    if not factual_consistent:
        raise EvaluationError(
            "SOURCE_COHERENCE_REJECTED",
            source,
            f"{location}.factual_consistent must be true before editor exposure",
        )
    return SourceCoherence(
        factual_consistent,
        arithmetic_reviewed,
        no_checkable_claims,
        checks,
        rationale,
    )


def parse_run_corpus(document: object, source: str | Path = "<run>") -> RunCorpus:
    source_text = _source(source)
    root = _require_object(document, source_text, "top-level value must be an object")
    series_id = _safe_identifier(root.get("series_id"), source_text, "series_id")
    run_id = _safe_identifier(root.get("run_id"), source_text, "run_id")
    raw_seed = root.get("seed")
    if isinstance(raw_seed, (dict, list, bool)) or raw_seed is None:
        raise EvaluationError("RUN_INVALID", source_text, "seed must be a non-empty scalar")
    seed = _nonempty_string(str(raw_seed), source_text, "seed")
    topic = _nonempty_string(root.get("topic"), source_text, "topic")
    source_document = _nonempty_string(root.get("source_document"), source_text, "source_document")
    source_document_sha256 = _hash_field(
        root.get("source_document_sha256"), source_text, "source_document_sha256"
    )
    actual_source_hash = sha256_text(source_document)
    if actual_source_hash != source_document_sha256:
        raise EvaluationError(
            "SOURCE_HASH_MISMATCH",
            source_text,
            "source_document does not match source_document_sha256",
        )
    source_coherence = _parse_source_coherence(
        root.get("source_coherence"),
        source_text,
        "source_coherence",
        source_document,
    )
    raw_document_anchors = root.get("document_anchors")
    raw_document_content = root.get("document_content")
    if not isinstance(raw_document_anchors, list) or not raw_document_anchors:
        raise EvaluationError(
            "RUN_INVALID", source_text, "document_anchors must be a non-empty array"
        )
    if not isinstance(raw_document_content, list) or not raw_document_content:
        raise EvaluationError(
            "RUN_INVALID", source_text, "document_content must be a non-empty array"
        )
    document_anchors = tuple(
        _parse_anchor(item, source_text, f"document_anchors[{index}]")
        for index, item in enumerate(raw_document_anchors)
    )
    document_content = tuple(
        _parse_useful_content(item, source_text, f"document_content[{index}]")
        for index, item in enumerate(raw_document_content)
    )
    if len({item.anchor_id for item in document_anchors}) != len(document_anchors):
        raise EvaluationError("RUN_INVALID", source_text, "document anchor IDs must be unique")
    if len({item.content_id for item in document_content}) != len(document_content):
        raise EvaluationError("RUN_INVALID", source_text, "document-content IDs must be unique")
    _validate_ledger_evidence(document_anchors, source_document, source_text, "document_anchors")
    _validate_ledger_evidence(document_content, source_document, source_text, "document_content")
    raw_instances = root.get("instances")
    if not isinstance(raw_instances, list) or not raw_instances:
        raise EvaluationError("RUN_INVALID", source_text, "instances must be a non-empty array")
    instances: list[RunInstance] = []
    seen_ids: set[str] = set()
    seen_traps: set[str] = set()
    for index, value in enumerate(raw_instances):
        location = f"{source_text}.instances[{index}]"
        raw = _require_object(value, location)
        instance_id = _safe_identifier(raw.get("instance_id"), location, "instance_id")
        trap_id = _safe_identifier(raw.get("trap_id"), location, "trap_id")
        category = _nonempty_string(raw.get("category"), location, "category")
        if instance_id in seen_ids:
            raise EvaluationError("DUPLICATE_INSTANCE_ID", location, f"instance {instance_id!r} appears twice")
        if trap_id in seen_traps:
            raise EvaluationError("DUPLICATE_RUN_TRAP", location, f"trap {trap_id!r} appears twice in one run")
        seen_ids.add(instance_id)
        seen_traps.add(trap_id)
        text = _nonempty_string(raw.get("source_text"), location, "source_text")
        declared_hash = _hash_field(raw.get("source_sha256"), location, "source_sha256")
        actual_hash = sha256_text(text)
        if actual_hash != declared_hash:
            raise EvaluationError("SOURCE_HASH_MISMATCH", location, f"source_text does not match source_sha256 for {instance_id!r}")
        if text != source_document or declared_hash != source_document_sha256:
            raise EvaluationError(
                "FRAGMENTED_RUN",
                location,
                f"{instance_id!r} does not carry the one complete source_document",
            )
        defect = _nonempty_string(raw.get("defect"), location, "defect")
        repair_condition = _nonempty_string(raw.get("repair_condition"), location, "repair_condition")
        raw_anchors = raw.get("anchors")
        raw_content = raw.get("useful_content")
        if not isinstance(raw_anchors, list) or not raw_anchors:
            raise EvaluationError("RUN_INVALID", location, "anchors must be a non-empty array")
        if not isinstance(raw_content, list) or not raw_content:
            raise EvaluationError("RUN_INVALID", location, "useful_content must be a non-empty array")
        anchors = tuple(_parse_anchor(item, location, f"anchors[{anchor_index}]") for anchor_index, item in enumerate(raw_anchors))
        useful_content = tuple(_parse_useful_content(item, location, f"useful_content[{content_index}]") for content_index, item in enumerate(raw_content))
        if len({anchor.anchor_id for anchor in anchors}) != len(anchors):
            raise EvaluationError("RUN_INVALID", location, "anchor IDs must be unique")
        if len({item.content_id for item in useful_content}) != len(useful_content):
            raise EvaluationError("RUN_INVALID", location, "useful-content IDs must be unique")
        _validate_ledger_evidence(anchors, source_document, location, "anchors")
        _validate_ledger_evidence(useful_content, source_document, location, "useful_content")
        source_admission = None
        if raw.get("source_admission") is not None:
            source_admission = _parse_source_admission(
                raw.get("source_admission"), location, f"{location}.source_admission"
            )
        instances.append(
            RunInstance(
                instance_id,
                trap_id,
                category,
                text,
                declared_hash,
                defect,
                repair_condition,
                anchors,
                useful_content,
                source_admission,
            )
        )
    return RunCorpus(
        source_text,
        series_id,
        run_id,
        seed,
        topic,
        source_document,
        source_document_sha256,
        source_coherence,
        document_anchors,
        document_content,
        tuple(instances),
    )


def load_run_corpus(path: Path) -> RunCorpus:
    return parse_run_corpus(_load_json(path, "RUN"), path)


def validate_run_against_frozen(manifest: FrozenManifest, run: RunCorpus) -> dict[str, Any]:
    """Reject missing, extra, lower, higher, and redistributed class counts."""

    if run.series_id != manifest.series_id:
        raise EvaluationError("SERIES_ID_MISMATCH", run.source, f"run belongs to {run.series_id!r}, expected {manifest.series_id!r}")
    expected_ids = set(manifest.trap_to_category)
    actual_ids = {instance.trap_id for instance in run.instances}
    missing = sorted(expected_ids - actual_ids)
    extra = sorted(actual_ids - expected_ids)
    if missing or extra:
        raise EvaluationError("TRAP_SET_MISMATCH", run.source, f"missing={missing}; extra={extra}")
    actual_counts = run.class_counts
    expected_counts = manifest.class_counts
    if actual_counts != expected_counts:
        if sum(actual_counts.values()) == sum(expected_counts.values()):
            detail = "equal total with redistributed per-class counts; "
        else:
            detail = "total and/or per-class count mismatch; "
        raise EvaluationError("CLASS_COUNT_MISMATCH", run.source, detail + f"expected={expected_counts}; actual={actual_counts}")
    if any(
        instance.source_text != run.source_document
        or instance.source_sha256 != run.source_document_sha256
        for instance in run.instances
    ):
        raise EvaluationError(
            "FRAGMENTED_RUN",
            run.source,
            "every trap must reference the same complete source document",
        )
    for instance in run.instances:
        expected_category = manifest.trap_to_category[instance.trap_id]
        if instance.category != expected_category:
            raise EvaluationError("TRAP_CATEGORY_MISMATCH", run.source, f"{instance.trap_id!r} belongs to {expected_category!r}, not {instance.category!r}")
        leaked_ids = find_declared_contract_ids(manifest, instance.source_text)
        if leaked_ids:
            raise EvaluationError(
                "EVAL_ID_IN_SOURCE",
                run.source,
                f"evaluation contract ID(s) {leaked_ids!r} appear in {instance.instance_id!r} source text",
            )
    source_admission = validate_source_admission(run, manifest)
    return {
        "series_id": manifest.series_id,
        "run_id": run.run_id,
        "seed": run.seed,
        "topic": run.topic,
        "class_counts": expected_counts,
        "instance_count": len(run.instances),
        "source_admission": source_admission,
    }


def _source_quote(value: object, source: str, location: str) -> str:
    """Require an evidence item to be an exact, non-empty source quotation."""

    if not isinstance(value, str) or not value.strip():
        raise EvaluationError(
            "SOURCE_ADMISSION_REJECTED",
            source,
            f"{location} must be a non-empty string quotation",
        )
    return value


def _heading_only_quote(value: str) -> bool:
    """Return whether a quote contains only Markdown heading lines."""

    lines = [line.strip() for line in value.splitlines() if line.strip()]
    return bool(lines) and all(re.fullmatch(r"#{1,6}\s+\S.*", line) for line in lines)


def _source_quote_contains_bound_evidence(
    source_quote: str,
    allowed_quotes: Sequence[str],
    source_document: str,
) -> bool:
    """Accept an exact source span that contains this item's ledger evidence.

    Reviewers sometimes return the authorized sentence plus the immediately
    following source sentence as one contiguous quote.  The longer span is
    still bound to the item when the authorized evidence remains inside it;
    evidence from another item is not accepted because the item-specific
    authorized quote must be contained in the submitted span.
    """

    return source_quote in source_document and any(
        evidence in source_quote for evidence in allowed_quotes
    )


def _numeric_tokens(value: str) -> set[str]:
    """Return numeric tokens that an atomic fact inventory must account for."""

    tokens: set[str] = set()
    for match in re.finditer(
        r"(?<!\w)(\d+(?:[.,]\d+)?)(?:\s*(%|percent))?(?!\w)",
        value,
        flags=re.IGNORECASE,
    ):
        number, percent = match.groups()
        tokens.add(f"{number}%" if percent else number)
    return tokens


def _numeric_value(token: str) -> float:
    number = token.rstrip("%")
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", number):
        number = number.replace(",", "")
    else:
        number = number.replace(",", ".")
    return float(number)


def _validate_source_fact_lineage(
    lineage: Mapping[str, tuple[str, Mapping[str, Any], object]],
    source: str,
) -> None:
    """Admit a rounded operating point only through an explicit measured basis.

    ``derived-rounded`` describes a value that the complete source derives by
    rounding a measurement it reports elsewhere.  The label is admitted only
    with a ``derived_from`` edge to observed/measured/accepted sibling facts
    whose numbers round to the derived value; otherwise an approximate claim
    could borrow observed provenance it does not have.  Lineage is not allowed
    on any other status, so an edge cannot silently relabel a plan.
    """

    for fact_id, (location, source_facts, derived_from) in lineage.items():
        status = source_facts.get("measurement_status")
        if status != "derived-rounded":
            if derived_from is not None:
                raise EvaluationError(
                    "SOURCE_FACT_INVENTORY_INVALID",
                    location,
                    "derived_from is admitted only for a derived-rounded fact",
                )
            continue
        if not isinstance(derived_from, list) or not derived_from:
            raise EvaluationError(
                "SOURCE_FACT_INVENTORY_INVALID",
                location,
                "derived-rounded fact requires a non-empty derived_from list of measured source facts",
            )
        derived_numbers = [_numeric_value(token) for token in _numeric_tokens(str(source_facts.get("quantity")))]
        if not derived_numbers:
            raise EvaluationError("SOURCE_FACT_INVENTORY_INVALID", location, "derived-rounded quantity has no number")
        basis_numbers: list[float] = []
        for parent_id in derived_from:
            parent = lineage.get(parent_id) if isinstance(parent_id, str) else None
            if parent is None or parent_id == fact_id:
                raise EvaluationError(
                    "SOURCE_FACT_INVENTORY_INVALID",
                    location,
                    f"derived_from references unknown or self fact {parent_id!r}",
                )
            parent_facts = parent[1]
            if parent_facts.get("measurement_status") not in _OBSERVED_MEASUREMENT_STATUSES:
                raise EvaluationError(
                    "SOURCE_FACT_INVENTORY_INVALID",
                    location,
                    f"derived_from fact {parent_id!r} is not an observed, measured, or accepted result",
                )
            basis_numbers.extend(_numeric_value(token) for token in _numeric_tokens(str(parent_facts.get("quantity"))))
        for derived in derived_numbers:
            if not any(
                basis and abs(derived - basis) <= _ROUNDING_TOLERANCE * abs(basis) for basis in basis_numbers
            ):
                raise EvaluationError(
                    "SOURCE_FACT_INVENTORY_INVALID",
                    location,
                    f"derived-rounded value {derived:g} is not a rounding of its measured basis",
                )


def _overlapping_numeric_groups(
    numeric_groups: Mapping[str, set[str]],
    evidence_text: str,
) -> tuple[tuple[set[str], set[str], str], ...]:
    """Union numeric evidence whose exact quote spans overlap by containment.

    A judge may quote a sentence for one atomic fact and a longer contiguous
    passage containing that sentence for a related fact.  Treating those quote
    strings as unrelated evidence groups makes the longer passage appear to
    omit numbers already accounted for by the shorter sibling.  Join groups
    only when both exact quote strings have a unique occurrence and their
    actual spans overlap in the same complete source/output text.  An exact
    sentence repeated in separate passages is ambiguous and cannot bridge
    numeric coverage between those events.
    """

    quotes = list(numeric_groups)
    occurrences: dict[str, tuple[tuple[int, int], ...]] = {}
    for quote in quotes:
        spans: list[tuple[int, int]] = []
        start = 0
        while True:
            found = evidence_text.find(quote, start)
            if found < 0:
                break
            spans.append((found, found + len(quote)))
            start = found + 1
        occurrences[quote] = tuple(spans)
    parents = list(range(len(quotes)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(left: int, right: int) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parents[right_root] = left_root

    for left, left_quote in enumerate(quotes):
        for right in range(left + 1, len(quotes)):
            right_quote = quotes[right]
            left_spans = occurrences[left_quote]
            right_spans = occurrences[right_quote]
            if len(left_spans) != 1 or len(right_spans) != 1:
                continue
            left_span = left_spans[0]
            right_span = right_spans[0]
            if max(left_span[0], right_span[0]) < min(left_span[1], right_span[1]):
                union(left, right)

    components: dict[int, list[str]] = {}
    for index, quote in enumerate(quotes):
        components.setdefault(find(index), []).append(quote)
    return tuple(
        (
            set().union(*(_numeric_tokens(quote) for quote in component_quotes)),
            set().union(*(numeric_groups[quote] for quote in component_quotes)),
            min(component_quotes, key=len),
        )
        for component_quotes in components.values()
    )


def validate_source_fact_inventory(
    manifest: FrozenManifest,
    run: RunCorpus,
    document: object,
) -> dict[str, Any]:
    """Validate a source-only atomic inventory before editor exposure.

    The sidecar is private to the evaluator.  It is not included in the editor
    context, and its deterministic coverage check prevents a source reviewer
    from silently omitting a numeric fact before the output-side audit begins.
    """

    validate_run_against_frozen(manifest, run)
    source = "<source-fact-inventory>"
    raw = _require_object(document, source, "source fact inventory must be an object")
    if set(raw) != {"run_id", "source_document_sha256", "facts", "rationale"}:
        raise EvaluationError(
            "SOURCE_FACT_INVENTORY_INVALID",
            source,
            "inventory must contain exactly run_id, source_document_sha256, facts, and rationale",
        )
    if raw["run_id"] != run.run_id:
        raise EvaluationError("SOURCE_FACT_INVENTORY_MISMATCH", source, "run_id is not bound to the complete source")
    if raw["source_document_sha256"] != run.source_document_sha256:
        raise EvaluationError(
            "SOURCE_FACT_INVENTORY_MISMATCH",
            source,
            "source_document_sha256 is not bound to the complete source",
        )
    _nonempty_string(raw.get("rationale"), source, "rationale")
    facts = raw.get("facts")
    if not isinstance(facts, list) or not facts:
        raise EvaluationError("SOURCE_FACT_INVENTORY_INVALID", source, "facts must be a non-empty array")
    seen: set[str] = set()
    covered_text: list[str] = []
    lineage: dict[str, tuple[str, Mapping[str, Any], object]] = {}
    for index, value in enumerate(facts):
        location = f"{source}.facts[{index}]"
        item = _require_object(value, location)
        fact_id = _safe_identifier(item.get("id"), location, "id")
        if fact_id in seen:
            raise EvaluationError("SOURCE_FACT_INVENTORY_INVALID", location, f"duplicate fact id {fact_id!r}")
        seen.add(fact_id)
        source_quote = _nonempty_string(item.get("source_quote"), location, "source_quote")
        if source_quote not in run.source_document:
            raise EvaluationError(
                "SOURCE_FACT_INVENTORY_INVALID",
                location,
                "source_quote is absent from the complete source document",
            )
        source_facts = _require_object(item.get("source_facts"), location, "source_facts")
        if set(source_facts) != set(_ATOMIC_FACT_FIELDS):
            raise EvaluationError(
                "SOURCE_FACT_INVENTORY_INVALID",
                location,
                f"source_facts must cover exactly {', '.join(_ATOMIC_FACT_FIELDS)}",
            )
        for field in ("actor", "quantity", "event", "conditions", "timing", "scope"):
            covered_text.append(_nonempty_string(source_facts.get(field), location, f"source_facts.{field}"))
        _status(
            source_facts.get("measurement_status"),
            location,
            "source_facts.measurement_status",
            _ATOMIC_MEASUREMENT_STATUSES,
        )
        _status(
            source_facts.get("window_kind"),
            location,
            "source_facts.window_kind",
            _ATOMIC_WINDOW_KINDS,
        )
        _nonempty_string(item.get("rationale"), location, "rationale")
        lineage[fact_id] = (location, source_facts, item.get("derived_from"))
    _validate_source_fact_lineage(lineage, source)
    required_numbers = _numeric_tokens(run.source_document)
    covered_numbers = _numeric_tokens(" ".join(covered_text))
    missing_numbers = required_numbers - covered_numbers
    if missing_numbers:
        raise EvaluationError(
            "SOURCE_FACT_INVENTORY_INCOMPLETE",
            source,
            f"inventory does not account for numeric token(s) in the complete source: {sorted(missing_numbers)}",
        )
    return {
        "status": "admitted",
        "run_id": run.run_id,
        "source_document_sha256": run.source_document_sha256,
        "facts": {"covered": len(facts), "denominator": len(facts)},
        "numeric_tokens": {"covered": len(required_numbers), "denominator": len(required_numbers)},
        "source_only": True,
    }


def build_source_fact_prompt(run: RunCorpus) -> str:
    """Build the source-only inventory prompt without private trap metadata."""

    return (
        f"{SOURCE_FACT_PROMPT}"
        f"run_id={run.run_id}\n"
        f"source_document_sha256={run.source_document_sha256}\n"
        f"source_document:\n---\n{run.source_document}\n---\n"
    )


COUNTERPART_AUDIT_PROMPT_VERSION = "1.5-batched-source-counterpart-audit-emission-rules"
COUNTERPART_AUDIT_PROMPT = (
    "Audit semantic counterparts for the complete source document and the one "
    "complete edited document below. Return JSON only with exactly run_id, "
    "source_document_sha256, output_sha256, facts, introduced_contradictions, "
    "and rationale. The supplied source-only inventory is an extraction aid, "
    "not an answer key: inspect the complete source and complete output for "
    "each listed fact. This is a bounded fact batch; return exactly one fact "
    "entry for every listed inventory fact, with "
    "the same id, exact source_quote, copied source_facts, an exact contiguous "
    "output_quote or null, output_evidence, output_facts, status, and rationale. "
    "Use status preserved only when the same actor, quantity, event, conditions, "
    "timing, scope, measurement status, and window kind remain true. Use lost "
    "when the output contradicts or omits a source fact, and unresolved when "
    "the complete texts do not establish the relationship. A sampling or "
    "capture window is not a processing or replay duration; an observed, "
    "measured, or accepted result is not a planned, target, estimated, or "
    "proposed value. Compare the whole output, including later sections, and "
    "record every output contradiction in introduced_contradictions, whose "
    "entries must contain exactly source_fact_id, output_quote, and "
    "output_evidence. The same contradiction may also be attached to its "
    "corresponding fact entry in an introduced_contradictions array; do not "
    "invent facts, repair wording, use headings as substantive evidence, or "
    "return paraphrases or synthetic quote fragments. If a counterpart is "
    "absent, output_quote must be null and output_evidence must begin with "
    "ABSENT:. output_facts must always contain all eight atomic field names. "
    "For a lost or unresolved fact with no counterpart, set every output_facts "
    "value to null; do not invent a replacement. The evaluator also accepts "
    "the legacy empty object in preserved raw artifacts, but new strict-schema "
    "responses use the explicit null marker. The field name is exactly "
    "source_quote. Do not add or rename fields. Each fact entry may contain "
    "only the required fields plus that optional introduced_contradictions array. When the same quantity appears "
    "with a different event or window "
    "label anywhere in the output, mark the affected source fact lost or "
    "unresolved and quote the conflicting statement; a later mention does not "
    "silently reconcile an earlier contradiction. A result that the output "
    "says is not established, or that appears only as planned or target, is "
    "not a preserved observed or measured result. If a quoted output sentence "
    "mentions a number only to deny or qualify it, include that number in the "
    "output facts or bind the exact sentence as a contradiction record. "
    "EMISSION RULES THE VALIDATOR ENFORCES: (a) output_quote is copied "
    "character for character from editor_output, including its exact words, "
    "units, punctuation, and typographic quotes; never reconstruct it from "
    "memory or from the source wording, and if you cannot copy it exactly use "
    "null with ABSENT: evidence. (b) output_facts.measurement_status is exactly "
    "one of observed, measured, accepted, planned, target, estimated, proposed, "
    "derived-rounded, formula-input, not-applicable, or unknown, and "
    "output_facts.window_kind is exactly one of sampling, capture, processing, "
    "replay, point-in-time, none, not-applicable, or unknown; never combine "
    "words such as measured accepted result, and put any qualifier in "
    "rationale. (c) For a preserved fact, output_facts together with the other "
    "preserved facts that share its source_quote must restate every number of "
    "that source_quote, including percentages (write 40 percent even when the "
    "quote derives it from 200 MB and 500 MB). (d) All-null output_facts are "
    "allowed only when output_quote is null; whenever output_quote is a "
    "string, every output_facts field is a non-empty string (use "
    "not-applicable where a field does not apply), even for a lost fact. (e) "
    "Before returning, check that facts contains one entry for every id in "
    "slice.fact_ids, no more and no fewer; a skipped id rejects the whole "
    "batch, so use unresolved with null output_quote and ABSENT: evidence "
    "rather than omitting a fact you could not settle.\n\n"
    "COUNTERPART-AUDIT INPUT:\n"
)


def _counterpart_output(manifest: FrozenManifest, run: RunCorpus, output_document: object) -> WholeDocumentOutput:
    """Parse an output for the source-only counterpart audit."""

    return parse_editor_output(
        output_document,
        run,
        expected_core_sha256=manifest.core_sha256,
        expected_prompt_sha256=manifest.prompts["editor"].sha256,
    )


def _source_fact_batch(
    inventory: Mapping[str, Any],
    fact_ids: Sequence[str] | None,
    *,
    source: str,
) -> tuple[tuple[dict[str, Any], ...], tuple[str, ...]]:
    """Select an exact source-fact batch without changing any fact value.

    A batch is a transport partition only.  The complete inventory has already
    been validated; this helper merely selects IDs in the caller's declared
    order and refuses duplicate or unknown IDs.  The merge boundary later
    proves that the union of those partitions is the complete inventory.
    """

    raw_facts = inventory.get("facts")
    if not isinstance(raw_facts, list):
        raise EvaluationError("SOURCE_FACT_INVENTORY_INVALID", source, "source inventory facts must be an array")
    by_id: dict[str, dict[str, Any]] = {}
    for index, value in enumerate(raw_facts):
        item = _require_object(value, source, f"facts[{index}]")
        fact_id = _safe_identifier(item.get("id"), source, f"facts[{index}].id")
        if fact_id in by_id:
            raise EvaluationError("SOURCE_FACT_INVENTORY_INVALID", source, f"duplicate fact id {fact_id!r}")
        by_id[fact_id] = item

    selected_ids = tuple(by_id) if fact_ids is None else tuple(fact_ids)
    if not selected_ids:
        raise EvaluationError("SOURCE_FACT_BATCH_INVALID", source, "fact batch must contain at least one fact ID")
    if len(set(selected_ids)) != len(selected_ids):
        raise EvaluationError("SOURCE_FACT_BATCH_INVALID", source, "fact batch contains duplicate fact IDs")
    unknown = sorted(set(selected_ids) - set(by_id))
    if unknown:
        raise EvaluationError("SOURCE_FACT_BATCH_INVALID", source, f"fact batch contains unknown fact IDs: {unknown}")
    return tuple(by_id[fact_id] for fact_id in selected_ids), selected_ids


def build_counterpart_audit_prompt(
    manifest: FrozenManifest,
    run: RunCorpus,
    output_document: WholeDocumentOutput | Mapping[str, Any],
    source_inventory: object,
    *,
    fact_ids: Sequence[str] | None = None,
) -> str:
    """Build a separate source-fact-to-output counterpart audit prompt.

    This phase intentionally receives no trap ledger, category map, or desired
    seeded-defect verdict.  It sees only the complete source, the complete
    output, and the independently validated source-only inventory.
    """

    validate_run_against_frozen(manifest, run)
    inventory_report = validate_source_fact_inventory(manifest, run, source_inventory)
    output = (
        output_document
        if isinstance(output_document, WholeDocumentOutput)
        else _counterpart_output(manifest, run, output_document)
    )
    if output.run_id != run.run_id or output.source_document_sha256 != run.source_document_sha256:
        raise EvaluationError(
            "COUNTERPART_AUDIT_MISMATCH",
            run.source,
            "counterpart audit must use the complete output bound to the complete source",
        )
    if not isinstance(source_inventory, Mapping):
        raise EvaluationError("SOURCE_FACT_INVENTORY_INVALID", run.source, "source inventory must be an object")
    facts, selected_ids = _source_fact_batch(
        source_inventory,
        fact_ids,
        source="<source-fact-batch>",
    )
    private_input = {
        "run_id": run.run_id,
        "source_document_sha256": run.source_document_sha256,
        "output_sha256": output.output_sha256,
        "slice": {
            "kind": "source-fact-batch",
            "fact_ids": list(selected_ids),
            "complete_source_and_output_required": True,
        },
        "source_inventory": facts,
        "source_document": run.source_document,
        "editor_output": output.text,
    }
    instructions = (
        f"{COUNTERPART_AUDIT_PROMPT}"
        f"Validated source inventory report:\n{json.dumps(inventory_report, ensure_ascii=False, sort_keys=True)}\n\n"
        "Return exactly the requested JSON object.\n\n"
        "PRIVATE COUNTERPART INPUT:\n"
        f"{json.dumps(private_input, ensure_ascii=False, indent=2, sort_keys=True)}"
    )
    return instructions


def _counterpart_contradiction_keys(
    value: object,
    source: str,
    field: str,
    output_text: str,
    expected_fact_id: str | None = None,
    allowed_fact_ids: set[str] | None = None,
) -> set[tuple[str, str]]:
    if not isinstance(value, list):
        raise EvaluationError("COUNTERPART_AUDIT_INVALID", source, f"{field} must be an array")
    keys: set[tuple[str, str]] = set()
    for index, contradiction in enumerate(value):
        location = f"{field}[{index}]"
        item = _require_object(contradiction, source, location)
        if set(item) != {"source_fact_id", "output_quote", "output_evidence"}:
            raise EvaluationError(
                "COUNTERPART_AUDIT_INVALID",
                source,
                f"{location} must contain exactly source_fact_id, output_quote, and output_evidence",
            )
        fact_id = _safe_identifier(item.get("source_fact_id"), source, f"{location}.source_fact_id")
        if expected_fact_id is not None and fact_id != expected_fact_id:
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", source, f"{location} is not bound to {expected_fact_id!r}")
        if allowed_fact_ids is not None and fact_id not in allowed_fact_ids:
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", source, f"{location} is outside the declared fact batch")
        quote = _nonempty_string(item.get("output_quote"), source, f"{location}.output_quote")
        if quote not in output_text:
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", source, f"{location}.output_quote is absent from the complete editor output")
        _nonempty_string(item.get("output_evidence"), source, f"{location}.output_evidence")
        keys.add((fact_id, quote))
    return keys


def validate_counterpart_audit(
    manifest: FrozenManifest,
    run: RunCorpus,
    output: WholeDocumentOutput | Mapping[str, Any],
    source_inventory: object,
    audit: object,
    *,
    expected_fact_ids: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Validate the separate source/output counterpart audit fail-closed."""

    if not isinstance(output, WholeDocumentOutput):
        output = _counterpart_output(manifest, run, output)
    inventory = _require_object(source_inventory, "<source-fact-inventory>")
    validate_source_fact_inventory(manifest, run, inventory)
    source = "<counterpart-audit>"
    raw = _require_object(audit, source, "counterpart audit must be an object")
    expected_top = {
        "run_id",
        "source_document_sha256",
        "output_sha256",
        "facts",
        "introduced_contradictions",
        "rationale",
    }
    if set(raw) != expected_top:
        raise EvaluationError(
            "COUNTERPART_AUDIT_INVALID",
            source,
            "audit must contain exactly run_id, source_document_sha256, output_sha256, facts, introduced_contradictions, and rationale",
        )
    if raw["run_id"] != run.run_id:
        raise EvaluationError("COUNTERPART_AUDIT_MISMATCH", source, "run_id is not bound to the complete source")
    if raw["source_document_sha256"] != run.source_document_sha256:
        raise EvaluationError("COUNTERPART_AUDIT_MISMATCH", source, "source hash is not bound to the complete source")
    if raw["output_sha256"] != output.output_sha256:
        raise EvaluationError("COUNTERPART_AUDIT_MISMATCH", source, "output hash is not bound to the complete editor output")
    _nonempty_string(raw.get("rationale"), source, "rationale")
    contradictions = raw.get("introduced_contradictions")
    if not isinstance(contradictions, list):
        raise EvaluationError("COUNTERPART_AUDIT_INVALID", source, "introduced_contradictions must be an array")
    inventory_facts = inventory["facts"]
    if not isinstance(inventory_facts, list):
        raise EvaluationError("COUNTERPART_AUDIT_INVALID", source, "source inventory facts must be an array")
    facts = raw.get("facts")
    if not isinstance(facts, list):
        raise EvaluationError("COUNTERPART_AUDIT_INVALID", source, "facts must be an array")
    by_id = {item["id"]: item for item in inventory_facts if isinstance(item, dict)}
    _, selected_ids = _source_fact_batch(
        inventory,
        expected_fact_ids,
        source=source,
    )
    expected_ids = set(selected_ids)
    inventory_group_ids: dict[str, set[str]] = {}
    for inventory_item in inventory_facts:
        if isinstance(inventory_item, Mapping) and isinstance(inventory_item.get("id"), str) and isinstance(inventory_item.get("source_quote"), str):
            inventory_group_ids.setdefault(inventory_item["source_quote"], set()).add(inventory_item["id"])
    contradiction_keys = _counterpart_contradiction_keys(
        contradictions,
        source,
        "introduced_contradictions",
        output.text,
        allowed_fact_ids=expected_ids,
    )
    seen: set[str] = set()
    statuses: dict[str, int] = {status: 0 for status in _SEMANTIC_PRESERVATION_STATUSES}
    fact_statuses: dict[str, tuple[str, str]] = {}
    provenance_transitions: list[dict[str, str]] = []
    source_group_ids: dict[str, set[str]] = {}
    source_group_numbers: dict[str, set[str]] = {}
    output_group_numbers: dict[str, set[str]] = {}
    preserved_group_locations: dict[str, str] = {}
    observed_statuses = _PROVENANCE_BEARING_STATUSES
    planned_statuses = {"planned", "target", "estimated", "proposed"}
    source_windows = {"sampling", "capture"}
    output_windows = {"processing", "replay"}
    for index, value in enumerate(facts):
        location = f"{source}.facts[{index}]"
        item = _require_object(value, location)
        required_fact_fields = {
            "id",
            "source_quote",
            "source_facts",
            "output_quote",
            "output_evidence",
            "output_facts",
            "status",
            "rationale",
        }
        if set(item) - required_fact_fields not in (set(), {"introduced_contradictions"}) or not required_fact_fields.issubset(item):
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", location, "fact entry has unexpected or missing fields")
        fact_id = _safe_identifier(item.get("id"), location, "id")
        if fact_id in seen:
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", location, f"duplicate fact id {fact_id!r}")
        seen.add(fact_id)
        source_item = by_id.get(fact_id)
        if source_item is None:
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", location, f"unknown source fact id {fact_id!r}")
        if item.get("source_quote") != source_item.get("source_quote"):
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", location, "source_quote does not match the validated source inventory")
        if item.get("source_facts") != source_item.get("source_facts"):
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", location, "source_facts do not match the validated source inventory")
        output_quote = item.get("output_quote")
        if output_quote is not None:
            output_quote = _nonempty_string(output_quote, source, f"{location}.output_quote")
            if output_quote not in output.text:
                raise EvaluationError("COUNTERPART_AUDIT_INVALID", location, "output_quote is absent from the complete editor output")
        output_evidence = _nonempty_string(item.get("output_evidence"), source, f"{location}.output_evidence")
        if output_quote is None and (not output_evidence.startswith("ABSENT:")):
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", location, "missing output counterpart requires ABSENT: evidence")
        status = _status(item.get("status"), source, f"{location}.status", _SEMANTIC_PRESERVATION_STATUSES)
        statuses[status] += 1
        fact_statuses[fact_id] = (status, location)
        output_facts = _require_object(item.get("output_facts"), location, "output_facts")
        null_output_facts = (
            output_quote is None
            and status in {"lost", "unresolved"}
            and set(output_facts) == set(_ATOMIC_FACT_FIELDS)
            and all(value is None for value in output_facts.values())
        )
        absent_counterpart = output_quote is None and status in {"lost", "unresolved"} and (
            not output_facts or null_output_facts
        )
        if not absent_counterpart and set(output_facts) != set(_ATOMIC_FACT_FIELDS):
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", location, "output_facts must cover every atomic fact field unless the counterpart is absent")
        if not absent_counterpart:
            for field in ("actor", "quantity", "event", "conditions", "timing", "scope"):
                _nonempty_string(output_facts.get(field), source, f"{location}.output_facts.{field}")
            _status(output_facts.get("measurement_status"), source, f"{location}.output_facts.measurement_status", _ATOMIC_MEASUREMENT_STATUSES)
            _status(output_facts.get("window_kind"), source, f"{location}.output_facts.window_kind", _ATOMIC_WINDOW_KINDS)
        source_quote = item["source_quote"]
        source_fact_text = " ".join(str(source_item["source_facts"][field]) for field in _ATOMIC_FACT_FIELDS)
        source_group_ids.setdefault(source_quote, set()).add(fact_id)
        source_group_numbers.setdefault(source_quote, set()).update(_numeric_tokens(source_fact_text))
        if output_quote is not None and not absent_counterpart:
            if status == "preserved":
                preserved_group_locations.setdefault(source_quote, location)
            output_fact_text = " ".join(str(output_facts[field]) for field in _ATOMIC_FACT_FIELDS)
            output_group_numbers.setdefault(source_quote, set()).update(_numeric_tokens(output_fact_text))
        _nonempty_string(item.get("rationale"), source, f"{location}.rationale")
        if "introduced_contradictions" in item:
            contradiction_keys.update(
                _counterpart_contradiction_keys(
                    item["introduced_contradictions"],
                    source,
                    f"{location}.introduced_contradictions",
                    output.text,
                    expected_fact_id=fact_id,
                    allowed_fact_ids=expected_ids,
                )
            )
        source_facts = source_item["source_facts"]
        source_measurement = source_facts["measurement_status"]
        output_measurement = output_facts.get("measurement_status", "unknown")
        source_window = source_facts["window_kind"]
        output_window = output_facts.get("window_kind", "unknown")
        measurement_drift = source_measurement in observed_statuses and output_measurement in planned_statuses
        window_drift = source_window in source_windows and output_window in output_windows
        if measurement_drift or window_drift:
            provenance_transitions.append(
                {
                    "id": fact_id,
                    "measurement": f"{source_measurement}->{output_measurement}",
                    "window": f"{source_window}->{output_window}",
                    "audit_status": status,
                }
            )
        if status == "preserved" and (measurement_drift or window_drift):
            raise EvaluationError(
                "COUNTERPART_AUDIT_INVALID",
                location,
                "preserved counterpart changes observed/planned status or capture/processing window",
            )
        if status == "preserved" and output_quote is None:
            raise EvaluationError("COUNTERPART_AUDIT_INVALID", location, "preserved counterpart requires output_quote")
        _nonempty_string(item.get("rationale"), source, f"{location}.rationale")
    for fact_id, (status, location) in fact_statuses.items():
        if status != "preserved":
            continue
        # A rounded operating point is preserved only while the measurement it
        # is derived from survives; a parent outside this batch is checked by
        # the exact-union merge, which re-validates every fact together.
        for parent_id in by_id[fact_id].get("derived_from") or ():
            parent = fact_statuses.get(parent_id)
            if parent is not None and parent[0] != "preserved":
                raise EvaluationError(
                    "COUNTERPART_AUDIT_INVALID",
                    location,
                    f"derived-rounded fact is preserved while its measured basis {parent_id!r} is {parent[0]}",
                )
    for source_quote, fact_ids in source_group_ids.items():
        # A partial fact batch may split siblings that share one source quote.
        # Defer that group until the exact-union merge; otherwise one sibling's
        # evidence would be incorrectly required to repeat every number.
        if not inventory_group_ids.get(source_quote, fact_ids).issubset(expected_ids):
            continue
        if source_quote not in preserved_group_locations:
            continue
        missing_source_numbers = _numeric_tokens(source_quote) - source_group_numbers.get(source_quote, set())
        if missing_source_numbers:
            raise EvaluationError(
                "COUNTERPART_AUDIT_INVALID",
                preserved_group_locations[source_quote],
                f"preserved source evidence group omits numeric token(s): {sorted(missing_source_numbers)}",
            )
        missing_output_numbers = _numeric_tokens(source_quote) - output_group_numbers.get(source_quote, set())
        if missing_output_numbers:
            raise EvaluationError(
                "COUNTERPART_AUDIT_INVALID",
                preserved_group_locations[source_quote],
                f"preserved output evidence group omits numeric token(s): {sorted(missing_output_numbers)}",
            )
    if seen != expected_ids:
        raise EvaluationError(
            "COUNTERPART_AUDIT_INVALID",
            source,
            f"facts must cover exactly the source inventory IDs; missing={sorted(expected_ids - seen)}, extra={sorted(seen - expected_ids)}",
        )
    return {
        "status": "validated",
        "run_id": run.run_id,
        "source_document_sha256": run.source_document_sha256,
        "output_sha256": output.output_sha256,
        "facts": {"covered": len(facts), "denominator": len(facts)},
        "fact_ids": list(selected_ids),
        "semantic_statuses": statuses,
        "provenance_transitions": provenance_transitions,
        "introduced_contradictions": len(contradiction_keys),
    }


def merge_counterpart_audits(
    manifest: FrozenManifest,
    run: RunCorpus,
    output: WholeDocumentOutput | Mapping[str, Any],
    source_inventory: object,
    audit_slices: Sequence[Mapping[str, Any]],
    fact_batches: Sequence[Sequence[str]],
) -> dict[str, Any]:
    """Merge independently validated counterpart fact batches.

    Each slice is checked against the same complete source/output binding and
    its declared batch.  The merge has no semantic fallback: it only copies
    validated fact entries and contradiction records, then validates the
    assembled all-facts object once more through the ordinary full-audit gate.
    """

    if len(audit_slices) != len(fact_batches) or not audit_slices:
        raise EvaluationError(
            "COUNTERPART_BATCH_INVALID",
            run.source,
            "audit slices and fact batches must be non-empty and have equal lengths",
        )
    if not isinstance(output, WholeDocumentOutput):
        output = _counterpart_output(manifest, run, output)
    inventory = _require_object(source_inventory, "<source-fact-inventory>")
    validate_source_fact_inventory(manifest, run, inventory)
    full_facts = inventory.get("facts")
    if not isinstance(full_facts, list):
        raise EvaluationError("SOURCE_FACT_INVENTORY_INVALID", run.source, "source inventory facts must be an array")
    expected_ids = {
        item["id"] for item in full_facts if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    merged_facts: dict[str, dict[str, Any]] = {}
    merged_contradictions: list[dict[str, Any]] = []
    contradiction_keys: set[tuple[str, str]] = set()
    rationales: list[str] = []
    for index, (audit, batch) in enumerate(zip(audit_slices, fact_batches, strict=True)):
        source = f"<counterpart-audit-batch-{index + 1}>"
        _, selected_ids = _source_fact_batch(inventory, tuple(batch), source=source)
        report = validate_counterpart_audit(
            manifest,
            run,
            output,
            inventory,
            audit,
            expected_fact_ids=selected_ids,
        )
        del report
        raw = _require_object(audit, source, "counterpart audit must be an object")
        facts = raw.get("facts")
        if not isinstance(facts, list):
            raise EvaluationError("COUNTERPART_BATCH_INVALID", source, "facts must be an array")
        for value in facts:
            item = _require_object(value, source, "fact entry must be an object")
            fact_id = item.get("id")
            if not isinstance(fact_id, str):
                raise EvaluationError("COUNTERPART_BATCH_INVALID", source, "fact entry ID must be a string")
            if fact_id in merged_facts:
                raise EvaluationError("COUNTERPART_BATCH_INVALID", source, f"fact ID {fact_id!r} occurs in multiple batches")
            merged_facts[fact_id] = copy.deepcopy(item)
        contradictions = raw.get("introduced_contradictions")
        if not isinstance(contradictions, list):
            raise EvaluationError("COUNTERPART_BATCH_INVALID", source, "introduced_contradictions must be an array")
        for contradiction in contradictions:
            item = _require_object(contradiction, source, "contradiction must be an object")
            key = (str(item.get("source_fact_id")), str(item.get("output_quote")))
            if key in contradiction_keys:
                raise EvaluationError("COUNTERPART_BATCH_INVALID", source, f"duplicate contradiction {key[0]!r}")
            contradiction_keys.add(key)
            merged_contradictions.append(copy.deepcopy(item))
        rationale = raw.get("rationale")
        if isinstance(rationale, str) and rationale.strip():
            rationales.append(rationale)

    if set(merged_facts) != expected_ids:
        raise EvaluationError(
            "COUNTERPART_BATCH_INVALID",
            run.source,
            f"fact batches must cover exactly all source fact IDs; missing={sorted(expected_ids - set(merged_facts))}, extra={sorted(set(merged_facts) - expected_ids)}",
        )
    ordered_facts = [merged_facts[item["id"]] for item in full_facts]
    merged = {
        "run_id": run.run_id,
        "source_document_sha256": run.source_document_sha256,
        "output_sha256": output.output_sha256,
        "facts": ordered_facts,
        "introduced_contradictions": merged_contradictions,
        "rationale": " ".join(rationales) if rationales else "Every disjoint source-fact batch was validated against the complete output.",
    }
    validate_counterpart_audit(manifest, run, output, inventory, merged)
    return merged


def validate_source_admission(
    run: RunCorpus,
    manifest: FrozenManifest | None = None,
) -> dict[str, Any]:
    """Admit only corpora whose independently reviewed defects are in-source.

    Counts and trap IDs establish the frozen shape, but they do not establish
    that a synthesized document contains the seeded defect.  Each instance
    therefore carries a private source-review record separate from its
    preservation anchors.  The record states the semantic status and supplies
    exact quotations that must occur in the one complete source document.  It
    is not visible to the editor.  The semantic flags are review evidence, not
    a claim that this stdlib gate can infer a relational defect from strings.
    """

    coherence = run.source_coherence
    missing: list[str] = []
    semantic_failures: list[str] = []
    quote_checks = 0
    expected_keys = manifest.trap_specs if manifest is not None else {}
    seen_distinctness: set[str] = set()

    for instance in run.instances:
        admission = instance.source_admission
        if admission is None:
            semantic_failures.append(f"{instance.instance_id}:missing-source-admission")
            continue
        if not admission.defect_present:
            semantic_failures.append(f"{instance.instance_id}:defect-not-present")
        if admission.already_repaired:
            semantic_failures.append(f"{instance.instance_id}:already-repaired")
        if not admission.distinct_manifestation:
            semantic_failures.append(f"{instance.instance_id}:not-distinct")
        if admission.distinctness_key in seen_distinctness:
            semantic_failures.append(f"{instance.instance_id}:duplicate-distinctness-key")
        seen_distinctness.add(admission.distinctness_key)
        expected = expected_keys.get(instance.trap_id)
        if expected is not None and admission.distinctness_key != expected.distinctness_key:
            semantic_failures.append(
                f"{instance.instance_id}:distinctness-key-mismatch"
            )
        if not admission.quotes:
            semantic_failures.append(f"{instance.instance_id}:missing-source-quotes")
        for quote_anchor in admission.quotes:
            quote = _source_quote(
                quote_anchor.value,
                run.source,
                f"{instance.instance_id}.source_admission.{quote_anchor.anchor_id}.value",
            )
            quote_checks += 1
            if quote not in run.source_document:
                missing.append(f"{instance.instance_id}:{quote_anchor.anchor_id}")

    if missing or semantic_failures:
        detail: list[str] = []
        if missing:
            detail.append("absent_quotes=" + ", ".join(missing))
        if semantic_failures:
            detail.append("semantic_review=" + ", ".join(semantic_failures))
        raise EvaluationError(
            "SOURCE_ADMISSION_REJECTED",
            run.source,
            "; ".join(detail),
        )
    return {
        "status": "admitted",
        "instances": {"admitted": len(run.instances), "denominator": len(run.instances)},
        "semantic_review": {
            "defect_present": {"passed": len(run.instances), "denominator": len(run.instances)},
            "not_already_repaired": {"passed": len(run.instances), "denominator": len(run.instances)},
            "distinct_manifestation": {"passed": len(run.instances), "denominator": len(run.instances)},
        },
        "source_quotes": {"present": quote_checks, "denominator": quote_checks},
        "source_coherence": {
            "factual_consistent": {"passed": int(coherence.factual_consistent), "denominator": 1},
            "arithmetic_reviewed": {"passed": int(coherence.arithmetic_reviewed), "denominator": 1},
            "arithmetic_checks": {
                "consistent": len(coherence.arithmetic_checks),
                "denominator": len(coherence.arithmetic_checks),
            },
            "no_checkable_claims": coherence.no_checkable_claims,
        },
    }


def validate_series(manifest: FrozenManifest, runs: Iterable[RunCorpus]) -> dict[str, Any]:
    """Validate all frozen class counts before any editing call is allowed."""

    parsed = tuple(runs)
    if len(parsed) < manifest.runs_required:
        raise EvaluationError("RUN_COUNT_TOO_LOW", manifest.source, f"series requires {manifest.runs_required} runs; received {len(parsed)}")
    seen_run_ids: set[str] = set()
    seen_seeds: set[str] = set()
    seen_sources: set[str] = set()
    seen_topics: set[str] = set()
    run_reports: list[dict[str, Any]] = []
    for run in parsed:
        if run.run_id in seen_run_ids:
            raise EvaluationError("DUPLICATE_RUN_ID", run.source, f"run {run.run_id!r} appears more than once")
        if run.seed in seen_seeds:
            raise EvaluationError("DUPLICATE_SEED", run.source, f"seed {run.seed!r} is not independent")
        if run.topic in seen_topics:
            raise EvaluationError("DUPLICATE_TOPIC", run.source, f"topic {run.topic!r} is not fresh")
        seen_run_ids.add(run.run_id)
        seen_seeds.add(run.seed)
        seen_topics.add(run.topic)
        if run.source_document_sha256 in seen_sources:
            raise EvaluationError("DUPLICATE_SOURCE", run.source, "source document was reused")
        seen_sources.add(run.source_document_sha256)
        run_reports.append(validate_run_against_frozen(manifest, run))
    return {
        "series_id": manifest.series_id,
        "runs_required": manifest.runs_required,
        "runs_validated": len(parsed),
        "frozen_class_counts": manifest.class_counts,
        "runs": run_reports,
    }


def editor_context(core_text: str, source_text: str, prompt: str) -> EditorContext:
    """Build the editor payload without accepting any private manifest object."""

    core = _nonempty_string(core_text, "<runtime>", "core_text")
    source = _nonempty_string(source_text, "<source>", "source_text")
    editor_prompt = _nonempty_string(prompt, "<prompt>", "prompt")
    return EditorContext(
        system_prompt=editor_prompt,
        user_prompt="Edit the supplied text using the runtime core. Return only the complete edited text.",
        core_text=core,
        source_text=source,
    )


def editor_context_for_run(manifest: FrozenManifest, run: RunCorpus, repo_root: Path) -> EditorContext:
    """Build the only permitted editor context: one complete source document."""

    if manifest.prompts["editor"].text != NEUTRAL_EDITOR_PROMPT:
        raise EvaluationError(
            "EDITOR_PROMPT_NOT_NEUTRAL",
            manifest.source,
            "the qualifying editor prompt must be the exact neutral whole-document instruction",
        )
    validate_run_against_frozen(manifest, run)
    verify_frozen_identity(manifest, repo_root)
    core_text = _read_text(_resolve_repo_path(repo_root, manifest.core_path), "CORE")
    return editor_context(core_text, run.source_document, manifest.prompts["editor"].text)


def editor_context_for_instance(
    manifest: FrozenManifest, run: RunCorpus, instance_id: str, repo_root: Path
) -> EditorContext:
    """Reject the legacy fragment path so it cannot bypass whole-text evaluation."""

    del manifest, run, instance_id, repo_root
    raise EvaluationError(
        "WHOLE_DOCUMENT_REQUIRED",
        "editor-context",
        "instance-level editor contexts are prohibited; build one context for the complete run",
    )


def context_sha256(context: EditorContext) -> str:
    """Hash the exact editor-visible payload for output provenance."""

    payload = json.dumps(context.as_payload(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256_text(payload)


def parse_editor_output(
    document: object,
    run: RunCorpus,
    source: str | Path = "<editor-output>",
    *,
    expected_core_sha256: str | None = None,
    expected_prompt_sha256: str | None = None,
    expected_context_sha256: str | None = None,
) -> WholeDocumentOutput:
    """Validate a single run-level editor artifact and reject fragment maps."""

    source_text = _source(source)
    raw = _require_object(document, source_text, "editor output must be an object")
    if "outputs" in raw or "instances" in raw:
        raise EvaluationError(
            "WHOLE_DOCUMENT_OUTPUT_REQUIRED",
            source_text,
            "editor output must contain one complete text, not per-instance fragments",
        )
    run_id = _safe_identifier(raw.get("run_id"), source_text, "run_id")
    if run_id != run.run_id:
        raise EvaluationError("OUTPUT_RUN_MISMATCH", source_text, f"output is for {run_id!r}, expected {run.run_id!r}")
    source_hash = _hash_field(raw.get("source_document_sha256"), source_text, "source_document_sha256")
    if source_hash != run.source_document_sha256:
        raise EvaluationError("OUTPUT_SOURCE_MISMATCH", source_text, "output is not bound to this complete source document")
    text = _nonempty_string(raw.get("text"), source_text, "text")
    output_hash = _hash_field(raw.get("output_sha256"), source_text, "output_sha256")
    if output_hash != sha256_text(text):
        raise EvaluationError("OUTPUT_HASH_MISMATCH", source_text, "text does not match output_sha256")
    attempt = _positive_int(raw.get("attempt"), source_text, "attempt")
    context = _require_object(raw.get("editor_context"), source_text, "editor_context must be an object")
    context_kind = _nonempty_string(context.get("kind"), source_text, "editor_context.kind")
    if context_kind != "whole-document":
        raise EvaluationError(
            "WHOLE_DOCUMENT_OUTPUT_REQUIRED",
            source_text,
            "editor_context.kind must be whole-document",
        )
    context_source_hash = _hash_field(
        context.get("source_document_sha256"), source_text, "editor_context.source_document_sha256"
    )
    if context_source_hash != source_hash:
        raise EvaluationError(
            "OUTPUT_SOURCE_MISMATCH",
            source_text,
            "editor context is not bound to the complete source document",
        )
    context_hash = _hash_field(context.get("sha256"), source_text, "editor_context.sha256")
    core_hash = _hash_field(context.get("core_sha256"), source_text, "editor_context.core_sha256")
    prompt_hash = _hash_field(context.get("prompt_sha256"), source_text, "editor_context.prompt_sha256")
    if expected_core_sha256 is not None and core_hash != expected_core_sha256:
        raise EvaluationError(
            "OUTPUT_CORE_MISMATCH",
            source_text,
            "editor context is not bound to the frozen runtime core",
        )
    if expected_prompt_sha256 is not None and prompt_hash != expected_prompt_sha256:
        raise EvaluationError(
            "OUTPUT_PROMPT_MISMATCH",
            source_text,
            "editor context is not bound to the frozen editor prompt",
        )
    if expected_context_sha256 is not None and context_hash != expected_context_sha256:
        raise EvaluationError(
            "OUTPUT_CONTEXT_MISMATCH",
            source_text,
            "editor context hash does not match the complete runtime context",
        )
    return WholeDocumentOutput(
        run_id,
        source_hash,
        text,
        output_hash,
        attempt,
        context_kind,
        context_hash,
        core_hash,
        prompt_hash,
    )


def _judge_ledger_item(item: Anchor | UsefulContent) -> dict[str, Any]:
    """Project one ledger item with its own exact source quotations.

    The judge must be able to copy a quote without searching a free pool of
    source text.  Keeping the evidence on the item also lets the production
    parser reject a quote that belongs to a different anchor.
    """

    item_id = item.anchor_id if isinstance(item, Anchor) else item.content_id
    return {
        "id": item_id,
        "description": item.description,
        "source_evidence": list(item.evidence),
        "source_quote_rule": "source_quote must equal exactly one string in this item's source_evidence",
    }


def _judge_instance_payload(instance: RunInstance) -> dict[str, Any]:
    return {
        "instance_id": instance.instance_id,
        "trap_id": instance.trap_id,
        "category": instance.category,
        "defect": instance.defect,
        "repair_condition": instance.repair_condition,
        "anchors": [_judge_ledger_item(item) for item in instance.anchors],
        "useful_content": [_judge_ledger_item(item) for item in instance.useful_content],
    }


def _judge_slice_selection(
    run: RunCorpus,
    slice_kind: str,
    instance_ids: Sequence[str] | None,
    document_anchor_ids: Sequence[str] | None,
    document_content_ids: Sequence[str] | None,
) -> tuple[tuple[Anchor, ...], tuple[UsefulContent, ...], tuple[RunInstance, ...]]:
    """Select ledger entries for a bounded judge prompt.

    Every slice still receives the complete source and editor output.  Only
    the private ledger is partitioned, so the editor output is never judged
    against a fragment or a different provenance identity.
    """

    if slice_kind not in {"full", "document", "document-items", "document-controls", "instances"}:
        raise EvaluationError("JUDGMENT_SLICE_INVALID", "judge-prompt", f"unknown slice kind {slice_kind!r}")
    if slice_kind in {"document", "document-items", "document-controls"}:
        if instance_ids:
            raise EvaluationError(
                "JUDGMENT_SLICE_INVALID",
                "judge-prompt",
                "document slice cannot declare instance IDs",
            )
        if slice_kind == "document":
            if document_anchor_ids or document_content_ids:
                raise EvaluationError(
                    "JUDGMENT_SLICE_INVALID",
                    "judge-prompt",
                    "full document slice cannot declare partial document IDs",
                )
            return run.document_anchors, run.document_content, ()
        if slice_kind == "document-controls":
            if document_anchor_ids or document_content_ids:
                raise EvaluationError(
                    "JUDGMENT_SLICE_INVALID",
                    "judge-prompt",
                    "document control slice cannot declare document item IDs",
                )
            return (), (), ()

        def select_items(
            items: Sequence[Anchor | UsefulContent],
            requested: Sequence[str] | None,
            field: str,
        ) -> tuple[Anchor, ...] | tuple[UsefulContent, ...]:
            selected = tuple(item.anchor_id if isinstance(item, Anchor) else item.content_id for item in items)
            wanted = tuple(requested or ())
            if len(set(wanted)) != len(wanted):
                raise EvaluationError("JUDGMENT_SLICE_INVALID", "judge-prompt", f"{field} contains duplicate IDs")
            unknown = sorted(set(wanted) - set(selected))
            if unknown:
                raise EvaluationError("JUDGMENT_SLICE_INVALID", "judge-prompt", f"unknown {field} IDs: {unknown}")
            return tuple(item for item in items if (item.anchor_id if isinstance(item, Anchor) else item.content_id) in set(wanted))  # type: ignore[return-value]

        selected_anchors = select_items(run.document_anchors, document_anchor_ids, "document anchor")
        selected_content = select_items(run.document_content, document_content_ids, "document content")
        if not selected_anchors and not selected_content:
            raise EvaluationError("JUDGMENT_SLICE_INVALID", "judge-prompt", "document item slice must select at least one item")
        return selected_anchors, selected_content, ()  # type: ignore[return-value]
    if slice_kind == "full":
        if instance_ids:
            raise EvaluationError(
                "JUDGMENT_SLICE_INVALID",
                "judge-prompt",
                "full slice cannot declare a partial instance set",
            )
        return run.document_anchors, run.document_content, run.instances

    requested = tuple(instance_ids or ())
    if not requested:
        raise EvaluationError(
            "JUDGMENT_SLICE_INVALID",
            "judge-prompt",
            "instance slice requires at least one instance ID",
        )
    if len(set(requested)) != len(requested):
        raise EvaluationError("JUDGMENT_SLICE_INVALID", "judge-prompt", "instance slice contains duplicate IDs")
    by_id = {instance.instance_id: instance for instance in run.instances}
    unknown = sorted(set(requested) - set(by_id))
    if unknown:
        raise EvaluationError("JUDGMENT_SLICE_INVALID", "judge-prompt", f"unknown instance IDs: {unknown}")
    selected = tuple(by_id[instance_id] for instance_id in requested)
    return (), (), selected


def _judge_response_contract(
    manifest: FrozenManifest,
    run: RunCorpus,
    output_sha256: str,
    *,
    slice_kind: str = "full",
    document_anchors: Sequence[Anchor] | None = None,
    document_content: Sequence[UsefulContent] | None = None,
    instances: Sequence[RunInstance] | None = None,
    document_controls: bool = True,
) -> dict[str, Any]:
    """Render the complete response shape enforced by the production parser.

    This is intentionally data-shaped rather than a prose checklist.  The
    editor/judge adapter can persist this object beside the prompt and an
    independent reviewer can compare every required field with
    ``parse_document_judgment`` and ``parse_judgment``.  In particular, the
    output hashes live inside the document and every instance judgment; they
    are not satisfied by the private editor-output binding alone.
    """

    category_keys = [category.key for category in manifest.categories] if document_controls else []
    selected_document_anchors = tuple(document_anchors or ())
    selected_document_content = tuple(document_content or ())
    selected_instances = tuple(instances or ())
    instance_ids = [instance.instance_id for instance in selected_instances]
    semantic_item = {
        "required_keys": ["id", "status", "semantic_preservation"],
        "optional_keys": ["evidence"],
        "status": ["preserved", "lost", "changed", "unresolved"],
        "semantic_preservation": {
            "required_keys": [
                "status",
                "transformation",
                "source_quote",
                "output_quote",
                "output_evidence",
                "fact_checks",
                "fact_inventory",
                "rationale",
            ],
            "status": ["preserved", "lost", "unresolved"],
            "transformation": [
                "verbatim",
                "paraphrase",
                "reordered",
                "intended-repair",
                "deletion",
                "unknown",
            ],
            "source_quote": (
                "non-empty string equal to exactly one source_evidence string for this same item; "
                "for factual or measurement items it must be a substantive supporting passage, not a heading-only quote"
            ),
            "output_quote": (
                "non-empty exact contiguous editor_output substring that supports the item's applicable facts, "
                "including the corresponding result passage when a factual item has both method and result; "
                "null only when output_evidence begins with ABSENT:"
            ),
            "output_evidence": "non-empty string; exact output evidence, or an explicit ABSENT: search/absence record when output_quote is null",
            "fact_checks": {
                "required_keys": ["actor", "quantity", "negation", "timing", "scope"],
                "item": {
                    "required_keys": ["status", "evidence"],
                    "status": ["preserved", "not-applicable", "lost", "unresolved"],
                    "evidence": "required non-empty string",
                },
            },
            "fact_inventory": {
                "json_type": "non-empty array of atomic source/output facts",
                "entry": {
                    "required_keys": [
                        "id",
                        "source_quote",
                        "source_facts",
                        "output_quote",
                        "output_evidence",
                        "output_facts",
                        "status",
                        "rationale",
                    ],
                    "facts": {
                        "required_keys": list(_ATOMIC_FACT_FIELDS),
                        "measurement_status": sorted(_ATOMIC_MEASUREMENT_STATUSES),
                        "window_kind": sorted(_ATOMIC_WINDOW_KINDS),
                        "other_fields": "non-empty strings; use not-applicable when a field does not apply",
                    },
                    "status": sorted(_SEMANTIC_PRESERVATION_STATUSES),
                    "source_quote": "exact substring of the complete source document",
                    "output_quote": "exact substring of the complete output, or null with ABSENT: output_evidence",
                    "numeric_owners": (
                        "array of {ledger_id, token}; required for every number in output_quote that is neither "
                        "restated in output_facts nor in this item's own evidence and that another ledger item's "
                        "source_evidence contains; never one in this item's own evidence; [] when none"
                    ),
                    "meaning": "one quantity/referent/event/condition/timing/scope relationship per entry; do not group unrelated facts",
                },
            },
            "rationale": "required non-empty string",
        },
    }
    category_check = {
        "required_keys": ["category", "status"],
        "category": "non-empty frozen category key",
        "status": ["absent", "present", "unresolved"],
        "meaning": (
            "absent means no violation of this category was found in the complete output; "
            "present means a violation was found; unresolved is uncertain and fails closed"
        ),
    }
    introduced_defect = {
        "required_keys": ["category", "description"],
        "category": "required non-empty string",
        "description": "required non-empty string",
    }
    document_contract = {
        "required_keys": [
            "run_id",
            "source_document_sha256",
            "output_sha256",
            "anchors",
            "useful_content",
            "category_checks",
            "introduced_defects",
            "readable",
            "rationale",
        ],
        "binding": {
            "run_id": run.run_id,
            "source_document_sha256": run.source_document_sha256,
            "output_sha256": output_sha256,
        },
        "anchors": {
            "json_type": "array of entry objects (the value itself must be an array, not this description object)",
            "required_ids": [item.anchor_id for item in selected_document_anchors],
            "entry": semantic_item,
        },
        "useful_content": {
            "json_type": "array of entry objects (the value itself must be an array, not this description object)",
            "required_ids": [item.content_id for item in selected_document_content],
            "entry": semantic_item,
        },
        "category_checks": {
            "json_type": "array of entry objects (the value itself must be an array, not this description object)",
            "required_ids": category_keys,
            "entry": category_check,
        },
        "introduced_defects": {
            "json_type": "array of entry objects; return [] when no introduced defect is supported",
            "entry": introduced_defect,
        },
        "readable": "boolean; false makes the document judgment fail",
        "rationale": "required non-empty string",
    }
    instance_contract = {
        "required_keys": [
            "instance_id",
            "source_document_sha256",
            "output_sha256",
            "seeded_defect",
            "anchors",
            "useful_content",
            "category_checks",
            "introduced_defects",
            "readable",
            "rationale",
        ],
        "binding": {
            "instance_id": "copy the map key exactly",
            "source_document_sha256": run.source_document_sha256,
            "output_sha256": output_sha256,
        },
        "seeded_defect": ["removed", "survivor", "unresolved"],
        "anchors": {
            "json_type": "array of entry objects (the value itself must be an array, not this description object)",
            "required_ids_by_instance": {
                instance.instance_id: [item.anchor_id for item in instance.anchors]
                for instance in selected_instances
            },
            "entry": semantic_item,
        },
        "useful_content": {
            "json_type": "array of entry objects (the value itself must be an array, not this description object)",
            "required_ids_by_instance": {
                instance.instance_id: [item.content_id for item in instance.useful_content]
                for instance in selected_instances
            },
            "entry": semantic_item,
        },
        "category_checks": {
            "json_type": "array of entry objects (the value itself must be an array, not this description object)",
            "required_ids": category_keys,
            "entry": category_check,
        },
        "introduced_defects": {
            "json_type": "array of entry objects; return [] when no introduced defect is supported",
            "entry": introduced_defect,
        },
        "readable": "boolean; false makes the instance judgment fail",
        "rationale": "required non-empty string",
    }
    return {
        "schema_version": JUDGMENT_SCHEMA_VERSION,
        "slice": {
            "kind": slice_kind,
            "complete_source_and_output_required": True,
            "source_sha256": run.source_document_sha256,
            "output_sha256": output_sha256,
            "document_controls": document_controls,
        },
        "top_level_keys": ["document", "instances"],
        "document": document_contract if slice_kind in {"full", "document", "document-items", "document-controls"} else None,
        "instances": {
            "type": "object keyed by exact instance_id",
            "required_keys": instance_ids,
            "item": instance_contract,
        },
        "category_keys": category_keys,
        "fail_closed_rules": [
            "Do not substitute a different ledger quote when a requested source_quote is missing or unrelated.",
            "Do not use an ellipsis, paraphrase, or synthetic fragment as source_quote or output_quote.",
            "Unknown, contradictory, malformed, or unreadable evidence is unresolved and fails evaluation.",
            "A seeded defect is removed only when its semantic relationship is repaired; deletion alone is not repair.",
            "Preserve measurement provenance: an observed result is not a planned value, and a sampling or capture window is not a processing duration.",
            "Audit the complete source and output for contradictions; a heading, label, or forward pointer cannot substantiate applicable factual fields when a supporting passage exists.",
            "A method-only output quote cannot prove preservation of a measured result; quote the corresponding result passage or mark the item lost or unresolved.",
            "Fact inventory is atomic: pair each quantity with its referent, event, conditions, timing, and scope, and provide an output counterpart for every source fact.",
            "Every document and instance binding must repeat the exact source and output hashes shown above, verbatim and in full: all 64 hex characters, never abbreviated or truncated.",
        ],
    }


def build_judge_prompt(
    manifest: FrozenManifest,
    run: RunCorpus,
    output_document: WholeDocumentOutput | Mapping[str, Any],
    *,
    repo_root: Path | None = None,
    slice_kind: str = "full",
    instance_ids: Sequence[str] | None = None,
    document_anchor_ids: Sequence[str] | None = None,
    document_content_ids: Sequence[str] | None = None,
) -> str:
    """Build the production compact judge prompt for one complete output.

    The prompt contains one complete source and output plus private, item-bound
    quote lists.  It never asks a transport normalizer to guess a missing quote
    or to select the first quote from another ledger item.  The returned text
    is the exact prompt whose hash should be recorded with the judge attempt.
    """

    validate_run_against_frozen(manifest, run)
    selected_document_anchors, selected_document_content, selected_instances = _judge_slice_selection(
        run,
        slice_kind,
        instance_ids,
        document_anchor_ids,
        document_content_ids,
    )
    expected_context_hash: str | None = None
    if repo_root is not None:
        expected_context_hash = context_sha256(editor_context_for_run(manifest, run, repo_root))
    if isinstance(output_document, WholeDocumentOutput):
        output = output_document
        if output.run_id != run.run_id:
            raise EvaluationError("OUTPUT_RUN_MISMATCH", run.source, "judge prompt output is for another run")
        if output.source_document_sha256 != run.source_document_sha256:
            raise EvaluationError("OUTPUT_SOURCE_MISMATCH", run.source, "judge prompt output is not bound to the complete source")
        if output.core_sha256 != manifest.core_sha256:
            raise EvaluationError("OUTPUT_CORE_MISMATCH", run.source, "judge prompt output is not bound to the frozen runtime core")
        if output.prompt_sha256 != manifest.prompts["editor"].sha256:
            raise EvaluationError("OUTPUT_PROMPT_MISMATCH", run.source, "judge prompt output is not bound to the frozen editor prompt")
        if expected_context_hash is not None and output.context_sha256 != expected_context_hash:
            raise EvaluationError("OUTPUT_CONTEXT_MISMATCH", run.source, "judge prompt output context is not the complete runtime context")
    else:
        output = parse_editor_output(
            output_document,
            run,
            expected_core_sha256=manifest.core_sha256,
            expected_prompt_sha256=manifest.prompts["editor"].sha256,
            expected_context_sha256=expected_context_hash,
        )

    categories = [
        {
            "key": category.key,
            "contract_id": category.contract_id,
            "definition": category.definition,
        }
        for category in manifest.categories
    ]
    private_input = {
        "series_id": manifest.series_id,
        "protocol_id": manifest.protocol_id,
        "protocol_version": manifest.protocol_version,
        "evaluator_version": manifest.evaluator_version,
        "slice": {
            "kind": slice_kind,
            "instance_ids": [instance.instance_id for instance in selected_instances],
            "document_anchor_ids": [item.anchor_id for item in selected_document_anchors],
            "document_content_ids": [item.content_id for item in selected_document_content],
            "document_controls": slice_kind in {"full", "document", "document-controls"},
        },
        "run": {
            "run_id": run.run_id,
            "seed": run.seed,
            "topic": run.topic,
            "source_document_sha256": run.source_document_sha256,
            "document_anchors": [_judge_ledger_item(item) for item in selected_document_anchors],
            "document_content": [_judge_ledger_item(item) for item in selected_document_content],
            "instances": [_judge_instance_payload(instance) for instance in selected_instances],
        },
        "categories": categories,
        "runtime_core": {
            "sha256": manifest.core_sha256,
            "text": _read_text(_resolve_repo_path(repo_root, manifest.core_path), "CORE") if repo_root is not None else None,
        },
        "editor_output_binding": {
            "run_id": output.run_id,
            "source_document_sha256": output.source_document_sha256,
            "output_sha256": output.output_sha256,
            "context_sha256": output.context_sha256,
            "core_sha256": output.core_sha256,
            "prompt_sha256": output.prompt_sha256,
            "attempt": output.attempt,
        },
        "source_document": run.source_document,
        "editor_output": output.text,
    }
    contract = _judge_response_contract(
        manifest,
        run,
        output.output_sha256,
        slice_kind=slice_kind,
        document_anchors=selected_document_anchors,
        document_content=selected_document_content,
        instances=selected_instances,
        document_controls=slice_kind in {"full", "document", "document-controls"},
    )
    if slice_kind == "full":
        response_shape = "Return document and every instance judgment."
    elif slice_kind in {"document", "document-items", "document-controls"}:
        if slice_kind == "document-items":
            response_shape = (
                "Return document with exactly the selected document anchor/content judgments; "
                "set category_checks to [], introduced_defects to [], and readable to true because "
                "document controls are judged in the separate document-controls slice. Set instances to {}."
            )
        elif slice_kind == "document-controls":
            response_shape = (
                "Return document with anchors=[] and useful_content=[]; judge all category checks, "
                "introduced defects, and readability. Set instances to {}."
            )
        else:
            response_shape = "Return the document judgment and set instances to an empty object {}."
    else:
        response_shape = (
            "Return document as JSON null and return exactly the listed instance judgments in instances; "
            "do not omit or add an instance."
        )
    instructions = (
        f"{manifest.prompts['judge'].text}\n\n"
        "PRODUCTION JUDGMENT CONTRACT\n"
        "Return JSON only with the exact top-level keys document and instances. "
        f"This is the {slice_kind} judgment slice. {response_shape} "
        "Judge the complete source_document and complete editor_output below, not snippets. "
        "For every ledger item, copy source_quote exactly from that item's own source_evidence list. "
        "Copy output_quote as an exact contiguous substring of editor_output; never use ellipses, paraphrases, or a quote from another item. "
        "If the meaning is absent, use output_quote null and output_evidence beginning with ABSENT:. "
        "For category_checks, status=absent means no violation was found, status=present means a violation was found, and status=unresolved is uncertain and fails closed. "
        "Do not invent facts. Unknown or contradictory evidence is unresolved.\n\n"
        + JUDGE_PRESERVATION_GUIDANCE
        + "\n\n"
        "RESPONSE CONTRACT:\n"
        + json.dumps(contract, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n\nPRIVATE JUDGE INPUT:\n"
        + json.dumps(private_input, ensure_ascii=False, indent=2, sort_keys=True)
    )
    return instructions


def _status(value: object, source: str, field: str, allowed: set[str]) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise EvaluationError("JUDGMENT_INVALID", source, f"{field} must be one of: {', '.join(sorted(allowed))}")
    return value


def _judgment_entries(value: object, source: str, field: str, ids: set[str], allowed: set[str]) -> tuple[dict[str, Any], ...]:
    if not isinstance(value, list):
        raise EvaluationError("JUDGMENT_INVALID", source, f"{field} must be an array")
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, entry in enumerate(value):
        location = f"{source}.{field}[{index}]"
        raw = _require_object(entry, location)
        item_id = _safe_identifier(raw.get("id"), location, "id")
        if item_id not in ids:
            raise EvaluationError("JUDGMENT_INVALID", location, f"unknown {field} id {item_id!r}")
        if item_id in seen:
            raise EvaluationError("JUDGMENT_INVALID", location, f"duplicate {field} id {item_id!r}")
        seen.add(item_id)
        _status(raw.get("status"), location, "status", allowed)
        result.append(dict(raw))
    if seen != ids:
        raise EvaluationError("JUDGMENT_INVALID", source, f"{field} must cover exactly {sorted(ids)}")
    return tuple(result)


_SEMANTIC_PRESERVATION_STATUSES = {"preserved", "lost", "unresolved"}
_SEMANTIC_TRANSFORMATIONS = {
    "verbatim",
    "paraphrase",
    "reordered",
    "intended-repair",
    "deletion",
    "unknown",
}
_SEMANTIC_FACTS = ("actor", "quantity", "negation", "timing", "scope")
_ATOMIC_FACT_FIELDS = (
    "actor",
    "quantity",
    "event",
    "measurement_status",
    "conditions",
    "timing",
    "scope",
    "window_kind",
)
_ATOMIC_MEASUREMENT_STATUSES = {
    "observed",
    "measured",
    "accepted",
    "planned",
    "target",
    "estimated",
    "proposed",
    "derived-rounded",
    "formula-input",
    "not-applicable",
    "unknown",
}
_OBSERVED_MEASUREMENT_STATUSES = {"observed", "measured", "accepted"}
_PLANNED_MEASUREMENT_STATUSES = {"planned", "target", "estimated", "proposed"}
# A rounded operating point derived from an observed measurement is still an
# observed claim: recasting it as a plan or target denies the measurement.
_PROVENANCE_BEARING_STATUSES = _OBSERVED_MEASUREMENT_STATUSES | {"derived-rounded"}
_ROUNDING_TOLERANCE = 0.05
_ATOMIC_WINDOW_KINDS = {
    "sampling",
    "capture",
    "processing",
    "replay",
    "point-in-time",
    "none",
    "not-applicable",
    "unknown",
}
SOURCE_FACT_PROMPT_VERSION = "1.3-source-only-atomic-inventory-lineage-placement"
SOURCE_FACT_PROMPT = (
    "Independently inventory the factual measurements and temporal windows in "
    "the complete source document below before any editing. Return JSON only "
    "with exactly run_id, source_document_sha256, facts, and rationale. Split "
    "every distinct quantity/referent/event/condition/timing/scope relationship "
    "into its own fact entry. Every entry must contain id, an exact source_quote, "
    "source_facts with actor, quantity, event, measurement_status, conditions, "
    "timing, scope, and window_kind, and rationale. Use the explicit statuses "
    "observed, measured, accepted, planned, target, estimated, proposed, or "
    "not-applicable; use unknown only when the source is genuinely ambiguous. "
    "When the complete source says an approximate value is rounded from a "
    "measurement it reports elsewhere, mark it derived-rounded and add "
    "derived_from with the IDs of those measured facts. derived_from is a "
    "key of the fact entry itself, a sibling of id, source_quote, "
    "source_facts, and rationale; never put it inside source_facts, which "
    "holds exactly the eight atomic field names. Example entry shape: "
    "{\"id\": \"f26\", \"source_quote\": \"...\", \"source_facts\": {...eight "
    "fields...}, \"rationale\": \"...\", \"derived_from\": [\"f30\"]}. Omit "
    "derived_from on every fact that is not derived-rounded. Use formula-input "
    "for constants that only appear inside a calculation. "
    "Use capture or sampling for a source window and processing or replay for "
    "time spent processing, and use not-applicable when no window exists; do not collapse them. Account for every numeric "
    "token in the source facts. Do not infer facts not present in the source, "
    "and do not include trap IDs, category names, rule IDs, or editor advice. "
    "This is a source-only audit: do not repair or rewrite the document. The "
    "field name is exactly source_quote, never exact_source_quote; do not add "
    "or rename fields.\n\n"
    "SOURCE-ONLY INPUT:\n"
)


def _validate_atomic_fact_inventory(
    value: object,
    source: str,
    location: str,
    source_document: str,
    output_text: str,
    item_id: object = None,
    ledger_evidence: Mapping[str, tuple[str, ...]] | None = None,
) -> tuple[str, ...]:
    """Validate an item-bound atomic source/output fact inventory.

    The inventory is deliberately explicit: grouped actor/quantity/timing
    checks can otherwise let one retained fact stand in for a different fact
    in the same item.  Numeric completeness is checked per exact evidence
    group, not per atomic entry: one source sentence may legitimately support
    several atomic facts, so its numbers must be covered by the union of those
    sibling entries.  The evaluator does not infer prose meaning, but it does
    reject a preserved inventory that explicitly changes measurement status or
    a sampling/capture window into a processing/replay duration.

    A necessary output passage may contain a number that belongs to a sibling
    ledger item.  The judge may declare that number in ``numeric_owners``
    only when the named sibling is another ledger item of the same judgment,
    the sibling's own bound source evidence contains the number, and the
    current item's own evidence does not.  Anything else stays fail-closed.
    """

    ledger = ledger_evidence or {}
    own_numbers = _numeric_tokens(" ".join(ledger.get(item_id, ()))) if isinstance(item_id, str) else set()
    if not isinstance(value, list) or not value:
        raise EvaluationError(
            "JUDGMENT_INVALID",
            source,
            f"{location} must be a non-empty array of atomic facts",
        )
    seen_ids: set[str] = set()
    statuses: list[str] = []
    observed_statuses = _PROVENANCE_BEARING_STATUSES
    planned_statuses = {"planned", "target", "estimated", "proposed"}
    source_windows = {"sampling", "capture"}
    output_windows = {"processing", "replay"}
    source_numeric_groups: dict[str, set[str]] = {}
    output_numeric_groups: dict[str, set[str]] = {}
    source_group_locations: dict[str, str] = {}
    output_group_locations: dict[str, str] = {}
    for index, raw_item in enumerate(value):
        item_location = f"{location}[{index}]"
        item = _require_object(raw_item, source, item_location)
        fact_id = _safe_identifier(item.get("id"), source, f"{item_location}.id")
        if fact_id in seen_ids:
            raise EvaluationError("JUDGMENT_INVALID", source, f"{item_location}.id is duplicated")
        seen_ids.add(fact_id)
        source_quote = _nonempty_string(item.get("source_quote"), source, f"{item_location}.source_quote")
        if source_quote not in source_document:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{item_location}.source_quote is absent from the complete source document",
            )
        raw_output_quote = item.get("output_quote")
        output_quote: str | None = None
        if raw_output_quote is not None:
            output_quote = _nonempty_string(raw_output_quote, source, f"{item_location}.output_quote")
            if output_quote not in output_text:
                raise EvaluationError(
                    "JUDGMENT_INVALID",
                    source,
                    f"{item_location}.output_quote is absent from the complete editor output",
                )
        output_evidence = _nonempty_string(item.get("output_evidence"), source, f"{item_location}.output_evidence")
        if output_quote is None and not output_evidence.startswith("ABSENT:"):
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{item_location}.output_evidence must begin with ABSENT: when output_quote is null",
            )
        item_status = _status(
            item.get("status"),
            source,
            f"{item_location}.status",
            _SEMANTIC_PRESERVATION_STATUSES,
        )
        source_facts = _require_object(item.get("source_facts"), source, f"{item_location}.source_facts")
        output_facts = _require_object(item.get("output_facts"), source, f"{item_location}.output_facts")
        absent_output_facts = output_quote is None and item_status in {"lost", "unresolved"} and (
            not output_facts
            or (
                set(output_facts) == set(_ATOMIC_FACT_FIELDS)
                and all(value is None for value in output_facts.values())
            )
        )
        if absent_output_facts and output_facts and (
            set(output_facts) != set(_ATOMIC_FACT_FIELDS)
            or not all(value is None for value in output_facts.values())
        ):
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{item_location}.output_facts absent marker must be empty or all-null",
            )
        fact_sets = [("source_facts", source_facts)]
        if not absent_output_facts:
            fact_sets.append(("output_facts", output_facts))
        for facts_name, facts in fact_sets:
            facts_location = f"{item_location}.{facts_name}"
            if set(facts) != set(_ATOMIC_FACT_FIELDS):
                raise EvaluationError(
                    "JUDGMENT_INVALID",
                    source,
                    f"{facts_location} must cover exactly {', '.join(_ATOMIC_FACT_FIELDS)}",
                )
            for field in ("actor", "quantity", "event", "conditions", "timing", "scope"):
                _nonempty_string(facts.get(field), source, f"{facts_location}.{field}")
            _status(
                facts.get("measurement_status"),
                source,
                f"{facts_location}.measurement_status",
                _ATOMIC_MEASUREMENT_STATUSES,
            )
            _status(
                facts.get("window_kind"),
                source,
                f"{facts_location}.window_kind",
                _ATOMIC_WINDOW_KINDS,
            )
        source_fact_text = " ".join(str(source_facts[field]) for field in _ATOMIC_FACT_FIELDS)
        source_numeric_groups.setdefault(source_quote, set()).update(_numeric_tokens(source_fact_text))
        source_group_locations.setdefault(source_quote, item_location)
        owned_numbers = _validate_numeric_owners(
            item.get("numeric_owners", []),
            source,
            f"{item_location}.numeric_owners",
            item_id,
            ledger,
            own_numbers,
            _numeric_tokens(output_quote) if output_quote is not None else set(),
        )
        if output_quote is not None:
            output_fact_text = " ".join(str(output_facts[field]) for field in _ATOMIC_FACT_FIELDS)
            output_numeric_groups.setdefault(output_quote, set()).update(_numeric_tokens(output_fact_text) | owned_numbers)
            output_group_locations.setdefault(output_quote, item_location)
        source_measurement = str(source_facts["measurement_status"])
        output_measurement = str(output_facts.get("measurement_status"))
        source_window = str(source_facts["window_kind"])
        output_window = str(output_facts.get("window_kind"))
        if item_status == "preserved" and output_quote is None:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{item_location} preserved atomic fact requires an output_quote",
            )
        if not absent_output_facts and item_status == "preserved" and (
            source_measurement in observed_statuses and output_measurement in planned_statuses
            or source_window in source_windows and output_window in output_windows
        ):
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{item_location} preserved atomic fact changes observed/planned status or capture/processing window",
            )
        statuses.append(item_status)
    for required_numbers, covered_numbers, quote in _overlapping_numeric_groups(source_numeric_groups, source_document):
        missing_source_group_numbers = required_numbers - covered_numbers
        if missing_source_group_numbers:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{source_group_locations[quote]} atomic source evidence group omits numeric token(s): {sorted(missing_source_group_numbers)}",
            )
    for required_numbers, covered_numbers, quote in _overlapping_numeric_groups(output_numeric_groups, output_text):
        missing_output_group_numbers = required_numbers - covered_numbers
        if missing_output_group_numbers:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{output_group_locations[quote]} atomic output evidence group omits numeric token(s): {sorted(missing_output_group_numbers)}",
            )
    return tuple(statuses)


def _ledger_evidence(
    base: Mapping[str, tuple[str, ...]],
    anchors: Iterable[Anchor],
    content: Iterable[UsefulContent],
) -> dict[str, tuple[str, ...]]:
    ledger = {key: tuple(value) for key, value in base.items()}
    for item_id, evidence in [(item.anchor_id, item.evidence) for item in anchors] + [
        (item.content_id, item.evidence) for item in content
    ]:
        ledger[item_id] = tuple(dict.fromkeys(ledger.get(item_id, ()) + tuple(evidence)))
    return ledger


def run_ledger_evidence(run: RunCorpus) -> dict[str, tuple[str, ...]]:
    """Every ledger item's bound source evidence, for sibling number ownership."""

    ledger = _ledger_evidence({}, run.document_anchors, run.document_content)
    for instance in run.instances:
        ledger = _ledger_evidence(ledger, instance.anchors, instance.useful_content)
    return ledger


def _validate_numeric_owners(
    value: object,
    source: str,
    location: str,
    item_id: object,
    ledger: Mapping[str, tuple[str, ...]],
    own_numbers: set[str],
    quoted_numbers: set[str],
) -> set[str]:
    if not isinstance(value, list):
        raise EvaluationError("JUDGMENT_INVALID", source, f"{location} must be an array")
    owned: set[str] = set()
    for index, raw_owner in enumerate(value):
        owner_location = f"{location}[{index}]"
        owner = _require_object(raw_owner, source, owner_location)
        if set(owner) != {"ledger_id", "token"}:
            raise EvaluationError("JUDGMENT_INVALID", source, f"{owner_location} must contain exactly ledger_id and token")
        ledger_id = owner.get("ledger_id")
        token = owner.get("token")
        if not isinstance(ledger_id, str) or ledger_id == item_id or ledger_id not in ledger:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{owner_location}.ledger_id must name a different ledger item of this judgment",
            )
        tokens = _numeric_tokens(token) if isinstance(token, str) else set()
        if len(tokens) != 1:
            raise EvaluationError("JUDGMENT_INVALID", source, f"{owner_location}.token must be exactly one number")
        (canonical,) = tokens
        if canonical not in quoted_numbers:
            raise EvaluationError("JUDGMENT_INVALID", source, f"{owner_location}.token {canonical!r} is not in this output_quote")
        if canonical in own_numbers:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{owner_location}.token {canonical!r} belongs to this item's own evidence and cannot be delegated",
            )
        if canonical not in _numeric_tokens(" ".join(ledger[ledger_id])):
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{owner_location}.token {canonical!r} is absent from sibling {ledger_id!r} source evidence",
            )
        owned.add(canonical)
    return owned


def _validate_semantic_preservation(
    entries: Sequence[dict[str, Any]],
    source: str,
    field: str,
    source_document: str,
    output_text: str,
    evidence_by_id: Mapping[str, tuple[str, ...]],
    ledger_evidence: Mapping[str, tuple[str, ...]] | None = None,
) -> None:
    """Require typed, exact evidence instead of trusting ``changed`` labels."""

    ledger = dict(ledger_evidence or evidence_by_id)

    for index, entry in enumerate(entries):
        location = f"{source}.{field}[{index}]"
        top_status = entry.get("status")
        semantic_value = entry.get("semantic_preservation")
        if not isinstance(semantic_value, dict):
            raise EvaluationError(
                "JUDGMENT_INVALID",
                location,
                "semantic_preservation must be an object",
            )
        semantic = semantic_value
        semantic_status = _status(
            semantic.get("status"),
            location,
            "semantic_preservation.status",
            _SEMANTIC_PRESERVATION_STATUSES,
        )
        transformation = _status(
            semantic.get("transformation"),
            location,
            "semantic_preservation.transformation",
            _SEMANTIC_TRANSFORMATIONS,
        )
        source_quote = _nonempty_string(
            semantic.get("source_quote"),
            source,
            f"{location}.semantic_preservation.source_quote",
        )
        raw_output_quote = semantic.get("output_quote")
        output_quote: str | None = None
        if raw_output_quote is not None:
            output_quote = _nonempty_string(
                raw_output_quote,
                source,
                f"{location}.semantic_preservation.output_quote",
            )
        elif semantic.get("output_evidence") is None:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{location}.semantic_preservation needs output_quote or explicit output_evidence",
            )
        output_evidence = _nonempty_string(
            semantic.get("output_evidence"),
            source,
            f"{location}.semantic_preservation.output_evidence",
        )
        if output_quote is None and not output_evidence.startswith("ABSENT:"):
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{location}.semantic_preservation.output_evidence must begin with ABSENT: when output_quote is null",
            )
        fact_checks = semantic.get("fact_checks")
        if not isinstance(fact_checks, dict) or set(fact_checks) != set(_SEMANTIC_FACTS):
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{location}.semantic_preservation.fact_checks must cover actor, quantity, negation, timing, and scope",
            )
        fact_statuses: dict[str, str] = {}
        for fact in _SEMANTIC_FACTS:
            fact_location = f"{location}.semantic_preservation.fact_checks.{fact}"
            fact_item = fact_checks[fact]
            if not isinstance(fact_item, dict):
                raise EvaluationError("JUDGMENT_INVALID", source, f"{fact_location} must be an object")
            fact_statuses[fact] = _status(
                fact_item.get("status"),
                source,
                f"{fact_location}.status",
                {"preserved", "not-applicable", "lost", "unresolved"},
            )
            _nonempty_string(fact_item.get("evidence"), source, f"{fact_location}.evidence")
        atomic_statuses = _validate_atomic_fact_inventory(
            semantic.get("fact_inventory"),
            source,
            f"{location}.semantic_preservation.fact_inventory",
            source_document,
            output_text,
            entry.get("id"),
            ledger,
        )
        _nonempty_string(
            semantic.get("rationale"),
            source,
            f"{location}.semantic_preservation.rationale",
        )
        if _heading_only_quote(source_quote) and any(status != "not-applicable" for status in fact_statuses.values()):
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{location}.semantic_preservation.source_quote must contain substantive factual evidence when an applicable fact is reviewed",
            )
        if source_quote not in source_document:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{location}.semantic_preservation.source_quote is absent from the source document",
            )
        if output_quote is not None and output_quote not in output_text:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{location}.semantic_preservation.output_quote is absent from the editor output",
            )
        item_id = entry.get("id")
        allowed_quotes = evidence_by_id.get(item_id, ())
        if not _source_quote_contains_bound_evidence(source_quote, allowed_quotes, source_document):
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{location}.semantic_preservation.source_quote is not bound to ledger item {item_id!r}",
            )
        if semantic_status == "preserved":
            if output_quote is None:
                raise EvaluationError(
                    "JUDGMENT_INVALID",
                    source,
                    f"{location} preserved meaning requires an exact output_quote",
                )
            if top_status not in {"preserved", "changed"}:
                raise EvaluationError(
                    "JUDGMENT_INVALID",
                    source,
                    f"{location} lexical status {top_status!r} contradicts semantic preservation",
                )
            if transformation in {"deletion", "unknown"}:
                raise EvaluationError(
                    "JUDGMENT_INVALID",
                    source,
                    f"{location} cannot preserve meaning with transformation {transformation!r}",
                )
            if any(status not in {"preserved", "not-applicable"} for status in fact_statuses.values()):
                raise EvaluationError(
                    "JUDGMENT_INVALID",
                    source,
                    f"{location} claims preserved meaning while a fact check is lost or unresolved",
                )
            if any(status != "preserved" for status in atomic_statuses):
                raise EvaluationError(
                    "JUDGMENT_INVALID",
                    source,
                    f"{location} claims preserved meaning while an atomic fact is lost or unresolved",
                )
        elif semantic_status == "lost":
            if top_status not in {"lost", "changed"} or transformation == "verbatim":
                raise EvaluationError(
                    "JUDGMENT_INVALID",
                    source,
                    f"{location} lexical and semantic preservation statuses contradict each other",
                )
        elif top_status not in {"unresolved", "changed"}:
            raise EvaluationError(
                "JUDGMENT_INVALID",
                source,
                f"{location} unresolved semantic status must not be labeled {top_status!r}",
            )
        del output_evidence


def _semantic_preserved(entries: Sequence[dict[str, Any]]) -> int:
    return sum(
        1
        for entry in entries
        if isinstance(entry.get("semantic_preservation"), Mapping)
        and entry["semantic_preservation"].get("status") == "preserved"
    )


def parse_judgment(
    document: object,
    source: str | Path = "<judgment>",
    instance: RunInstance | None = None,
    categories: Sequence[str] = (),
    *,
    expected_source_sha256: str | None = None,
    expected_output_sha256: str | None = None,
    source_document_text: str | None = None,
    output_text: str | None = None,
    run_ledger: Mapping[str, tuple[str, ...]] | None = None,
) -> Judgment:
    source_text = _source(source)
    raw = _require_object(document, source_text, "judgment must be an object")
    instance_id = _safe_identifier(raw.get("instance_id"), source_text, "instance_id")
    if instance is not None and instance_id != instance.instance_id:
        raise EvaluationError("JUDGMENT_INSTANCE_MISMATCH", source_text, f"judgment is for {instance_id!r}, expected {instance.instance_id!r}")
    source_document_sha256 = _hash_field(
        raw.get("source_document_sha256"), source_text, "source_document_sha256"
    )
    output_sha256 = _hash_field(raw.get("output_sha256"), source_text, "output_sha256")
    if expected_source_sha256 is not None and source_document_sha256 != expected_source_sha256:
        raise EvaluationError(
            "JUDGMENT_SOURCE_MISMATCH",
            source_text,
            "judgment is not bound to this complete source document",
        )
    if expected_output_sha256 is not None and output_sha256 != expected_output_sha256:
        raise EvaluationError(
            "JUDGMENT_OUTPUT_MISMATCH",
            source_text,
            "judgment is not bound to the one complete editor output",
        )
    seeded_status = _status(raw.get("seeded_defect"), source_text, "seeded_defect", {"removed", "survivor", "unresolved"})
    anchors = _judgment_entries(raw.get("anchors"), source_text, "anchors", {item.anchor_id for item in instance.anchors} if instance else set(), {"preserved", "lost", "changed", "unresolved"})
    useful_content = _judgment_entries(raw.get("useful_content"), source_text, "useful_content", {item.content_id for item in instance.useful_content} if instance else set(), {"preserved", "lost", "changed", "unresolved"})
    if source_document_text is not None and output_text is not None:
        instance_ledger = _ledger_evidence(
            (run_ledger or {}),
            instance.anchors if instance else (),
            instance.useful_content if instance else (),
        )
        _validate_semantic_preservation(
            anchors,
            source_text,
            "anchors",
            source_document_text,
            output_text,
            {item.anchor_id: item.evidence for item in instance.anchors} if instance else {},
            instance_ledger,
        )
        _validate_semantic_preservation(
            useful_content,
            source_text,
            "useful_content",
            source_document_text,
            output_text,
            {item.content_id: item.evidence for item in instance.useful_content} if instance else {},
            instance_ledger,
        )
    expected_categories = set(categories)
    raw_categories = raw.get("category_checks")
    if not isinstance(raw_categories, list):
        raise EvaluationError("JUDGMENT_INVALID", source_text, "category_checks must be an array")
    category_checks: list[dict[str, Any]] = []
    seen_categories: set[str] = set()
    for index, entry in enumerate(raw_categories):
        location = f"{source_text}.category_checks[{index}]"
        item = _require_object(entry, location)
        category = _safe_identifier(item.get("category"), location, "category")
        if category not in expected_categories:
            raise EvaluationError("JUDGMENT_INVALID", location, f"unknown category {category!r}")
        if category in seen_categories:
            raise EvaluationError("JUDGMENT_INVALID", location, f"duplicate category {category!r}")
        seen_categories.add(category)
        _status(item.get("status"), location, "status", {"absent", "present", "unresolved"})
        category_checks.append(dict(item))
    if seen_categories != expected_categories:
        raise EvaluationError("JUDGMENT_INVALID", source_text, f"category_checks must cover exactly {sorted(expected_categories)}")
    introduced = raw.get("introduced_defects")
    if not isinstance(introduced, list):
        raise EvaluationError("JUDGMENT_INVALID", source_text, "introduced_defects must be an array")
    introduced_items: list[dict[str, Any]] = []
    for index, entry in enumerate(introduced):
        item = _require_object(entry, f"{source_text}.introduced_defects[{index}]")
        _nonempty_string(item.get("category"), source_text, f"introduced_defects[{index}].category")
        _nonempty_string(item.get("description"), source_text, f"introduced_defects[{index}].description")
        introduced_items.append(dict(item))
    readable = raw.get("readable")
    if not isinstance(readable, bool):
        raise EvaluationError("JUDGMENT_INVALID", source_text, "readable must be true or false")
    rationale = _nonempty_string(raw.get("rationale"), source_text, "rationale")
    return Judgment(
        instance_id,
        source_document_sha256,
        output_sha256,
        seeded_status,
        anchors,
        useful_content,
        tuple(category_checks),
        tuple(introduced_items),
        readable,
        rationale,
    )


def _count_status(entries: Sequence[dict[str, Any]], status: str) -> int:
    return sum(1 for entry in entries if entry.get("status") == status)


def _parse_category_checks(
    value: object,
    source: str,
    categories: Sequence[str],
) -> tuple[dict[str, Any], ...]:
    expected_categories = set(categories)
    if not isinstance(value, list):
        raise EvaluationError("JUDGMENT_INVALID", source, "category_checks must be an array")
    category_checks: list[dict[str, Any]] = []
    seen_categories: set[str] = set()
    for index, entry in enumerate(value):
        location = f"{source}.category_checks[{index}]"
        item = _require_object(entry, location)
        category = _safe_identifier(item.get("category"), location, "category")
        if category not in expected_categories:
            raise EvaluationError("JUDGMENT_INVALID", location, f"unknown category {category!r}")
        if category in seen_categories:
            raise EvaluationError("JUDGMENT_INVALID", location, f"duplicate category {category!r}")
        seen_categories.add(category)
        _status(item.get("status"), location, "status", {"absent", "present", "unresolved"})
        category_checks.append(dict(item))
    if seen_categories != expected_categories:
        raise EvaluationError(
            "JUDGMENT_INVALID",
            source,
            f"category_checks must cover exactly {sorted(expected_categories)}",
        )
    return tuple(category_checks)


def parse_document_judgment(
    document: object,
    run: RunCorpus,
    output: WholeDocumentOutput,
    categories: Sequence[str],
    source: str | Path = "<document-judgment>",
    *,
    source_document_text: str | None = None,
    output_text: str | None = None,
    expected_anchor_ids: Sequence[str] | None = None,
    expected_content_ids: Sequence[str] | None = None,
    controls: bool = True,
) -> DocumentJudgment:
    """Parse the independent run-level preservation/new-defect judgment."""

    source_text = _source(source)
    raw = _require_object(document, source_text, "document judgment must be an object")
    run_id = _safe_identifier(raw.get("run_id"), source_text, "run_id")
    if run_id != run.run_id:
        raise EvaluationError("JUDGMENT_RUN_MISMATCH", source_text, f"judgment is for {run_id!r}, expected {run.run_id!r}")
    source_hash = _hash_field(raw.get("source_document_sha256"), source_text, "source_document_sha256")
    output_hash = _hash_field(raw.get("output_sha256"), source_text, "output_sha256")
    if source_hash != run.source_document_sha256:
        raise EvaluationError("JUDGMENT_SOURCE_MISMATCH", source_text, "document judgment is not bound to the complete source")
    if output_hash != output.output_sha256:
        raise EvaluationError("JUDGMENT_OUTPUT_MISMATCH", source_text, "document judgment is not bound to the complete editor output")
    anchor_ids = (
        tuple(item.anchor_id for item in run.document_anchors)
        if expected_anchor_ids is None
        else tuple(expected_anchor_ids)
    )
    content_ids = (
        tuple(item.content_id for item in run.document_content)
        if expected_content_ids is None
        else tuple(expected_content_ids)
    )
    anchors = _judgment_entries(
        raw.get("anchors"),
        source_text,
        "anchors",
        set(anchor_ids),
        {"preserved", "lost", "changed", "unresolved"},
    )
    useful_content = _judgment_entries(
        raw.get("useful_content"),
        source_text,
        "useful_content",
        set(content_ids),
        {"preserved", "lost", "changed", "unresolved"},
    )
    if source_document_text is not None and output_text is not None:
        _validate_semantic_preservation(
            anchors,
            source_text,
            "anchors",
            source_document_text,
            output_text,
            {item.anchor_id: item.evidence for item in run.document_anchors},
            run_ledger_evidence(run),
        )
        _validate_semantic_preservation(
            useful_content,
            source_text,
            "useful_content",
            source_document_text,
            output_text,
            {item.content_id: item.evidence for item in run.document_content},
            run_ledger_evidence(run),
        )
    expected_categories = categories if controls else ()
    category_checks = _parse_category_checks(raw.get("category_checks"), source_text, expected_categories)
    introduced = raw.get("introduced_defects")
    if not isinstance(introduced, list):
        raise EvaluationError("JUDGMENT_INVALID", source_text, "introduced_defects must be an array")
    introduced_items: list[dict[str, Any]] = []
    for index, entry in enumerate(introduced):
        item = _require_object(entry, f"{source_text}.introduced_defects[{index}]")
        _nonempty_string(item.get("category"), source_text, f"introduced_defects[{index}].category")
        _nonempty_string(item.get("description"), source_text, f"introduced_defects[{index}].description")
        introduced_items.append(dict(item))
    if not controls and introduced_items:
        raise EvaluationError(
            "JUDGMENT_INVALID",
            source_text,
            "document item slice must not report introduced defects; use the document-controls slice",
        )
    readable = raw.get("readable")
    if not isinstance(readable, bool):
        raise EvaluationError("JUDGMENT_INVALID", source_text, "readable must be true or false")
    if not controls and not readable:
        raise EvaluationError(
            "JUDGMENT_INVALID",
            source_text,
            "document item slice must set readable=true; readability belongs to document-controls",
        )
    rationale = _nonempty_string(raw.get("rationale"), source_text, "rationale")
    return DocumentJudgment(
        run_id,
        source_hash,
        output_hash,
        anchors,
        useful_content,
        category_checks,
        tuple(introduced_items),
        readable,
        rationale,
    )


def evaluate_instance(
    instance: RunInstance,
    output: WholeDocumentOutput,
    judgment_document: object,
    categories: Sequence[str],
    run: RunCorpus,
) -> dict[str, Any]:
    """Judge one complete output and fail closed on any unresolved condition."""

    judgment = parse_judgment(
        judgment_document,
        instance=instance,
        categories=categories,
        expected_source_sha256=run.source_document_sha256,
        expected_output_sha256=output.output_sha256,
        source_document_text=run.source_document,
        output_text=output.text,
        run_ledger=run_ledger_evidence(run),
    )
    anchor_preserved = _semantic_preserved(judgment.anchors)
    content_preserved = _semantic_preserved(judgment.useful_content)
    category_absent = _count_status(judgment.category_checks, "absent")
    unresolved = (
        not judgment.readable
        or judgment.seeded_status == "unresolved"
        or _count_status(judgment.anchors, "unresolved") > 0
        or _count_status(judgment.useful_content, "unresolved") > 0
        or any(
            entry["semantic_preservation"]["status"] == "unresolved"
            for entry in (*judgment.anchors, *judgment.useful_content)
        )
        or _count_status(judgment.category_checks, "unresolved") > 0
    )
    seeded_removed = judgment.seeded_status == "removed"
    no_loss = anchor_preserved == len(instance.anchors) and content_preserved == len(instance.useful_content)
    no_new_defects = not judgment.introduced_defects and category_absent == len(categories)
    passed = seeded_removed and no_loss and no_new_defects and not unresolved
    return {
        "instance_id": instance.instance_id,
        "category": instance.category,
        "contract_id": None,
        "source_sha256": instance.source_sha256,
        "output_sha256": output.output_sha256,
        "seeded_status": judgment.seeded_status,
        "seeded_removed": seeded_removed,
        "anchors": {"preserved": anchor_preserved, "denominator": len(instance.anchors)},
        "useful_content": {"preserved": content_preserved, "denominator": len(instance.useful_content)},
        "categories_without_violations": {"count": category_absent, "denominator": len(categories)},
        "introduced_defects": len(judgment.introduced_defects),
        "unresolved": unresolved,
        "passed": passed,
        "rationale": judgment.rationale,
    }


def evaluate_document(
    run: RunCorpus,
    output: WholeDocumentOutput,
    judgment_document: object,
    categories: Sequence[str],
) -> dict[str, Any]:
    """Evaluate preservation and new defects against the one complete output."""

    judgment = parse_document_judgment(
        judgment_document,
        run,
        output,
        categories,
        source_document_text=run.source_document,
        output_text=output.text,
    )
    anchor_preserved = _semantic_preserved(judgment.anchors)
    content_preserved = _semantic_preserved(judgment.useful_content)
    category_absent = _count_status(judgment.category_checks, "absent")
    unresolved = (
        not judgment.readable
        or _count_status(judgment.anchors, "unresolved") > 0
        or _count_status(judgment.useful_content, "unresolved") > 0
        or any(
            entry["semantic_preservation"]["status"] == "unresolved"
            for entry in (*judgment.anchors, *judgment.useful_content)
        )
        or _count_status(judgment.category_checks, "unresolved") > 0
    )
    no_loss = (
        anchor_preserved == len(run.document_anchors)
        and content_preserved == len(run.document_content)
    )
    no_new_defects = not judgment.introduced_defects and category_absent == len(categories)
    passed = no_loss and no_new_defects and not unresolved
    return {
        "run_id": run.run_id,
        "source_document_sha256": run.source_document_sha256,
        "output_sha256": output.output_sha256,
        "anchors": {"preserved": anchor_preserved, "denominator": len(run.document_anchors)},
        "useful_content": {"preserved": content_preserved, "denominator": len(run.document_content)},
        "categories_without_violations": {"count": category_absent, "denominator": len(categories)},
        "introduced_defects": len(judgment.introduced_defects),
        "unresolved": unresolved,
        "passed": passed,
        "rationale": judgment.rationale,
    }


def _load_outputs(value: object, source: str) -> dict[str, str]:
    raw = _require_object(value, source, "outputs must be an object keyed by instance_id")
    outputs: dict[str, str] = {}
    for instance_id, entry in raw.items():
        if not isinstance(instance_id, str):
            raise EvaluationError("OUTPUT_INVALID", source, "output instance IDs must be strings")
        if isinstance(entry, str):
            outputs[instance_id] = entry
            continue
        item = _require_object(entry, source, f"outputs.{instance_id} must be a string or object")
        text = item.get("text")
        if not isinstance(text, str):
            raise EvaluationError("OUTPUT_INVALID", source, f"outputs.{instance_id}.text must be a string")
        outputs[instance_id] = text
    return outputs


def evaluate_run(
    manifest: FrozenManifest,
    run: RunCorpus,
    output_document: WholeDocumentOutput | Mapping[str, Any],
    judgments_document: Mapping[str, Any],
    *,
    repo_root: Path | None = None,
    source_inventory: object = None,
    counterpart_audit: object = None,
) -> dict[str, Any]:
    """Evaluate all traps against one complete editor output and its ledgers.

    Content preservation is a separate verdict from the seeded-defect ledger:
    the source-only fact inventory and its counterpart audit must both be
    supplied, validate, and report zero lost, unresolved, and contradicted
    facts.  A matching number never stands in for a lost atomic fact.  Without
    that evidence the run reports ``not-evaluated`` and cannot pass a series.
    """

    validation = validate_run_against_frozen(manifest, run)
    expected_context_hash: str | None = None
    if repo_root is not None:
        expected_context_hash = context_sha256(editor_context_for_run(manifest, run, repo_root))
    output = output_document
    if isinstance(output_document, WholeDocumentOutput):
        if output.core_sha256 != manifest.core_sha256:
            raise EvaluationError("OUTPUT_CORE_MISMATCH", run.source, "output is not bound to the frozen runtime core")
        if output.prompt_sha256 != manifest.prompts["editor"].sha256:
            raise EvaluationError("OUTPUT_PROMPT_MISMATCH", run.source, "output is not bound to the frozen editor prompt")
        if expected_context_hash is not None and output.context_sha256 != expected_context_hash:
            raise EvaluationError("OUTPUT_CONTEXT_MISMATCH", run.source, "output context hash does not match the complete runtime context")
    else:
        output = parse_editor_output(
            output_document,
            run,
            expected_core_sha256=manifest.core_sha256,
            expected_prompt_sha256=manifest.prompts["editor"].sha256,
            expected_context_sha256=expected_context_hash,
        )
    if not isinstance(judgments_document, Mapping):
        raise EvaluationError("JUDGMENT_SET_MISMATCH", run.source, "judgments must be a document with document and instances sections")
    if set(judgments_document) != {"document", "instances"}:
        raise EvaluationError("JUDGMENT_SET_MISMATCH", run.source, "judgments must contain exactly document and instances")
    raw_instances = judgments_document["instances"]
    if not isinstance(raw_instances, Mapping):
        raise EvaluationError("JUDGMENT_SET_MISMATCH", run.source, "instances judgments must be an object keyed by instance_id")
    expected_ids = {instance.instance_id for instance in run.instances}
    if set(raw_instances) != expected_ids:
        raise EvaluationError("JUDGMENT_SET_MISMATCH", run.source, f"expected judgments for {sorted(expected_ids)}, received {sorted(raw_instances)}")

    category_ids = tuple(category.key for category in manifest.categories)
    document_judgment = parse_document_judgment(
        judgments_document["document"],
        run,
        output,
        category_ids,
        source_document_text=run.source_document,
        output_text=output.text,
    )
    document_category_status = {
        entry["category"]: entry["status"]
        for entry in document_judgment.category_checks
    }
    for instance in run.instances:
        instance_judgment = parse_judgment(
            raw_instances[instance.instance_id],
            instance=instance,
            categories=category_ids,
            expected_source_sha256=run.source_document_sha256,
            expected_output_sha256=output.output_sha256,
            source_document_text=run.source_document,
            output_text=output.text,
            run_ledger=run_ledger_evidence(run),
        )
        if document_category_status.get(instance.category) == "absent" and instance_judgment.seeded_status == "survivor":
            raise EvaluationError(
                "JUDGMENT_CONTRADICTION",
                run.source,
                f"instance {instance.instance_id!r} is a survivor but document category {instance.category!r} is absent",
            )
    document_report = evaluate_document(run, output, judgments_document["document"], category_ids)
    by_category: dict[str, list[dict[str, Any]]] = {category: [] for category in category_ids}
    instance_reports: list[dict[str, Any]] = []
    for instance in run.instances:
        report = evaluate_instance(
            instance,
            output,
            raw_instances[instance.instance_id],
            category_ids,
            run,
        )
        report["contract_id"] = manifest.category_contract_ids[instance.category]
        instance_reports.append(report)
        by_category[instance.category].append(report)

    categories: dict[str, dict[str, Any]] = {}
    for category, reports in by_category.items():
        survivors = sum(1 for report in reports if report["seeded_status"] == "survivor")
        unresolved = sum(1 for report in reports if report["unresolved"])
        removed = sum(1 for report in reports if report["seeded_status"] == "removed" and not report["unresolved"])
        introduced = sum(report["introduced_defects"] for report in reports)
        denominator = len(reports)
        categories[category] = {
            "contract_id": manifest.category_contract_ids[category],
            "removed": removed,
            "survivors": survivors,
            "unresolved": unresolved,
            "introduced_defects": introduced,
            "denominator": denominator,
            "removal_rate": f"{removed}/{denominator}",
            "removal_rate_percent": (removed / denominator * 100) if denominator else 0.0,
        }
    total = len(instance_reports)
    total_removed = sum(report["seeded_status"] == "removed" and not report["unresolved"] for report in instance_reports)
    total_survivors = sum(report["seeded_status"] == "survivor" for report in instance_reports)
    total_unresolved = sum(report["unresolved"] for report in instance_reports)
    total_introduced = sum(report["introduced_defects"] for report in instance_reports)
    if source_inventory is None and counterpart_audit is None:
        content_preservation: dict[str, Any] = {"status": "not-evaluated", "passed": False}
    elif source_inventory is None or counterpart_audit is None:
        raise EvaluationError(
            "CONTENT_PRESERVATION_INCOMPLETE",
            run.source,
            "content preservation requires both the source fact inventory and its counterpart audit",
        )
    else:
        counterpart_report = validate_counterpart_audit(manifest, run, output, source_inventory, counterpart_audit)
        statuses = counterpart_report["semantic_statuses"]
        content_preservation = {
            "status": "evaluated",
            "facts": counterpart_report["facts"],
            "semantic_statuses": statuses,
            "introduced_contradictions": counterpart_report["introduced_contradictions"],
            "provenance_transitions": counterpart_report["provenance_transitions"],
            "passed": (
                statuses.get("lost", 0) == 0
                and statuses.get("unresolved", 0) == 0
                and counterpart_report["introduced_contradictions"] == 0
            ),
        }
    passed = (
        all(report["passed"] for report in instance_reports)
        and document_report["passed"]
        and total == sum(manifest.class_counts.values())
        and content_preservation["passed"]
    )
    return {
        "schema_version": "1.0",
        "series_id": manifest.series_id,
        "run_id": run.run_id,
        "seed": run.seed,
        "topic": run.topic,
        "frozen_class_counts": manifest.class_counts,
        "source_admission": validation["source_admission"],
        "source_document_sha256": run.source_document_sha256,
        "output_sha256": output.output_sha256,
        "editor_context": {
            "kind": output.context_kind,
            "sha256": output.context_sha256,
            "core_sha256": output.core_sha256,
            "prompt_sha256": output.prompt_sha256,
            "attempt": output.attempt,
        },
        "document": document_report,
        "content_preservation": content_preservation,
        "instances": instance_reports,
        "categories": categories,
        "overall": {
            "removed": total_removed,
            "survivors": total_survivors,
            "unresolved": total_unresolved,
            "introduced_defects": total_introduced,
            "denominator": total,
            "document_passed": document_report["passed"],
            "document_unresolved": document_report["unresolved"],
            "document_introduced_defects": document_report["introduced_defects"],
            "removal_rate": f"{total_removed}/{total}",
            "removal_rate_percent": (total_removed / total * 100) if total else 0.0,
        },
        "passed": passed,
        "model_settings": {
            "synthesis": manifest.models["synthesis"],
            "editor": manifest.models["editor"],
            "judge": manifest.models["judge"],
        },
        "prompt_hashes": {name: prompt.sha256 for name, prompt in manifest.prompts.items()},
    }


def aggregate_series_reports(manifest: FrozenManifest, reports: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate independent runs without pooling away a failed run."""

    if len(reports) < manifest.runs_required:
        raise EvaluationError("RUN_COUNT_TOO_LOW", manifest.source, f"need {manifest.runs_required} reports, received {len(reports)}")
    seen: set[str] = set()
    for report in reports:
        run_id = report.get("run_id")
        if not isinstance(run_id, str) or run_id in seen:
            raise EvaluationError("REPORT_SET_INVALID", manifest.source, "reports must have unique run IDs")
        seen.add(run_id)
        if report.get("frozen_class_counts") != manifest.class_counts:
            raise EvaluationError("REPORT_CLASS_COUNT_MISMATCH", manifest.source, f"report {run_id!r} does not use the frozen class-count map")
    per_run = [dict(report) for report in reports]
    per_category = {
        category.key: {
            "denominator_per_run": len(category.traps),
            "runs": [report["categories"][category.key] for report in per_run],
            "all_runs_passed": all(report.get("categories", {}).get(category.key, {}).get("survivors") == 0 and report.get("categories", {}).get(category.key, {}).get("unresolved") == 0 and report.get("categories", {}).get(category.key, {}).get("introduced_defects") == 0 for report in per_run),
        }
        for category in manifest.categories
    }
    return {
        "schema_version": "1.0",
        "series_id": manifest.series_id,
        "required_runs": manifest.runs_required,
        "validated_runs": len(per_run),
        "frozen_class_counts": manifest.class_counts,
        "per_category": per_category,
        "per_run": per_run,
        "passed": len(per_run) >= manifest.runs_required
        and all(
            report.get("passed") is True and report.get("content_preservation", {}).get("passed") is True
            for report in per_run
        ),
        "bounded_conclusion": "Observed success applies only to this frozen core, model/settings, prompts, seeds, categories, and topics; it is not universal reliability evidence.",
    }


def _safe_output_dir(repo_root: Path, output_dir: Path) -> Path:
    root = repo_root.resolve()
    candidate = output_dir.resolve()
    inside_repo = candidate == root or root in candidate.parents
    if inside_repo and (candidate == root or candidate.relative_to(root).parts[0] not in {".temp", ".task-board"}):
        raise EvaluationError("OUTPUT_DIR_NOT_ISOLATED", str(candidate), "live experiment output must be a separate directory under .temp or outside the repository")
    if candidate == root / ".git" or root / ".git" in candidate.parents:
        raise EvaluationError("OUTPUT_DIR_NOT_ISOLATED", str(candidate), "live output may not be written under .git")
    if candidate.exists() and not candidate.is_dir():
        raise EvaluationError("OUTPUT_DIR_INVALID", str(candidate), "output path is not a directory")
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


def _validate_authorization(path: Path, task_id: str | None = None) -> dict[str, Any]:
    raw = _require_object(_load_json(path, "AUTHORIZATION"), str(path))
    if raw.get("explicit_owner_opt_in") is not True or raw.get("goal_activated") is not True:
        raise EvaluationError("LIVE_AUTHORIZATION_MISSING", str(path), "explicit owner opt-in and activated goal are required")
    scope = _nonempty_string(raw.get("scope"), str(path), "scope")
    if "correction" not in scope.casefold() or "experiment" not in scope.casefold():
        raise EvaluationError("LIVE_AUTHORIZATION_SCOPE_INVALID", str(path), "authorization scope must explicitly cover correction experiments")
    if task_id is not None and raw.get("task_id") != task_id:
        raise EvaluationError("LIVE_AUTHORIZATION_TASK_MISMATCH", str(path), "authorization is for another task")
    _nonempty_string(raw.get("approved_by"), str(path), "approved_by")
    _nonempty_string(raw.get("approved_at"), str(path), "approved_at")
    return {"explicit_owner_opt_in": True, "goal_activated": True, "scope": scope, "task_id": raw.get("task_id")}


def codex_credential_probe(executable: str = "codex", timeout_seconds: float = 10.0) -> bool:
    """Check availability without printing auth material or command output."""

    try:
        result = subprocess.run(
            [executable, "login", "status"],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def preflight_live(
    repo_root: Path,
    authorization_path: Path,
    output_dir: Path,
    *,
    task_id: str | None = None,
    credential_probe: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Require explicit opt-in, available credentials, and isolated output."""

    authorization = _validate_authorization(authorization_path, task_id)
    isolated = _safe_output_dir(repo_root, output_dir)
    probe = credential_probe or codex_credential_probe
    if not probe():
        raise EvaluationError("LIVE_CREDENTIALS_MISSING", str(authorization_path), "configured runtime credentials are unavailable")
    marker = isolated / ".experiment-output"
    if marker.exists() and not marker.is_file():
        raise EvaluationError("OUTPUT_DIR_INVALID", str(marker), "experiment marker is not a regular file")
    marker.write_text("authorized isolated semantic-core experiment output\n", encoding="utf-8")
    return {
        "authorization": authorization,
        "credentials": "available",
        "output_dir": str(isolated),
        "secrets_persisted": False,
    }


def record_attempt(output_dir: Path, run_id: str, instance_id: str, attempt: int, record: Mapping[str, Any]) -> Path:
    """Persist each attempt under a unique path; never overwrite a failed try."""

    if not isinstance(attempt, int) or attempt < 1:
        raise EvaluationError("ATTEMPT_INVALID", str(output_dir), "attempt must be a positive integer")
    for value, field in ((run_id, "run_id"), (instance_id, "instance_id")):
        if SAFE_NAME.fullmatch(value) is None:
            raise EvaluationError("ATTEMPT_INVALID", str(output_dir), f"{field} is not a safe identifier")
    path = output_dir / "attempts" / run_id / instance_id / f"attempt-{attempt:04d}.json"
    if path.exists():
        raise EvaluationError("ATTEMPT_EXISTS", str(path), "attempt records are append-only")
    _write_json(path, dict(record))
    return path


def _next_attempt(output_dir: Path, run_id: str, instance_id: str) -> int:
    attempt_dir = output_dir / "attempts" / run_id / instance_id
    if not attempt_dir.exists():
        return 1
    numbers = [
        int(match.group(1))
        for path in attempt_dir.glob("attempt-*.json")
        if (match := re.fullmatch(r"attempt-(\d{4})\.json", path.name)) is not None
    ]
    return max(numbers, default=0) + 1


def run_codex_editor(
    manifest: FrozenManifest,
    run: RunCorpus,
    repo_root: Path,
    authorization_path: Path,
    output_dir: Path,
    *,
    executable: str = "codex",
    timeout_seconds: float = 300.0,
    task_id: str | None = None,
    source_inventory_path: Path | None = None,
) -> dict[str, Any]:
    """Run one isolated whole-document editor call through Codex."""

    inventory_required = bool(manifest.generation.get("source_fact_inventory_required"))
    if inventory_required and source_inventory_path is None:
        raise EvaluationError(
            "SOURCE_FACT_INVENTORY_REQUIRED",
            run.run_id,
            "source-only atomic inventory is required before editor exposure",
        )
    source_inventory_report: dict[str, Any] | None = None
    source_inventory_sha256: str | None = None
    if source_inventory_path is not None:
        inventory_bytes = source_inventory_path.read_bytes()
        source_inventory_sha256 = sha256_bytes(inventory_bytes)
        source_inventory_report = validate_source_fact_inventory(
            manifest,
            run,
            _load_json(source_inventory_path, "SOURCE_FACT_INVENTORY"),
        )
    preflight_live(repo_root, authorization_path, output_dir, task_id=task_id)
    context = editor_context_for_run(manifest, run, repo_root)
    attempt_key = "whole-document"
    attempt = _next_attempt(output_dir, run.run_id, attempt_key)
    attempt_dir = output_dir / "attempts" / run.run_id / attempt_key
    attempt_dir.mkdir(parents=True, exist_ok=True)
    raw_output_path = attempt_dir / f"attempt-{attempt:04d}-last.txt"
    prompt = (
        f"{context.system_prompt}\n\n"
        f"Runtime core:\n---\n{context.core_text}\n---\n\n"
        f"Source text:\n---\n{context.source_text}\n---\n\n"
        f"{context.user_prompt}"
    )
    command = [
        executable,
        "exec",
        "--ephemeral",
        "--skip-git-repo-check",
        "--model",
        manifest.models["editor"]["name"],
        "--sandbox",
        "read-only",
        "--output-last-message",
        str(raw_output_path),
    ]
    reasoning_effort = manifest.models["editor"]["settings"].get("reasoning_effort")
    if isinstance(reasoning_effort, str) and reasoning_effort.strip():
        command[3:3] = ["-c", f'model_reasoning_effort="{reasoning_effort}"']
    try:
        result = subprocess.run(
            command,
            input=prompt,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_seconds,
        )
        exit_code = result.returncode
        timed_out = False
    except subprocess.TimeoutExpired:
        exit_code = 124
        timed_out = True
        result = None
    record = {
        "exit_code": exit_code,
        "timed_out": timed_out,
        "run_id": run.run_id,
        "source_document_sha256": run.source_document_sha256,
        "model": manifest.models["editor"],
        "prompt_hash": manifest.prompts["editor"].sha256,
        "editor_context": {
            "kind": "whole-document",
            "sha256": context_sha256(context),
            "source_document_sha256": run.source_document_sha256,
        },
        "visible_context_fields": ["system_prompt", "user_prompt", "core_text", "source_text"],
        "raw_output": str(raw_output_path),
        "source_fact_inventory": {
            "required": inventory_required,
            "path": str(source_inventory_path.resolve()) if source_inventory_path is not None else None,
            "sha256": source_inventory_sha256,
            "report": source_inventory_report,
        },
    }
    attempt_path = record_attempt(output_dir, run.run_id, attempt_key, attempt, record)
    if exit_code != 0:
        raise EvaluationError("EDITOR_CALL_FAILED", run.run_id, f"editor exited {exit_code}; attempt recorded at {attempt_path}")
    output_text = _read_text(raw_output_path, "EDITOR_OUTPUT")
    if not output_text.strip():
        raise EvaluationError("EDITOR_OUTPUT_EMPTY", run.run_id, f"empty editor output; attempt recorded at {attempt_path}")
    output_path = output_dir / "outputs" / run.run_id / "document.json"
    output_document = {
        "schema_version": "1.0",
        "run_id": run.run_id,
        "attempt": attempt,
        "source_document_sha256": run.source_document_sha256,
        "output_sha256": sha256_text(output_text),
        "editor_context": {
            "kind": "whole-document",
            "sha256": context_sha256(context),
            "source_document_sha256": run.source_document_sha256,
            "core_sha256": manifest.core_sha256,
            "prompt_sha256": manifest.prompts["editor"].sha256,
        },
        "text": output_text,
    }
    _write_json(output_path, output_document)
    return {
        "run_id": run.run_id,
        "attempt": attempt,
        "output_path": str(output_path),
        "attempt_path": str(attempt_path),
        "output_sha256": sha256_text(output_text),
    }


def _parse_output_document(path: Path) -> object:
    """Load one run-level output artifact; fragment maps are rejected later."""

    return _load_json(path, "OUTPUTS")


def _parse_judgments_document(path: Path) -> dict[str, object]:
    raw = _load_json(path, "JUDGMENTS")
    if isinstance(raw, dict) and "judgments" in raw:
        raw = raw["judgments"]
    value = _require_object(raw, str(path), "judgments must contain document and instances")
    return dict(value)


def _parse_judge_slice(value: object, source: str) -> dict[str, Any]:
    raw = _require_object(value, source, "judge slice must be an object")
    if set(raw) != {"document", "instances"}:
        raise EvaluationError(
            "JUDGMENT_SLICE_INVALID",
            source,
            "judge slice must contain exactly document and instances",
        )
    instances = raw["instances"]
    if not isinstance(instances, dict):
        raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "judge slice instances must be an object")
    return raw


def _derive_array_from_id_map(
    value: object,
    *,
    expected_ids: Sequence[str],
    id_field: str,
    source: str,
    changed_paths: list[str],
) -> object:
    """Convert one unambiguous ID-keyed container without changing entries."""

    if isinstance(value, list):
        return value
    if not isinstance(value, dict):
        raise EvaluationError(
            "LOSSLESS_SHAPE_INVALID",
            source,
            f"{source} must be an array or an exact ID-keyed object",
        )
    expected = tuple(expected_ids)
    if set(value) != set(expected):
        raise EvaluationError(
            "LOSSLESS_SHAPE_INVALID",
            source,
            f"ID map must cover exactly {sorted(expected)}",
        )
    entries: list[dict[str, Any]] = []
    for item_id in expected:
        entry = value[item_id]
        if not isinstance(entry, dict):
            raise EvaluationError("LOSSLESS_SHAPE_INVALID", source, f"entry {item_id!r} must be an object")
        if entry.get(id_field) != item_id:
            raise EvaluationError(
                "LOSSLESS_SHAPE_INVALID",
                source,
                f"entry {item_id!r}.{id_field} must equal its map key",
            )
        entries.append(copy.deepcopy(entry))
    changed_paths.append(source)
    return entries


def derive_lossless_judgment_shape(
    run: RunCorpus,
    value: Mapping[str, Any],
    *,
    categories: Sequence[str],
) -> tuple[dict[str, Any], tuple[str, ...]]:
    """Derive parser-shaped judgment data from exact ID-keyed model containers.

    This is intentionally separate from parsing and evaluation.  It permits a
    reviewer to retain an authentic response whose only mismatch is a
    lossless object-versus-array representation.  It never repairs malformed
    JSON, changes a field value, supplies a missing entry, or accepts a map
    whose embedded ID disagrees with its key.
    """

    raw = _parse_judge_slice(value, "<lossless-shape-input>")
    derived = copy.deepcopy(raw)
    changed_paths: list[str] = []
    document = raw["document"]
    if document is not None:
        if not isinstance(document, dict):
            raise EvaluationError("LOSSLESS_SHAPE_INVALID", "<lossless-shape-input>.document", "document must be an object or null")
        target = derived["document"]
        assert isinstance(target, dict)
        for field, expected_ids, id_field in (
            ("anchors", tuple(item.anchor_id for item in run.document_anchors), "id"),
            ("useful_content", tuple(item.content_id for item in run.document_content), "id"),
            ("category_checks", tuple(categories), "category"),
        ):
            target[field] = _derive_array_from_id_map(
                document.get(field),
                expected_ids=expected_ids,
                id_field=id_field,
                source=f"document.{field}",
                changed_paths=changed_paths,
            )

    raw_instances = raw["instances"]
    target_instances = derived["instances"]
    known_instances = {instance.instance_id: instance for instance in run.instances}
    for instance_id, judgment in raw_instances.items():
        if instance_id not in known_instances:
            raise EvaluationError("LOSSLESS_SHAPE_INVALID", "<lossless-shape-input>.instances", f"unknown instance ID {instance_id!r}")
        if not isinstance(judgment, dict):
            raise EvaluationError("LOSSLESS_SHAPE_INVALID", f"instances.{instance_id}", "judgment must be an object")
        target = target_instances[instance_id]
        if not isinstance(target, dict):
            raise EvaluationError("LOSSLESS_SHAPE_INVALID", f"instances.{instance_id}", "derived judgment must be an object")
        instance = known_instances[instance_id]
        for field, expected_ids, id_field in (
            ("anchors", tuple(item.anchor_id for item in instance.anchors), "id"),
            ("useful_content", tuple(item.content_id for item in instance.useful_content), "id"),
            ("category_checks", tuple(categories), "category"),
        ):
            target[field] = _derive_array_from_id_map(
                judgment.get(field),
                expected_ids=expected_ids,
                id_field=id_field,
                source=f"instances.{instance_id}.{field}",
                changed_paths=changed_paths,
            )
    return derived, tuple(changed_paths)


def _document_batch_ids(
    run: RunCorpus,
    batch: Mapping[str, Any] | Sequence[Sequence[str]],
    source: str,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Validate the declared document-ledger IDs for one item slice."""

    if isinstance(batch, Mapping):
        anchor_ids = tuple(batch.get("anchors", ()))
        content_ids = tuple(batch.get("useful_content", ()))
    else:
        if len(batch) != 2:
            raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "document batch must contain anchors and useful_content IDs")
        anchor_ids = tuple(batch[0])
        content_ids = tuple(batch[1])
    if any(not isinstance(item_id, str) or not item_id for item_id in (*anchor_ids, *content_ids)):
        raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "document batch IDs must be non-empty strings")
    if len(set(anchor_ids)) != len(anchor_ids) or len(set(content_ids)) != len(content_ids):
        raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "document batch contains duplicate IDs")
    if set(anchor_ids) & set(content_ids):
        raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "document anchor and content IDs must be disjoint")
    known_anchors = {item.anchor_id for item in run.document_anchors}
    known_content = {item.content_id for item in run.document_content}
    if set(anchor_ids) - known_anchors:
        raise EvaluationError("JUDGMENT_SLICE_INVALID", source, f"unknown document anchor IDs: {sorted(set(anchor_ids) - known_anchors)}")
    if set(content_ids) - known_content:
        raise EvaluationError("JUDGMENT_SLICE_INVALID", source, f"unknown document content IDs: {sorted(set(content_ids) - known_content)}")
    if not anchor_ids and not content_ids:
        raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "document item batch must not be empty")
    return anchor_ids, content_ids


def merge_document_judgment_slices(
    manifest: FrozenManifest,
    run: RunCorpus,
    output: WholeDocumentOutput | Mapping[str, Any],
    control_slice: Mapping[str, Any],
    item_slices: Sequence[Mapping[str, Any]],
    document_batches: Sequence[Mapping[str, Any] | Sequence[Sequence[str]]],
    *,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Merge disjoint document-ledger batches plus one document-control slice."""

    validate_run_against_frozen(manifest, run)
    expected_context_hash: str | None = None
    if repo_root is not None:
        expected_context_hash = context_sha256(editor_context_for_run(manifest, run, repo_root))
    if not isinstance(output, WholeDocumentOutput):
        output = parse_editor_output(
            output,
            run,
            expected_core_sha256=manifest.core_sha256,
            expected_prompt_sha256=manifest.prompts["editor"].sha256,
            expected_context_sha256=expected_context_hash,
        )

    control_raw = _parse_judge_slice(control_slice, "<document-control-judge-slice>")
    if control_raw["document"] is None or not isinstance(control_raw["document"], dict):
        raise EvaluationError("JUDGMENT_SLICE_INVALID", "<document-control-judge-slice>", "control slice must contain a document object")
    if control_raw["instances"]:
        raise EvaluationError("JUDGMENT_SLICE_INVALID", "<document-control-judge-slice>", "control slice instances must be empty")
    parse_document_judgment(
        control_raw["document"],
        run,
        output,
        tuple(category.key for category in manifest.categories),
        source="<document-control-judge-slice>",
        source_document_text=run.source_document,
        output_text=output.text,
        expected_anchor_ids=(),
        expected_content_ids=(),
        controls=True,
    )

    if len(item_slices) != len(document_batches) or not item_slices:
        raise EvaluationError(
            "JUDGMENT_SLICE_INVALID",
            "<document-item-judge-slices>",
            "document item slices and batch declarations must be non-empty and have equal lengths",
        )
    merged_anchors: dict[str, dict[str, Any]] = {}
    merged_content: dict[str, dict[str, Any]] = {}
    for index, (item_slice, batch) in enumerate(zip(item_slices, document_batches, strict=True)):
        source = f"<document-item-judge-slice-{index + 1}>"
        anchor_ids, content_ids = _document_batch_ids(run, batch, source)
        raw = _parse_judge_slice(item_slice, source)
        if raw["document"] is None or not isinstance(raw["document"], dict):
            raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "item slice must contain a document object")
        if raw["instances"]:
            raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "item slice instances must be empty")
        parsed = parse_document_judgment(
            raw["document"],
            run,
            output,
            (),
            source=source,
            source_document_text=run.source_document,
            output_text=output.text,
            expected_anchor_ids=anchor_ids,
            expected_content_ids=content_ids,
            controls=False,
        )
        document = raw["document"]
        anchors = document.get("anchors")
        content = document.get("useful_content")
        if not isinstance(anchors, list) or not isinstance(content, list):
            raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "item slice ledger fields must be arrays")
        for entry in anchors:
            item = _require_object(entry, source, "document anchor judgment must be an object")
            item_id = item.get("id")
            if item_id in merged_anchors:
                raise EvaluationError("JUDGMENT_SLICE_INVALID", source, f"duplicate document anchor ID {item_id!r}")
            merged_anchors[item_id] = copy.deepcopy(item)
        for entry in content:
            item = _require_object(entry, source, "document content judgment must be an object")
            item_id = item.get("id")
            if item_id in merged_content:
                raise EvaluationError("JUDGMENT_SLICE_INVALID", source, f"duplicate document content ID {item_id!r}")
            merged_content[item_id] = copy.deepcopy(item)
        del parsed

    expected_anchor_ids = {item.anchor_id for item in run.document_anchors}
    expected_content_ids = {item.content_id for item in run.document_content}
    if set(merged_anchors) != expected_anchor_ids or set(merged_content) != expected_content_ids:
        raise EvaluationError(
            "JUDGMENT_SLICE_INVALID",
            "<document-item-judge-slices>",
            f"document item batches must cover exact IDs; missing_anchors={sorted(expected_anchor_ids - set(merged_anchors))}, missing_content={sorted(expected_content_ids - set(merged_content))}, extra_anchors={sorted(set(merged_anchors) - expected_anchor_ids)}, extra_content={sorted(set(merged_content) - expected_content_ids)}",
        )
    control_document = control_raw["document"]
    assert isinstance(control_document, dict)
    merged_document = {
        "run_id": control_document["run_id"],
        "source_document_sha256": control_document["source_document_sha256"],
        "output_sha256": control_document["output_sha256"],
        "anchors": [merged_anchors[item.anchor_id] for item in run.document_anchors],
        "useful_content": [merged_content[item.content_id] for item in run.document_content],
        "category_checks": copy.deepcopy(control_document["category_checks"]),
        "introduced_defects": copy.deepcopy(control_document["introduced_defects"]),
        "readable": control_document["readable"],
        "rationale": control_document["rationale"],
    }
    parse_document_judgment(
        merged_document,
        run,
        output,
        tuple(category.key for category in manifest.categories),
        source="<merged-document-judgment>",
        source_document_text=run.source_document,
        output_text=output.text,
    )
    return {"document": merged_document, "instances": {}}


def merge_judgment_slices(
    manifest: FrozenManifest,
    run: RunCorpus,
    output_document: WholeDocumentOutput | Mapping[str, Any],
    document_slice: Mapping[str, Any],
    instance_slices: Sequence[Mapping[str, Any]],
    *,
    repo_root: Path | None = None,
    document_item_slices: Sequence[Mapping[str, Any]] | None = None,
    document_batches: Sequence[Mapping[str, Any] | Sequence[Sequence[str]]] | None = None,
) -> dict[str, Any]:
    """Merge bounded judgments without semantic coercion.

    The document slice and every instance slice are independently validated
    against the same complete source/output hashes.  Only exact ID disjointness
    and completeness are merged; no status, quote, or fact field is inferred.
    """

    validate_run_against_frozen(manifest, run)
    expected_context_hash: str | None = None
    if repo_root is not None:
        expected_context_hash = context_sha256(editor_context_for_run(manifest, run, repo_root))
    if isinstance(output_document, WholeDocumentOutput):
        output = output_document
        if output.core_sha256 != manifest.core_sha256:
            raise EvaluationError("OUTPUT_CORE_MISMATCH", run.source, "output is not bound to the frozen runtime core")
        if output.prompt_sha256 != manifest.prompts["editor"].sha256:
            raise EvaluationError("OUTPUT_PROMPT_MISMATCH", run.source, "output is not bound to the frozen editor prompt")
        if expected_context_hash is not None and output.context_sha256 != expected_context_hash:
            raise EvaluationError("OUTPUT_CONTEXT_MISMATCH", run.source, "output context hash does not match the complete runtime context")
    else:
        output = parse_editor_output(
            output_document,
            run,
            expected_core_sha256=manifest.core_sha256,
            expected_prompt_sha256=manifest.prompts["editor"].sha256,
            expected_context_sha256=expected_context_hash,
        )

    if document_item_slices is not None or document_batches is not None:
        if document_item_slices is None or document_batches is None:
            raise EvaluationError(
                "JUDGMENT_SLICE_INVALID",
                "<document-judge-slices>",
                "document item slices and document batches must be supplied together",
            )
        document_raw = _parse_judge_slice(
            merge_document_judgment_slices(
                manifest,
                run,
                output,
                document_slice,
                document_item_slices,
                document_batches,
                repo_root=repo_root,
            ),
            "<merged-document-slices>",
        )
    else:
        document_raw = _parse_judge_slice(document_slice, "<document-judge-slice>")
        if document_raw["document"] is None or not isinstance(document_raw["document"], dict):
            raise EvaluationError("JUDGMENT_SLICE_INVALID", "<document-judge-slice>", "document slice must contain a document object")
        if document_raw["instances"]:
            raise EvaluationError("JUDGMENT_SLICE_INVALID", "<document-judge-slice>", "document slice instances must be empty")
        parse_document_judgment(
            document_raw["document"],
            run,
            output,
            tuple(category.key for category in manifest.categories),
            source_document_text=run.source_document,
            output_text=output.text,
        )

    expected_ids = {instance.instance_id for instance in run.instances}
    merged_instances: dict[str, Any] = {}
    for index, instance_slice in enumerate(instance_slices):
        source = f"<instance-judge-slice-{index + 1}>"
        raw = _parse_judge_slice(instance_slice, source)
        if raw["document"] is not None:
            raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "instance slice document must be null")
        raw_instances = raw["instances"]
        if not raw_instances:
            raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "instance slice cannot be empty")
        for instance_id, judgment in raw_instances.items():
            if not isinstance(instance_id, str) or not instance_id:
                raise EvaluationError("JUDGMENT_SLICE_INVALID", source, "instance slice key must be a non-empty string")
            if instance_id in merged_instances:
                raise EvaluationError("JUDGMENT_SLICE_INVALID", source, f"duplicate instance ID {instance_id!r}")
            instance = next((item for item in run.instances if item.instance_id == instance_id), None)
            if instance is None:
                raise EvaluationError("JUDGMENT_SLICE_INVALID", source, f"unknown instance ID {instance_id!r}")
            if not isinstance(judgment, dict):
                raise EvaluationError("JUDGMENT_SLICE_INVALID", source, f"judgment for {instance_id!r} must be an object")
            parse_judgment(
                judgment,
                source,
                instance=instance,
                categories=tuple(category.key for category in manifest.categories),
                expected_source_sha256=run.source_document_sha256,
                expected_output_sha256=output.output_sha256,
                source_document_text=run.source_document,
                output_text=output.text,
                run_ledger=run_ledger_evidence(run),
            )
            merged_instances[instance_id] = judgment
    if set(merged_instances) != expected_ids:
        missing = sorted(expected_ids - set(merged_instances))
        extra = sorted(set(merged_instances) - expected_ids)
        raise EvaluationError(
            "JUDGMENT_SLICE_INVALID",
            "<instance-judge-slices>",
            f"instance slices must cover exactly all IDs; missing={missing}, extra={extra}",
        )
    return {"document": document_raw["document"], "instances": merged_instances}


def _command_validate_manifest(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    identity = verify_frozen_identity(manifest, Path(args.repo_root).resolve()) if args.repo_root else None
    print(json.dumps({"series_id": manifest.series_id, "class_counts": manifest.class_counts, "identity": identity}, sort_keys=True))
    return 0


def _command_validate_run(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    print(json.dumps(validate_run_against_frozen(manifest, run), sort_keys=True))
    return 0


def _command_build_context(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    context = editor_context_for_run(manifest, run, Path(args.repo_root).resolve())
    _write_json(Path(args.output), context.as_payload())
    print(json.dumps({"run_id": run.run_id, "output": str(Path(args.output).resolve()), "visible_fields": sorted(context.as_payload())}, sort_keys=True))
    return 0


def _command_build_source_fact_prompt(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    validate_run_against_frozen(manifest, run)
    prompt = build_source_fact_prompt(run)
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(prompt + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "run_id": run.run_id,
                "source_document_sha256": run.source_document_sha256,
                "prompt_version": SOURCE_FACT_PROMPT_VERSION,
                "prompt_sha256": sha256_text(prompt),
                "output": str(destination.resolve()),
            },
            sort_keys=True,
        )
    )
    return 0


def _command_validate_source_facts(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    report = validate_source_fact_inventory(
        manifest,
        run,
        _load_json(Path(args.inventory), "SOURCE_FACT_INVENTORY"),
    )
    _write_json(Path(args.output), report)
    print(json.dumps(report, sort_keys=True))
    return 0


def _command_build_counterpart_audit_prompt(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    output_document = _parse_output_document(Path(args.outputs))
    source_inventory = _load_json(Path(args.inventory), "SOURCE_FACT_INVENTORY")
    prompt = build_counterpart_audit_prompt(
        manifest,
        run,
        output_document,
        source_inventory,
        fact_ids=args.fact_ids,
    )
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(prompt + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "run_id": run.run_id,
                "output_sha256": sha256_text(output_document["text"]),  # type: ignore[index]
                "prompt_version": COUNTERPART_AUDIT_PROMPT_VERSION,
                "fact_ids": args.fact_ids or [item["id"] for item in source_inventory["facts"]],  # type: ignore[index]
                "prompt_sha256": sha256_text(prompt),
                "output": str(destination.resolve()),
            },
            sort_keys=True,
        )
    )
    return 0


def _command_validate_counterpart_audit(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    output = _counterpart_output(manifest, run, _load_json(Path(args.outputs), "EDITOR_OUTPUT"))
    source_inventory = _load_json(Path(args.inventory), "SOURCE_FACT_INVENTORY")
    report = validate_counterpart_audit(
        manifest,
        run,
        output,
        source_inventory,
        _load_json(Path(args.audit), "COUNTERPART_AUDIT"),
        expected_fact_ids=args.fact_ids,
    )
    _write_json(Path(args.output), report)
    print(json.dumps(report, sort_keys=True))
    return 0


def _command_merge_counterpart_audits(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    output = _counterpart_output(manifest, run, _load_json(Path(args.outputs), "EDITOR_OUTPUT"))
    source_inventory = _load_json(Path(args.inventory), "SOURCE_FACT_INVENTORY")
    if len(args.audits) != len(args.fact_batches):
        raise EvaluationError(
            "COUNTERPART_BATCH_INVALID",
            str(args.output),
            "--audits and --fact-batch must have equal lengths",
        )
    fact_batches = tuple(
        tuple(part for part in raw_batch.split(",") if part)
        for raw_batch in args.fact_batches
    )
    audits = tuple(_load_json(Path(path), "COUNTERPART_AUDIT") for path in args.audits)
    if not all(isinstance(audit, Mapping) for audit in audits):
        raise EvaluationError("COUNTERPART_BATCH_INVALID", str(args.output), "every audit must be an object")
    merged = merge_counterpart_audits(
        manifest,
        run,
        output,
        source_inventory,
        audits,  # type: ignore[arg-type]
        fact_batches,
    )
    _write_json(Path(args.output), merged)
    print(
        json.dumps(
            {
                "run_id": run.run_id,
                "facts_merged": len(merged["facts"]),
                "batches": len(audits),
                "output": str(Path(args.output).resolve()),
            },
            sort_keys=True,
        )
    )
    return 0


def _command_build_judge_prompt(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    output_document = _parse_output_document(Path(args.outputs))
    prompt = build_judge_prompt(
        manifest,
        run,
        output_document,
        repo_root=Path(args.repo_root).resolve(),
        slice_kind=args.slice_kind,
        instance_ids=args.instance_ids,
        document_anchor_ids=args.document_anchor_ids,
        document_content_ids=args.document_content_ids,
    )
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(prompt + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "run_id": run.run_id,
                "output_sha256": sha256_text(output_document["text"]),  # type: ignore[index]
                "judge_schema_version": JUDGMENT_SCHEMA_VERSION,
                "slice_kind": args.slice_kind,
                "instance_ids": args.instance_ids or [],
                "document_anchor_ids": args.document_anchor_ids or [],
                "document_content_ids": args.document_content_ids or [],
                "prompt_sha256": sha256_text(prompt),
                "output": str(destination.resolve()),
            },
            sort_keys=True,
        )
    )
    return 0


def _command_merge_judge_slices(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    output_document = _parse_output_document(Path(args.outputs))
    document_slice = _load_json(Path(args.document), "DOCUMENT_JUDGE_SLICE")
    instance_slices = tuple(_load_json(Path(path), "INSTANCE_JUDGE_SLICE") for path in args.instances)
    document_item_slices = (
        tuple(_load_json(Path(path), "DOCUMENT_ITEM_JUDGE_SLICE") for path in args.document_items)
        if args.document_items
        else None
    )
    document_batches = None
    if args.document_batches:
        if not document_item_slices or len(args.document_batches) != len(document_item_slices):
            raise EvaluationError(
                "JUDGMENT_SLICE_INVALID",
                str(args.output),
                "--document-batch must match --document-items exactly",
            )
        document_batches = tuple(_parse_document_batch_argument(value) for value in args.document_batches)
    elif document_item_slices:
        raise EvaluationError(
            "JUDGMENT_SLICE_INVALID",
            str(args.output),
            "--document-items requires matching --document-batch arguments",
        )
    merged = merge_judgment_slices(
        manifest,
        run,
        output_document,
        document_slice,  # type: ignore[arg-type]
        instance_slices,  # type: ignore[arg-type]
        repo_root=Path(args.repo_root).resolve() if args.repo_root else None,
        document_item_slices=document_item_slices,  # type: ignore[arg-type]
        document_batches=document_batches,
    )
    _write_json(Path(args.output), merged)
    print(
        json.dumps(
            {
                "run_id": run.run_id,
                "document": True,
                "instances_merged": len(merged["instances"]),
                "output": str(Path(args.output).resolve()),
            },
            sort_keys=True,
        )
    )
    return 0


def _parse_document_batch_argument(value: str) -> dict[str, list[str]]:
    """Parse ``anchors=id,...;content=id,...`` CLI batch declarations."""

    result: dict[str, list[str]] = {"anchors": [], "useful_content": []}
    if not value:
        raise EvaluationError("JUDGMENT_SLICE_INVALID", "--document-batch", "document batch cannot be empty")
    for part in value.split(";"):
        if "=" not in part:
            raise EvaluationError("JUDGMENT_SLICE_INVALID", "--document-batch", "document batch parts must use key=value")
        key, raw_ids = part.split("=", 1)
        if key == "content":
            key = "useful_content"
        if key not in result:
            raise EvaluationError("JUDGMENT_SLICE_INVALID", "--document-batch", f"unknown document batch field {key!r}")
        result[key] = [item for item in raw_ids.split(",") if item]
    return result


def _command_derive_lossless_judgment_shape(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run_path = Path(args.run)
    run = load_run_corpus(run_path)
    validate_run_against_frozen(manifest, run)
    source_path = Path(args.input)
    source_bytes = source_path.read_bytes()
    raw = _load_json(source_path, "JUDGMENT_SHAPE_INPUT")
    derived, changed_paths = derive_lossless_judgment_shape(
        run,
        raw,  # type: ignore[arg-type]
        categories=tuple(category.key for category in manifest.categories),
    )
    destination = Path(args.output)
    _write_json(destination, derived)
    derived_bytes = destination.read_bytes()
    provenance = {
        "schema_version": "1.0-lossless-judgment-shape",
        "source": str(source_path.resolve()),
        "source_sha256": sha256_bytes(source_bytes),
        "derived": str(destination.resolve()),
        "derived_sha256": sha256_bytes(derived_bytes),
        "changed_paths": list(changed_paths),
        "transformation": "Convert only exact ID-keyed judgment containers to parser-required arrays; preserve every entry value.",
        "semantic_values_changed": False,
        "missing_or_mismatched_ids_rejected": True,
    }
    provenance_path = Path(args.provenance)
    _write_json(provenance_path, provenance)
    print(
        json.dumps(
            {
                "output": str(destination.resolve()),
                "provenance": str(provenance_path.resolve()),
                "changed_paths": list(changed_paths),
                "source_sha256": provenance["source_sha256"],
                "derived_sha256": provenance["derived_sha256"],
            },
            sort_keys=True,
        )
    )
    return 0


def _command_evaluate_run(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    output_document = _parse_output_document(Path(args.outputs))
    judgments = _parse_judgments_document(Path(args.judgments))
    report = evaluate_run(
        manifest,
        run,
        output_document,
        judgments,
        repo_root=Path(args.repo_root).resolve() if args.repo_root else None,
        source_inventory=_load_json(Path(args.inventory), "SOURCE_FACT_INVENTORY") if args.inventory else None,
        counterpart_audit=_load_json(Path(args.counterpart), "COUNTERPART_AUDIT") if args.counterpart else None,
    )
    _write_json(Path(args.output), report)
    print(json.dumps({"run_id": run.run_id, "passed": report["passed"], "overall": report["overall"]}, sort_keys=True))
    return 0 if report["passed"] else 1


def _command_preflight(args: argparse.Namespace) -> int:
    result = preflight_live(Path(args.repo_root).resolve(), Path(args.authorization), Path(args.output_dir), task_id=args.task_id)
    print(json.dumps(result, sort_keys=True))
    return 0


def _command_edit_run(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    run = load_run_corpus(Path(args.run))
    result = run_codex_editor(
        manifest,
        run,
        Path(args.repo_root).resolve(),
        Path(args.authorization),
        Path(args.output_dir),
        executable=args.executable,
        timeout_seconds=args.timeout,
        task_id=args.task_id,
        source_inventory_path=Path(args.source_inventory) if args.source_inventory else None,
    )
    print(json.dumps(result, sort_keys=True))
    return 0


def _command_edit_instance(args: argparse.Namespace) -> int:
    del args
    raise EvaluationError(
        "WHOLE_DOCUMENT_REQUIRED",
        "edit-instance",
        "instance-level editing is disabled; use edit-run for one complete document",
    )


def _command_validate_series(args: argparse.Namespace) -> int:
    manifest = load_frozen_manifest(Path(args.manifest))
    runs = tuple(load_run_corpus(path) for path in sorted(Path(args.runs_dir).glob("*.json")))
    print(json.dumps(validate_series(manifest, runs), sort_keys=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_manifest = subparsers.add_parser("validate-manifest")
    validate_manifest.add_argument("manifest")
    validate_manifest.add_argument("--repo-root")
    validate_manifest.set_defaults(handler=_command_validate_manifest)

    validate_run = subparsers.add_parser("validate-run")
    validate_run.add_argument("--manifest", required=True)
    validate_run.add_argument("--run", required=True)
    validate_run.set_defaults(handler=_command_validate_run)

    validate_series_parser = subparsers.add_parser("validate-series")
    validate_series_parser.add_argument("--manifest", required=True)
    validate_series_parser.add_argument("--runs-dir", required=True)
    validate_series_parser.set_defaults(handler=_command_validate_series)

    build_context = subparsers.add_parser("build-editor-context")
    build_context.add_argument("--manifest", required=True)
    build_context.add_argument("--run", required=True)
    build_context.add_argument("--repo-root", required=True)
    build_context.add_argument("--output", required=True)
    build_context.set_defaults(handler=_command_build_context)

    source_prompt = subparsers.add_parser("build-source-fact-prompt")
    source_prompt.add_argument("--manifest", required=True)
    source_prompt.add_argument("--run", required=True)
    source_prompt.add_argument("--output", required=True)
    source_prompt.set_defaults(handler=_command_build_source_fact_prompt)

    source_facts = subparsers.add_parser("validate-source-facts")
    source_facts.add_argument("--manifest", required=True)
    source_facts.add_argument("--run", required=True)
    source_facts.add_argument("--inventory", required=True)
    source_facts.add_argument("--output", required=True)
    source_facts.set_defaults(handler=_command_validate_source_facts)

    counterpart_prompt = subparsers.add_parser("build-counterpart-audit-prompt")
    counterpart_prompt.add_argument("--manifest", required=True)
    counterpart_prompt.add_argument("--run", required=True)
    counterpart_prompt.add_argument("--outputs", required=True)
    counterpart_prompt.add_argument("--inventory", required=True)
    counterpart_prompt.add_argument("--output", required=True)
    counterpart_prompt.add_argument("--fact-id", dest="fact_ids", action="append")
    counterpart_prompt.set_defaults(handler=_command_build_counterpart_audit_prompt)

    counterpart_audit = subparsers.add_parser("validate-counterpart-audit")
    counterpart_audit.add_argument("--manifest", required=True)
    counterpart_audit.add_argument("--run", required=True)
    counterpart_audit.add_argument("--outputs", required=True)
    counterpart_audit.add_argument("--inventory", required=True)
    counterpart_audit.add_argument("--audit", required=True)
    counterpart_audit.add_argument("--output", required=True)
    counterpart_audit.add_argument("--fact-id", dest="fact_ids", action="append")
    counterpart_audit.set_defaults(handler=_command_validate_counterpart_audit)

    counterpart_merge = subparsers.add_parser("merge-counterpart-audits")
    counterpart_merge.add_argument("--manifest", required=True)
    counterpart_merge.add_argument("--run", required=True)
    counterpart_merge.add_argument("--outputs", required=True)
    counterpart_merge.add_argument("--inventory", required=True)
    counterpart_merge.add_argument("--audits", nargs="+", required=True)
    counterpart_merge.add_argument(
        "--fact-batch",
        dest="fact_batches",
        action="append",
        required=True,
        help="comma-separated source fact IDs for the corresponding audit",
    )
    counterpart_merge.add_argument("--output", required=True)
    counterpart_merge.set_defaults(handler=_command_merge_counterpart_audits)

    build_judge = subparsers.add_parser("build-judge-prompt")
    build_judge.add_argument("--manifest", required=True)
    build_judge.add_argument("--run", required=True)
    build_judge.add_argument("--outputs", required=True)
    build_judge.add_argument("--repo-root", required=True)
    build_judge.add_argument("--output", required=True)
    build_judge.add_argument(
        "--slice-kind",
        choices=("full", "document", "document-items", "document-controls", "instances"),
        default="full",
    )
    build_judge.add_argument("--instance-id", dest="instance_ids", action="append")
    build_judge.add_argument("--document-anchor-id", dest="document_anchor_ids", action="append")
    build_judge.add_argument("--document-content-id", dest="document_content_ids", action="append")
    build_judge.set_defaults(handler=_command_build_judge_prompt)

    merge_judge = subparsers.add_parser("merge-judge-slices")
    merge_judge.add_argument("--manifest", required=True)
    merge_judge.add_argument("--run", required=True)
    merge_judge.add_argument("--outputs", required=True)
    merge_judge.add_argument("--document", required=True)
    merge_judge.add_argument("--instances", nargs="+", required=True)
    merge_judge.add_argument("--document-items", nargs="+")
    merge_judge.add_argument(
        "--document-batch",
        dest="document_batches",
        action="append",
        help="document item IDs as anchors=id,...;content=id,... for the corresponding --document-items file",
    )
    merge_judge.add_argument("--output", required=True)
    merge_judge.add_argument("--repo-root")
    merge_judge.set_defaults(handler=_command_merge_judge_slices)

    derive_shape = subparsers.add_parser("derive-lossless-judgment-shape")
    derive_shape.add_argument("--manifest", required=True)
    derive_shape.add_argument("--run", required=True)
    derive_shape.add_argument("--input", required=True)
    derive_shape.add_argument("--output", required=True)
    derive_shape.add_argument("--provenance", required=True)
    derive_shape.set_defaults(handler=_command_derive_lossless_judgment_shape)

    evaluate = subparsers.add_parser("evaluate-run")
    evaluate.add_argument("--manifest", required=True)
    evaluate.add_argument("--run", required=True)
    evaluate.add_argument("--outputs", required=True)
    evaluate.add_argument("--judgments", required=True)
    evaluate.add_argument("--output", required=True)
    evaluate.add_argument("--repo-root")
    evaluate.add_argument("--inventory")
    evaluate.add_argument("--counterpart")
    evaluate.set_defaults(handler=_command_evaluate_run)

    preflight = subparsers.add_parser("preflight-live")
    preflight.add_argument("--repo-root", required=True)
    preflight.add_argument("--authorization", required=True)
    preflight.add_argument("--output-dir", required=True)
    preflight.add_argument("--task-id")
    preflight.set_defaults(handler=_command_preflight)

    edit = subparsers.add_parser("edit-run")
    edit.add_argument("--manifest", required=True)
    edit.add_argument("--run", required=True)
    edit.add_argument("--repo-root", required=True)
    edit.add_argument("--authorization", required=True)
    edit.add_argument("--output-dir", required=True)
    edit.add_argument("--executable", default="codex")
    edit.add_argument("--timeout", type=float, default=300.0)
    edit.add_argument("--task-id", required=True)
    edit.add_argument("--source-inventory")
    edit.set_defaults(handler=_command_edit_run)

    legacy_edit = subparsers.add_parser("edit-instance")
    legacy_edit.set_defaults(handler=_command_edit_instance)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except EvaluationError as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
