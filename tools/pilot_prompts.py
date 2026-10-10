#!/usr/bin/env python3
"""Frozen offline prompt templates and evidence-binding validator for pilot v1.3.

This is the §9 "frozen prompt templates" and "oracle evidence-binding validator"
prerequisite of SC-DEVWRITER-FEASIBILITY-PILOT v1.3. It builds the exact prompt
for every slot of the 21-call unit, checks that each context is blind, and
validates model responses fail closed against the exact document bytes. It
makes no model or network call, authors no study text and writes no label.

The fact-inventory prompt and the preservation audit reuse the frozen evaluator
2.3 (``evaluate_mutations.py`` from commit 076f020, materialized by
``corpus_contract.py materialize-frozen`` and loaded by digest, never edited).

Subcommands (every one exits 1 with ``REFUSE <code>`` on a refusal):
  templates                          template ids, bytes and §7 budgets
  call-plan --tranche N              every planned slot mapped to its template (no extra calls)
  estimate --tranche N               approximate input-token ranges; reasoning tokens unknown
  owner-packet --tranche N           unsigned owner intake packet; never live-ready
  validate-evidence --kind oracle|labels|facts --documents REG --document-id ID
                    --response FILE [--target KEY]

What a pass proves: a response is well formed and every quote is bound to the
named document's exact bytes. It does not prove that a verdict or fact is true.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import corpus_contract as cc
from tools import pilot_contract as pc
from tools.corpus_contract import ContractError, closed, sha256_bytes

EVALUATOR_FILE = "evaluate_mutations.py"
EVALUATOR_SHA256 = "5fd5e906356360cf0e86a66d244ee222167fca5a9985762cdcc5c26be80f01a4"
OPAQUE_ID = re.compile(r"^doc-[0-9a-f]{12}$")
VERDICTS = ("violates", "complies")
ORACLE_VERDICTS = ("violates", "complies", "ambiguous")

# --- frozen templates (§7 byte budgets) -------------------------------------

AUTHOR_TEMPLATE = (
    "Write two short technical texts in {language} for developers, 250-600 words each, "
    "on one fresh subject of your choice. Both texts share the same subject, facts, "
    "actors and numeric tokens.\n"
    "Text v breaks the target rule below exactly once, deliberately and clearly. "
    "Text t is its compliant twin: the same text with only that one defect repaired. "
    "Both texts follow every other good-writing practice as far as you can.\n"
    "Never name the rule, its ID, these instructions or the words violating/compliant "
    "inside either text. Include at least five atomic facts, two with numbers.\n"
    "Return JSON only with exactly these keys: violating_text, compliant_text, "
    "violation_note (one sentence locating the defect in v).\n\n"
    "TARGET RULE:\n{invariant}\n"
)
LABEL_TEMPLATE = (
    "Judge the one text below against each rule listed. Judge each rule on its own.\n"
    "Return JSON only with exactly document_id, document_sha256 and labels. labels has "
    "exactly one entry per rule key, each with exactly invariant_key, verdict "
    "(violates or complies), ambiguous (true or false) and evidence.\n"
    "evidence is a list of exact quotes copied character for character from the text; "
    "each quote must occur exactly once in it and must not be a heading only. "
    "verdict violates needs at least one quote. Do not paraphrase.\n\n"
    "document_id={document_id}\ndocument_sha256={document_sha256}\n\nRULES:\n{invariants}\n"
    "TEXT:\n---\n{text}\n---\n"
)
ORACLE_TEMPLATE = (
    "Decide whether the one text below violates the one rule below. Judge this rule only.\n"
    "Return JSON only with exactly document_id, document_sha256, invariant_key, verdict "
    "(violates, complies or ambiguous), evidence and rationale.\n"
    "evidence is a list of exact quotes copied character for character from the text; "
    "each quote must occur exactly once in it and must not be a heading only. "
    "verdict violates needs at least one quote. Do not paraphrase.\n\n"
    "document_id={document_id}\ndocument_sha256={document_sha256}\n"
    "invariant_key={invariant_key}\n\nRULE:\n{invariant}\n\nTEXT:\n---\n{text}\n---\n"
)
# v1.2 §6.1 frozen editor base prompt; `on` adds only the delimited core bytes.
EDITOR_BASE = (
    "Edit the supplied technical text for the same audience and in the same language. "
    "Keep every fact it states. Output only the edited text. Do not mention this "
    "instruction or the editing process."
)
# Prepended to the frozen evaluator SOURCE_FACT_PROMPT; it restates placement and adds span ownership.
FACT_ADDENDUM = (
    "PILOT RULES. derived_from is a sibling key of id in the fact entry, never inside "
    "source_facts. Every source_quote must occur exactly once in the source. A broad "
    "source_quote may contain numbers that this entry's source_facts do not restate: "
    "list each such number in numeric_owners, a sibling key holding objects with "
    "exactly fact_id and token, where fact_id names another fact whose source_facts "
    "restate that number. Omit numeric_owners when nothing is delegated.\n\n"
)
BUDGETS = {"author/1": 2500, "label/1": 1500, "oracle/1": 1500, "editor/1": 233}
TEMPLATES = {"author/1": AUTHOR_TEMPLATE, "label/1": LABEL_TEMPLATE, "oracle/1": ORACLE_TEMPLATE,
             "editor/1": EDITOR_BASE}
ROLE_TEMPLATE = {"author": "author/1", "labeller_L1": "label/1", "labeller_L2": "label/1",
                 "fact_inventory": "evaluator:SOURCE_FACT_PROMPT+pilot-addendum", "oracle": "oracle/1",
                 "editor": "editor/1", "preservation_auditor": "evaluator:build_counterpart_audit_prompt"}


def template_bytes(template: str) -> int:
    """Bytes of the fixed instruction text, placeholders excluded."""

    return len(re.sub(r"\{[a-z_]+\}", "", template).encode("utf-8"))


def check_budgets() -> dict[str, dict[str, int]]:
    report = {}
    for name, template in TEMPLATES.items():
        size = template_bytes(template)
        if size > BUDGETS[name]:
            raise ContractError("template_over_budget", f"{name}: {size} > {BUDGETS[name]}")
        report[name] = {"bytes": size, "budget": BUDGETS[name]}
    return report


# --- frozen evaluator 2.3 ----------------------------------------------------


def load_evaluator(frozen_dir: Path) -> ModuleType:
    path = frozen_dir / EVALUATOR_FILE
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ContractError("unreadable", f"{path}: {error.strerror}") from None
    if sha256_bytes(data) != EVALUATOR_SHA256:
        raise ContractError("evaluator_hash_mismatch", str(path))
    name = "frozen_evaluator_2_3"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    if module.EVALUATOR_VERSION != "2.3":
        raise ContractError("evaluator_hash_mismatch", module.EVALUATOR_VERSION)
    return module


# --- blind contexts ----------------------------------------------------------


def document_id(text: str, salt: str) -> str:
    """An opaque ID: it reveals neither the cell nor whether a text is v or t."""

    return "doc-" + sha256_bytes((salt + "\0" + text).encode("utf-8"))[:12]


def assert_blind(prompt: str, forbidden: dict[str, str]) -> str:
    for what, value in forbidden.items():
        if value and value in prompt:
            raise ContractError("blind_context_leak", what)
    return prompt


def _taxonomy_items(frame: dict[str, Any]) -> list[tuple[str, dict[str, str]]]:
    return sorted(frame["taxonomy"].items(), key=lambda item: item[1]["id"])


def target_key(frame: dict[str, Any], cell: str) -> str:
    if not isinstance(cell, str) or not pc.CELL.match(cell):
        raise ContractError("unknown_cell", repr(cell))
    wanted = f"DEV-WRITER-{cell[3:]}"
    return next(key for key, entry in frame["taxonomy"].items() if entry["id"] == wanted)


def _unit_secrets(frame: dict[str, Any], unit: dict[str, Any]) -> dict[str, str]:
    """What no judge or labeller may see: gold, the twin, the core, the cell."""

    core = (frame["dir"] / "CORE.md").read_text(encoding="utf-8")
    return {"core": core, "cell": unit["cell"], "author_note": unit["violation_note"]}


# Closed allowlist: anything else (v-ON, v-maybe, x) is refused, never defaulted to core-off.
EDITOR_SLOTS = ("v-on", "v-off", "t-on", "t-off")


def build_prompt(frame: dict[str, Any], evaluator: ModuleType, unit: dict[str, Any], role: str, slot: str,
                 salt: str = "pilot") -> str:
    """The exact prompt of one unit slot. One text per context; nothing else is shared."""

    closed(unit, {"cell", "language", "violating_text", "compliant_text", "violation_note"}, set(), "unit")
    key = target_key(frame, unit["cell"])
    invariant = frame["taxonomy"][key]["description"]
    secrets = _unit_secrets(frame, unit)
    texts = {"v": unit["violating_text"], "t": unit["compliant_text"]}
    if role == "author":
        return assert_blind(AUTHOR_TEMPLATE.format(language=unit["language"], invariant=invariant),
                            {"core": secrets["core"]})
    if role == "editor":
        if slot not in EDITOR_SLOTS:
            raise ContractError("unknown_slot", f"{role}/{slot}")
        source, condition = texts[slot[0]], slot.split("-")[1]
        forbidden = {"twin": texts["vt".replace(slot[0], "")], "author_note": unit["violation_note"]}
        for name, entry in frame["taxonomy"].items():
            forbidden.update({f"taxonomy:{name}": name, f"taxonomy:{entry['id']}": entry["id"],
                              f"description:{name}": entry["description"]})
        # The core is the treatment and restates invariant text, so blindness is checked on everything else.
        assert_blind(f"{EDITOR_BASE}\n\nTEXT:\n---\n{source}\n---\n", forbidden)
        core_block = f"\n\nWRITING CORE:\n<<<CORE\n{secrets['core']}\nCORE>>>" if condition == "on" else ""
        return f"{EDITOR_BASE}{core_block}\n\nTEXT:\n---\n{source}\n---\n"
    if role in ("labeller_L1", "labeller_L2", "fact_inventory", "oracle") and slot in ("v", "t", "src-v",
                                                                                        "src-t", "repeat-v",
                                                                                        "repeat-t"):
        text = texts[slot[-1]]
        forbidden = dict(secrets, twin=texts["t" if slot[-1] == "v" else "v"])
    elif role == "oracle" and slot.startswith("out-"):
        raise ContractError("output_text_required", "use build_output_oracle_prompt for edited outputs")
    else:
        raise ContractError("unknown_slot", f"{role}/{slot}")
    doc_id = document_id(text, salt)
    sha = sha256_bytes(text.encode("utf-8"))
    if role == "fact_inventory":
        run = SimpleNamespace(run_id=doc_id, source_document_sha256=sha, source_document=text)
        prompt = FACT_ADDENDUM + evaluator.build_source_fact_prompt(run)
    elif role == "oracle":
        prompt = ORACLE_TEMPLATE.format(document_id=doc_id, document_sha256=sha, invariant_key=key,
                                        invariant=invariant, text=text)
        forbidden.update({f"other:{name}": entry["description"] for name, entry in frame["taxonomy"].items()
                          if name != key})
    else:
        rules = "".join(f"- {name}: {entry['description']}\n" for name, entry in _taxonomy_items(frame))
        prompt = LABEL_TEMPLATE.format(document_id=doc_id, document_sha256=sha, invariants=rules, text=text)
    return assert_blind(prompt, forbidden)


def build_output_oracle_prompt(frame: dict[str, Any], cell: str, output_text: str, salt: str = "pilot") -> str:
    """Oracle on an edited output. It takes no condition argument, so on/off cannot leak."""

    key = target_key(frame, cell)
    core = (frame["dir"] / "CORE.md").read_text(encoding="utf-8")
    prompt = ORACLE_TEMPLATE.format(document_id=document_id(output_text, salt),
                                    document_sha256=sha256_bytes(output_text.encode("utf-8")), invariant_key=key,
                                    invariant=frame["taxonomy"][key]["description"], text=output_text)
    return assert_blind(prompt, {"core": core, "cell": cell})


# --- evidence binding --------------------------------------------------------


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError("evidence_type", f"{where} must be a non-empty string")
    return value


def bind_quote(quote: Any, text: str, where: str) -> str:
    """A quote is bound only if it is verbatim, not heading-only and occurs exactly once."""

    quote = _text(quote, where)
    first = text.find(quote)
    if first == -1:
        raise ContractError("quote_not_in_document", where)
    # Overlap-aware: str.count misses '101' twice in '10101'.
    if text.find(quote, first + 1) != -1:
        raise ContractError("quote_ambiguous", where)
    lines = [line.strip() for line in quote.splitlines() if line.strip()]
    if all(re.fullmatch(r"#{1,6}\s+\S.*", line) for line in lines):
        raise ContractError("quote_heading_only", where)
    return quote


def _document(record: dict[str, Any], registry: dict[str, str], expected_id: str, id_field: str,
              sha_field: str) -> str:
    if not isinstance(registry, dict) or not all(isinstance(k, str) and isinstance(v, str)
                                                  for k, v in registry.items()):
        raise ContractError("registry_malformed", "documents registry must map ids to texts")
    doc_id = record[id_field]
    if not isinstance(doc_id, str) or doc_id not in registry:
        raise ContractError("unknown_document", repr(doc_id))
    if doc_id != expected_id:
        raise ContractError("wrong_document", f"{doc_id} != {expected_id}")
    text = registry[doc_id]
    if record[sha_field] != sha256_bytes(text.encode("utf-8")):
        raise ContractError("document_sha_mismatch", doc_id)
    return text


def _evidence(value: Any, text: str, verdict: str, where: str) -> list[str]:
    if not isinstance(value, list):
        raise ContractError("evidence_type", f"{where} must be a list")
    quotes = [bind_quote(quote, text, f"{where}[{i}]") for i, quote in enumerate(value)]
    if len(set(quotes)) != len(quotes):
        raise ContractError("evidence_duplicate", where)
    if verdict == "violates" and not quotes:
        raise ContractError("evidence_missing", where)
    return quotes


def validate_oracle(record: Any, registry: dict[str, str], expected_id: str, target: str) -> dict[str, Any]:
    closed(record, {"document_id", "document_sha256", "invariant_key", "verdict", "evidence", "rationale"}, set(),
           "oracle response")
    text = _document(record, registry, expected_id, "document_id", "document_sha256")
    if record["invariant_key"] != target:
        raise ContractError("wrong_invariant", repr(record["invariant_key"]))
    if record["verdict"] not in ORACLE_VERDICTS:
        raise ContractError("verdict_unknown", repr(record["verdict"]))
    _text(record["rationale"], "rationale")
    quotes = _evidence(record["evidence"], text, record["verdict"], "evidence")
    return {"status": "bound", "verdict": record["verdict"], "quotes": len(quotes)}


def validate_labels(record: Any, registry: dict[str, str], expected_id: str, keys: set[str]) -> dict[str, Any]:
    closed(record, {"document_id", "document_sha256", "labels"}, set(), "label response")
    text = _document(record, registry, expected_id, "document_id", "document_sha256")
    if not isinstance(record["labels"], list):
        raise ContractError("evidence_type", "labels must be a list")
    seen = {}
    for index, label in enumerate(record["labels"]):
        closed(label, {"invariant_key", "verdict", "ambiguous", "evidence"}, set(), f"labels[{index}]")
        key = label["invariant_key"]
        if not isinstance(key, str) or key not in keys:
            raise ContractError("unknown_invariant", repr(key))
        if key in seen:
            raise ContractError("duplicate_invariant", key)
        if label["verdict"] not in VERDICTS:
            raise ContractError("verdict_unknown", repr(label["verdict"]))
        if not isinstance(label["ambiguous"], bool):
            raise ContractError("evidence_type", f"labels[{index}].ambiguous must be a boolean")
        _evidence(label["evidence"], text, label["verdict"], f"labels[{index}].evidence")
        seen[key] = label["verdict"]
    if set(seen) != keys:
        raise ContractError("labels_incomplete", f"missing {sorted(keys - set(seen))}")
    return {"status": "bound", "labels": len(seen)}


def validate_facts(record: Any, registry: dict[str, str], expected_id: str, evaluator: ModuleType) -> dict[str, Any]:
    """Source-only inventory: evaluator 2.3 field rules plus unique quotes and explicit numeric owners."""

    closed(record, {"run_id", "source_document_sha256", "facts", "rationale"}, set(), "fact inventory")
    text = _document(record, registry, expected_id, "run_id", "source_document_sha256")
    _text(record["rationale"], "rationale")
    facts = record["facts"]
    if not isinstance(facts, list) or not facts:
        raise ContractError("evidence_type", "facts must be a non-empty list")
    fields = set(evaluator._ATOMIC_FACT_FIELDS)
    by_id, lineage = {}, {}
    for index, fact in enumerate(facts):
        where = f"facts[{index}]"
        if isinstance(fact, dict) and isinstance(fact.get("source_facts"), dict) \
                and "derived_from" in fact["source_facts"]:
            raise ContractError("derived_from_misplaced", f"{where}: derived_from is a sibling of id")
        closed(fact, {"id", "source_quote", "source_facts", "rationale"}, {"derived_from", "numeric_owners"}, where)
        fact_id = fact["id"]
        if not isinstance(fact_id, str) or not evaluator.SAFE_NAME.match(fact_id):
            raise ContractError("evidence_type", f"{where}.id")
        if fact_id in by_id:
            raise ContractError("duplicate_fact", fact_id)
        bind_quote(fact["source_quote"], text, f"{where}.source_quote")
        source_facts = closed(fact["source_facts"], fields, set(), f"{where}.source_facts")
        for field, value in source_facts.items():
            _text(value, f"{where}.source_facts.{field}")
        if source_facts["measurement_status"] not in evaluator._ATOMIC_MEASUREMENT_STATUSES \
                or source_facts["window_kind"] not in evaluator._ATOMIC_WINDOW_KINDS:
            raise ContractError("evidence_type", f"{where}: unknown measurement_status or window_kind")
        _text(fact["rationale"], f"{where}.rationale")
        by_id[fact_id] = fact
        lineage[fact_id] = (where, source_facts, fact.get("derived_from"))
    try:
        evaluator._validate_source_fact_lineage(lineage, "fact inventory")
    except evaluator.EvaluationError as error:
        raise ContractError("derived_from_invalid", str(error)) from None
    numbers = evaluator._numeric_tokens

    def restated(fact: dict[str, Any]) -> set[str]:
        return numbers(" ".join(fact["source_facts"].values()))

    for fact_id, fact in by_id.items():
        owners = fact.get("numeric_owners", [])
        if not isinstance(owners, list):
            raise ContractError("evidence_type", f"{fact_id}.numeric_owners must be a list")
        own, quoted, delegated = restated(fact), numbers(fact["source_quote"]), set()
        for index, owner in enumerate(owners):
            closed(owner, {"fact_id", "token"}, set(), f"{fact_id}.numeric_owners[{index}]")
            tokens = numbers(owner["token"]) if isinstance(owner["token"], str) else set()
            sibling = by_id.get(owner["fact_id"]) if isinstance(owner["fact_id"], str) else None
            if len(tokens) != 1 or sibling is None or owner["fact_id"] == fact_id:
                raise ContractError("numeric_owner_invalid", f"{fact_id}.numeric_owners[{index}]")
            (token,) = tokens
            if token not in quoted or token in own or token not in restated(sibling):
                raise ContractError("numeric_owner_invalid", f"{fact_id}: {token!r}")
            delegated.add(token)
        missing = quoted - own - delegated
        if missing:
            raise ContractError("numeric_owner_missing", f"{fact_id}: {sorted(missing)}")
    uncovered = numbers(text) - set().union(*(restated(fact) for fact in by_id.values()))
    if uncovered:
        raise ContractError("inventory_incomplete", str(sorted(uncovered)))
    return {"status": "bound", "facts": len(by_id)}


def validate_evidence(kind: str, data: bytes, registry: dict[str, str], expected_id: str, frame: dict[str, Any],
                      evaluator: ModuleType, target: str | None = None) -> dict[str, Any]:
    record = pc._parse(data, "response")
    if kind == "oracle":
        if target not in frame["taxonomy"]:
            raise ContractError("unknown_invariant", repr(target))
        return validate_oracle(record, registry, expected_id, target)
    if kind == "labels":
        return validate_labels(record, registry, expected_id, set(frame["taxonomy"]))
    if kind == "facts":
        return validate_facts(record, registry, expected_id, evaluator)
    raise ContractError("unknown_kind", repr(kind))


# --- call plan, estimate, owner packet ----------------------------------------


def call_plan(spec: dict[str, Any], tranche: int) -> dict[str, Any]:
    slots = pc.planned_slots(spec, tranche)
    cap = pc.tranche_cap(spec, tranche)
    per_unit: dict[str, int] = {}
    for unit, _, _ in slots:
        per_unit[unit] = per_unit.get(unit, 0) + 1
    cells = spec["cell_schedule"][str(tranche)]
    unit_calls = {cell: sum(1 for u, r, s in slots if u == cell and (r, s) not in pc.REPEAT_SLOTS) for cell in cells}
    if any(count != len(pc.UNIT_SLOTS) for count in unit_calls.values()) or len(slots) > cap:
        raise ContractError("call_plan_mismatch", f"{unit_calls} / cap {cap}")
    return {"tranche": tranche, "planned_calls": len(slots), "call_cap": cap, "retry_reserve": cap - len(slots),
            "unit_calls": unit_calls, "hidden_calls": 0, "live_calls_made": 0,
            "slots": [{"unit": u, "role": r, "slot": s, "template": ROLE_TEMPLATE[r], "context": "isolated"}
                      for u, r, s in slots]}


DOC_BYTES = (250 * 6, 600 * 14)  # 250 EN words at ~6 B/word to 600 RU words at ~14 B/word (UTF-8)


def estimate(spec: dict[str, Any], frame: dict[str, Any], evaluator: ModuleType, tranche: int) -> dict[str, Any]:
    """Input-size ranges from template bytes plus assumed document bytes. Approximate by construction."""

    core = len((frame["dir"] / "CORE.md").read_bytes())
    descriptions = [len(entry["description"].encode()) for entry in frame["taxonomy"].values()]
    fixed = {
        "author": template_bytes(AUTHOR_TEMPLATE) + max(descriptions),
        "labeller_L1": template_bytes(LABEL_TEMPLATE) + sum(descriptions),
        "labeller_L2": template_bytes(LABEL_TEMPLATE) + sum(descriptions),
        "fact_inventory": len(FACT_ADDENDUM.encode()) + len(evaluator.SOURCE_FACT_PROMPT.encode()),
        "oracle": template_bytes(ORACLE_TEMPLATE) + max(descriptions),
        "editor": template_bytes(EDITOR_BASE) + core // 2,  # off/on average
        "preservation_auditor": len(evaluator.COUNTERPART_AUDIT_PROMPT.encode()),
    }
    docs = {"author": 0, "preservation_auditor": 3}  # audit: source + output + inventory (~one more doc)
    low = high = 0
    for _, role, _ in pc.planned_slots(spec, tranche):
        count = docs.get(role, 1)
        low += fixed[role] + count * DOC_BYTES[0]
        high += fixed[role] + count * DOC_BYTES[1]
    return {"tranche": tranche, "basis": "approximate: bytes/4.5 to bytes/2.5; no tokenizer, no model call",
            "input_bytes": [low, high], "input_tokens_approx": [int(low / 4.5), int(high / 2.5)],
            "visible_output_tokens": "spec §7 ranges; not re-estimated here",
            "reasoning_tokens": "unknown: not observable offline, may dominate cost",
            "spec_unit_high_estimate_tokens": pc.UNIT_HIGH_ESTIMATE_TOKENS}


SHORTAGE_OPTIONS = [
    {"option": "human-L2", "roles": {"labeller_L2": {"kind": "human", "labeller_id": "OWNER:"}},
     "cost": "adds human labels for 6 texts (within the §6 2.2-4.3 h tranche-1 estimate); owner writes the roster",
     "recommended": True},
    {"option": "fourth-provider", "roles": {"labeller_L2": "OWNER: model_id, family, credential_ref"},
     "cost": "a fourth provider account and credential reference the owner holds; none is configured locally",
     "recommended": False},
    {"option": "other-oracle-family", "roles": {},
     "cost": "infeasible with three local families: editor, oracle, L1 and L2 must be four distinct families "
             "(labellers differ from each other, the oracle and the editor; the oracle differs from the editor), "
             "so moving the oracle still needs a fourth family",
     "recommended": False},
]


def proposed_roles(option: str) -> dict[str, Any]:
    """Proposed, not authorized. Model IDs marked UNCONFIRMED are not verified as available."""

    def model(model_id: str, family: str, effort: str, ref: str) -> dict[str, str]:
        return {"kind": "model", "model_id": model_id, "family": family, "reasoning_effort": effort,
                "credential_ref": ref}

    roles = {
        "author": model("claude-opus-5-5", "anthropic", "high", "env:ANTHROPIC_API_KEY"),
        "labeller_L1": model("UNCONFIRMED-gemini-cli-default", "google", "default", "env:GEMINI_API_KEY"),
        "labeller_L2": model("OWNER-DECISION", "OWNER-DECISION", "OWNER-DECISION", "env:OWNER_DECISION"),
        "fact_inventory": model("claude-sonnet-5-5", "anthropic", "medium", "env:ANTHROPIC_API_KEY"),
        "oracle": model("claude-opus-5-5", "anthropic", "high", "env:ANTHROPIC_API_KEY"),
        "editor": model("UNCONFIRMED-gpt-6-luna", "openai", "medium", "env:OPENAI_API_KEY"),
        "preservation_auditor": model("claude-opus-5-5", "anthropic", "high", "env:ANTHROPIC_API_KEY"),
    }
    if option == "human-L2":
        roles["labeller_L2"] = {"kind": "human", "labeller_id": "human-L2"}
    elif option == "three-local-families":
        roles["labeller_L2"] = model("claude-sonnet-5-5", "anthropic", "medium", "env:ANTHROPIC_API_KEY")
    return roles


def owner_packet(spec: dict[str, Any], frame: dict[str, Any], evaluator: ModuleType, tranche: int) -> dict[str, Any]:
    plan = call_plan(spec, tranche)
    return {
        "schema": "pilot-owner-intake/1", "status": "UNSIGNED PROPOSAL - not an authorization", "live_ready": False,
        "live_blockers": [
            "owner signature, approval and every OWNER: field are empty (validate_auth refuses owner_field_unfilled)",
            "labeller family shortage: an owner choice among shortage_options is required",
            ("no owner-held append-only ledger anchor: only toy-file: exists and it is never live-ready "
             "(anchor_path refuses any other backend with trusted_anchor_unavailable)"),
            "no call executor exists; prompts and validators here make no call",
            "model availability unconfirmed for UNCONFIRMED-* ids",
        ],
        "tranche": tranche, "cells": spec["cell_schedule"][str(tranche)],
        "planned_calls": plan["planned_calls"], "call_cap": plan["call_cap"], "retry_reserve": plan["retry_reserve"],
        "unit_calls": plan["unit_calls"], "hidden_calls": 0,
        "proposed_roles": proposed_roles("human-L2"),
        "shortage_options": SHORTAGE_OPTIONS,
        "proposed_output_root": (pc.PILOT_ROOT / f"tranche-{tranche}").as_posix(),
        "labor_estimate_hours": "2.2-4.3 (spec §6 assumption, replaced by observed minutes)",
        "token_estimate": estimate(spec, frame, evaluator, tranche),
        "anchor_prerequisite": "the owner provides and holds an append-only anchor outside the operator root "
                               "(for example a signed tag in an owner-only repository or WORM storage); a backend "
                               "for it is separate developer work; not solved here",
        "owner_decisions": ["labeller_L2: human roster, fourth provider, or decline the tranche",
                            "confirm or replace every proposed model_id, family and reasoning effort",
                            "credential references (env:/keychain:/op:/file:), never values",
                            "output root (proposed above)", "human_labelling mode: human or model-consensus",
                            "labor budget hours", "token ceiling (input and output)", "trusted anchor backend",
                            "signature and date"],
        "authorization_template": pc.authorization_template(spec, frame, tranche),
    }


# --- CLI ---------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("templates", "call-plan", "estimate", "owner-packet", "validate-evidence"):
        sub = commands.add_parser(name)
        sub.add_argument("--frozen", type=Path, required=True)
        if name in ("call-plan", "estimate", "owner-packet"):
            sub.add_argument("--tranche", type=int, required=True)
        if name == "validate-evidence":
            sub.add_argument("--kind", required=True)
            sub.add_argument("--documents", type=Path, required=True)
            sub.add_argument("--document-id", required=True)
            sub.add_argument("--response", type=Path, required=True)
            sub.add_argument("--target")
    args = parser.parse_args(argv)
    try:
        frame = cc.load_frozen(args.frozen)
        evaluator = load_evaluator(args.frozen)
        spec = pc.load_pilot_spec()
        if args.command == "templates":
            result: Any = {"budgets": check_budgets(), "roles": ROLE_TEMPLATE,
                           "evaluator_sha256": EVALUATOR_SHA256}
        elif args.command == "validate-evidence":
            registry = pc._parse(pc._read_bytes(args.documents), str(args.documents))
            result = validate_evidence(args.kind, pc._read_bytes(args.response), registry, args.document_id, frame,
                                       evaluator, args.target)
        else:
            tranche = pc.check_tranche(spec, args.tranche)
            check_budgets()
            result = (call_plan(spec, tranche) if args.command == "call-plan"
                      else estimate(spec, frame, evaluator, tranche) if args.command == "estimate"
                      else owner_packet(spec, frame, evaluator, tranche))
    except (ContractError, TypeError, KeyError, AttributeError, ValueError) as error:
        if not isinstance(error, ContractError):
            error = ContractError("malformed_input", f"{type(error).__name__}: {error}")
        print(f"REFUSE {error}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(pc.render(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
