#!/usr/bin/env python3
"""Offline production adapter for SC-DEVWRITER-FEASIBILITY-PILOT v1.3.

This adapter enforces the accepted pilot contract (`feasibility-pilot-v1.3.json`)
at the CLI that a pilot operator runs. It reuses the fail-closed parsing, frozen
frame, roster and blind-return checks of ``tools/corpus_contract.py`` and leaves
that v1.2 tool unchanged. It makes no model or network call and never writes a
label, a corpus text or an owner record.

Subcommands (every one exits 1 with ``REFUSE <code>`` on a refusal):
  dry-run --tranche N                 reproducible planned-call manifest for tranche N
  authorization-template --tranche N  owner intake record with every OWNER: field empty
  preflight --auth A [--roster R]
            [--release REL --prior-auth A0 --prior-records R0 [--prior-intake-report I0] [--prior-report REP]]
                                      tranche N>1: the prior advance report is recomputed from the ledger
  record-budget --auth A --anchor toy-file:PATH --entry JSON [--init]
            [--release REL --prior-auth A0 --prior-records R0 [--prior-intake-report I0] [--prior-report REP]]
                                      append one attempt or result; --init creates the ledger (tranche 1 only);
                                      tranche N>1 runs the same release recomputation as preflight
  validate-ledger --auth A            hash chain, slots, retries, caps
  validate-intake --auth A --packets P  blind human returns under the output root
  validate-records --auth A --records R
  advance-or-stop --auth A --records R [--intake-report I]
                                      exit 0 gates held, 2 stop, 1 refusal/unknown

Every subcommand takes ``--frozen DIR`` (from ``corpus_contract.py materialize-frozen``)
and ``--root DIR`` (default: the repository root; the pilot root and ledger live
at ``ROOT/.temp/STORY-261005-3o3qnu/pilot``).

The ledger head is checked against an external continuity anchor before any
append. The only anchor backend here is ``toy-file:`` (a file outside ``--root``);
it is a test interface, not a trusted anchor, and every report says so.

What a pass proves: the records satisfy the pilot contract encoded here. It does
not prove that any label, verdict, evidence span or usage figure is true.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import corpus_contract as cc
from tools.corpus_contract import ContractError, closed, load_strict, sha256_bytes

PILOT_JSON = cc.SPEC_DIR / "feasibility-pilot-v1.3.json"
PILOT_JSON_SHA256 = "37c14f4e7916e78ecaf355835d3c64a0bd48fd255dfcc9713b8548ae7d8543f9"
PILOT_SPEC_ID = "SC-DEVWRITER-FEASIBILITY-PILOT"
PILOT_ROOT = Path(".temp") / "STORY-261005-3o3qnu" / "pilot"
GENESIS = "0" * 64

# §7 high estimate per unit (input + visible output), excluding reasoning tokens.
UNIT_HIGH_ESTIMATE_TOKENS = 87_917 + 23_200

ADVANCEMENT_INPUTS = (
    "evidence_invalid_rate", "label_target_agreement_rate", "ambiguous_rate", "twin_valid_rate",
    "complete_unit_rate", "observed_tokens_per_unit", "operator_minutes_per_unit", "human_intake_valid",
    "projected_next_tranche_calls", "owner_release_record",
)
ROLES = ("author", "labeller_L1", "labeller_L2", "fact_inventory", "oracle", "editor", "preservation_auditor")
EDITS = ("v-off", "v-on", "t-off", "t-on")
UNIT_SLOTS = (
    [("author", "author")]
    + [(role, text) for role in ("labeller_L1", "labeller_L2", "fact_inventory") for text in ("v", "t")]
    + [("oracle", "src-v"), ("oracle", "src-t")]
    + [("editor", edit) for edit in EDITS]
    + [("oracle", "out-" + edit) for edit in EDITS]
    + [("preservation_auditor", "out-" + edit) for edit in EDITS]
)
REPEAT_SLOTS = (("oracle", "repeat-v"), ("oracle", "repeat-t"))
CONTROL_IDS = ("control-en-1", "control-en-2", "control-ru-1", "control-ru-2")
OUTCOMES = ("ok", "transport_failure", "semantic_failure", "refusal", "quota_stop")
OWNER_PLACEHOLDER = "OWNER:"
CELL = re.compile(r"^(en|ru)-(0[1-9]|1[0-2])$")


def _fraction(text: str) -> Fraction:
    if not isinstance(text, str) or not re.fullmatch(r"\d+/[1-9]\d*", text):
        raise ContractError("pilot_spec_identity", f"not an exact fraction: {text!r}")
    return Fraction(text)


def _count_gate(text: str, rung: int) -> int:
    numerator, denominator = (int(part) for part in text.split("/"))
    if denominator != rung:
        raise ContractError("pilot_spec_identity", f"unit gate {text} for rung {rung}")
    return numerator


# --- frozen pilot spec ----------------------------------------------------


def load_pilot_spec() -> dict[str, Any]:
    """Load the accepted v1.3 contract by digest and derive the call plan from it."""

    try:
        data = PILOT_JSON.read_bytes()
    except OSError as error:
        raise ContractError("unreadable", f"{PILOT_JSON}: {error.strerror}") from None
    if sha256_bytes(data) != PILOT_JSON_SHA256:
        raise ContractError("pilot_spec_hash_mismatch", str(PILOT_JSON))
    spec = load_strict(PILOT_JSON)
    ramp = spec["ramp"]
    calls = spec["unit"]["calls"]
    derived = {"author": 1, "label_L1": 2, "label_L2": 2, "fact_inventory": 2, "oracle_source": 2, "editor": 4,
               "oracle_output": 4, "preservation_audit": 4}
    if (spec["spec_id"], spec["version"]) != (PILOT_SPEC_ID, "1.3") or spec["live_calls_authorized"] is not False \
            or ramp["automatic_release"] is not False or spec["replacements_per_unit"] != 0 \
            or spec["transport_retries_per_call"] != 1 or calls != derived or len(UNIT_SLOTS) != sum(derived.values()) \
            or tuple(spec["advancement"]["inputs"]) != ADVANCEMENT_INPUTS \
            or spec["fixed_blocks"]["1"] != {"oracle_repeat_source": 2 * len(spec["cell_schedule"]["1"]),
                                             "preservation_controls": len(CONTROL_IDS)} \
            or sum(ramp["tranche_caps"]) != ramp["total_cap"] \
            or [len(spec["cell_schedule"][str(t)]) for t in range(1, ramp["max_rung"] + 1)] != ramp["rungs"]:
        raise ContractError("pilot_spec_identity", "accepted v1.3 contract does not match this adapter")
    if spec["supersedes_as_execution_proposal"]["json_sha256"] != cc.PREREG_JSON_SHA256:
        raise ContractError("pilot_spec_identity", "v1.2 digest binding")
    return spec


def planned_slots(spec: dict[str, Any], tranche: int) -> list[tuple[str, str, str]]:
    """Every (unit, role, slot) a tranche may attempt. Nothing outside this list is admitted."""

    cells = spec["cell_schedule"][str(tranche)]
    slots = [(cell, role, slot) for cell in cells for role, slot in UNIT_SLOTS]
    if spec["fixed_blocks"][str(tranche)]:
        slots += [(cell, role, slot) for cell in cells for role, slot in REPEAT_SLOTS]
        slots += [("fixed", "preservation_auditor", control) for control in CONTROL_IDS]
    return slots


def tranche_cap(spec: dict[str, Any], tranche: int) -> int:
    return spec["ramp"]["tranche_caps"][tranche - 1]


def check_tranche(spec: dict[str, Any], tranche: Any) -> int:
    if not isinstance(tranche, int) or isinstance(tranche, bool) or not 1 <= tranche <= spec["ramp"]["max_rung"]:
        raise ContractError("unknown_tranche", repr(tranche))
    return tranche


def pilot_root(root: Path) -> Path:
    return root / PILOT_ROOT


def ledger_path(root: Path) -> Path:
    return pilot_root(root) / "ledger.jsonl"


# --- owner authorization --------------------------------------------------


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for item in value.values() for s in _strings(item)]
    if isinstance(value, list):
        return [s for item in value for s in _strings(item)]
    return []


def _positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def validate_auth(auth: Any, spec: dict[str, Any], frame: dict[str, Any]) -> dict[str, Any]:
    closed(auth, {"schema", "spec_id", "spec_sha256", "tranche", "cells", "call_cap", "core_sha256",
                  "taxonomy_sha256", "roles", "output_root", "human_labelling", "labor_budget_hours",
                  "token_ceiling", "approved_by", "approved_at", "signature"}, set(), "pilot authorization")
    if any(OWNER_PLACEHOLDER in text for text in _strings(auth)):
        raise ContractError("owner_field_unfilled", "an OWNER: placeholder is still present")
    if auth["schema"] != "pilot-authorization/1" or auth["spec_id"] != PILOT_SPEC_ID:
        raise ContractError("authorization_scope", f"{auth['schema']!r} {auth['spec_id']!r}")
    if auth["spec_sha256"] != PILOT_JSON_SHA256:
        raise ContractError("authorization_spec_mismatch", repr(auth["spec_sha256"]))
    if auth["core_sha256"] != frame["hashes"]["CORE.md"] or auth["taxonomy_sha256"] != frame["hashes"]["taxonomy.json"]:
        raise ContractError("authorization_core_mismatch", "core or taxonomy hash")
    tranche = check_tranche(spec, auth["tranche"])
    if auth["cells"] != spec["cell_schedule"][str(tranche)]:
        raise ContractError("authorization_cells_mismatch", repr(auth["cells"]))
    if not _positive_int(auth["call_cap"]) or auth["call_cap"] != tranche_cap(spec, tranche):
        raise ContractError("authorization_cap_mismatch", repr(auth["call_cap"]))
    validate_roles(auth["roles"], auth["human_labelling"])
    expected_root = (PILOT_ROOT / f"tranche-{tranche}").as_posix()
    if not isinstance(auth["output_root"], str) or auth["output_root"].rstrip("/") != expected_root:
        raise ContractError("output_root_not_isolated", f"{auth['output_root']!r} (want {expected_root})")
    human = auth["human_labelling"]
    if not isinstance(human, dict) or human.get("mode") not in ("human", "model-consensus"):
        raise ContractError("human_labelling_decision_missing", repr(human))
    if human["mode"] == "human":
        closed(human, {"mode", "roster_sha256", "window_closes_at"}, set(), "human_labelling")
    else:
        closed(human, {"mode", "owner_acknowledges_label"}, set(), "human_labelling")
        if human["owner_acknowledges_label"] != "agreement with model consensus":
            raise ContractError("model_consensus_not_acknowledged", repr(human["owner_acknowledges_label"]))
    hours = auth["labor_budget_hours"]
    if isinstance(hours, bool) or not isinstance(hours, (int, float)) or not 0 < hours < 1000:
        raise ContractError("labor_budget_invalid", repr(hours))
    ceiling = closed(auth["token_ceiling"], {"input_tokens", "output_tokens"}, set(), "token_ceiling")
    if not all(_positive_int(value) for value in ceiling.values()):
        raise ContractError("token_ceiling_invalid", repr(ceiling))
    if not isinstance(auth["approved_at"], str) or not cc.ISO_TS.match(auth["approved_at"]):
        raise ContractError("bad_timestamp", repr(auth["approved_at"]))
    if auth["approved_by"] != "owner" or not isinstance(auth["signature"], str) or not auth["signature"].strip():
        raise ContractError("authorization_not_owner", repr(auth["approved_by"]))
    return auth


def validate_roles(roles: Any, human: Any) -> None:
    closed(roles, set(ROLES), set(), "roles")
    families = {}
    for name in ROLES:
        role = roles[name]
        if name == "labeller_L2" and isinstance(role, dict) and role.get("kind") == "human":
            closed(role, {"kind", "labeller_id"}, set(), name)
            if not isinstance(human, dict) or human.get("mode") != "human":
                raise ContractError("human_labeller_without_roster", name)
            families[name] = "human"
            continue
        closed(role, {"kind", "model_id", "family", "reasoning_effort", "credential_ref"}, set(), name)
        if role["kind"] != "model" or not all(isinstance(role[f], str) and role[f].strip() for f in role):
            raise ContractError("authorization_role_incomplete", name)
        if cc.SECRET_SHAPES.search(json.dumps(role)) or not cc.CREDENTIAL_REF.match(role["credential_ref"]):
            raise ContractError("credential_value_not_reference", name)
        families[name] = role["family"]
    if families["labeller_L1"] == families["labeller_L2"]:
        raise ContractError("labellers_not_independent", families["labeller_L1"])
    for labeller in ("labeller_L1", "labeller_L2"):
        if families[labeller] in (families["oracle"], families["editor"]):
            raise ContractError("labeller_family_collides", labeller)
    for judge in ("oracle", "preservation_auditor"):
        if families[judge] == families["editor"]:
            raise ContractError("judge_family_collides_with_editor", judge)


def load_auth(path: Path, spec: dict[str, Any], frame: dict[str, Any]) -> dict[str, Any]:
    if not path.is_file():
        raise ContractError("authorization_missing", str(path))
    return validate_auth(load_strict(path), spec, frame)


def _parse(data: bytes, where: str) -> Any:
    try:
        return json.loads(data, object_pairs_hook=cc._reject_duplicates)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ContractError("malformed_json", f"{where}: {error}") from None


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise ContractError("unreadable", f"{path}: {error.strerror}") from None


def render(result: Any) -> bytes:
    """The exact bytes the CLI prints, so an owner can hash the advance-or-stop stdout."""

    return (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def recompute_prior_report(args: argparse.Namespace, spec: dict[str, Any], frame: dict[str, Any],
                           tranche: int) -> dict[str, Any]:
    """Re-run the tranche k gates over the ledger prefix the tranche k records are bound to."""

    if args.prior_auth is None or args.prior_records is None:
        raise ContractError("release_evidence_missing", "tranche k authorization and records are required")
    prior_auth = load_auth(args.prior_auth, spec, frame)
    if prior_auth["tranche"] != tranche - 1:
        raise ContractError("release_scope", f"prior authorization is tranche {prior_auth['tranche']}")
    records = load_strict(args.prior_records)
    if not isinstance(records, dict) or not isinstance(records.get("ledger_sha256"), str):
        raise ContractError("bad_field_type", "prior records ledger_sha256")
    lines = read_ledger(args.root)
    full = replay_ledger(lines, prior_auth, spec)
    data, prefix = b"", None
    for number in range(len(lines) + 1):
        if sha256_bytes(data) == records["ledger_sha256"]:
            prefix = number
            break
        if number < len(lines):
            data += (lines[number] + "\n").encode("utf-8")
    if prefix is None:
        raise ContractError("records_ledger_mismatch", "prior records are not bound to a prefix of this ledger")
    for call_id, entry in full["attempts"].items():
        later = [entry["seq"]] + ([full["results"][call_id]["seq"]] if call_id in full["results"] else [])
        if entry["tranche"] == tranche - 1 and max(later) > prefix:
            raise ContractError("prior_tranche_extended", f"tranche {tranche - 1} entries after the bound prefix")
    state = replay_ledger(lines[:prefix], prior_auth, spec)
    records = validate_records(records, prior_auth, spec, state, data)
    if prior_auth["human_labelling"]["mode"] == "human" and args.prior_intake_report is None:
        raise ContractError("intake_report_missing", "prior tranche used human labelling")
    intake = _read_bytes(args.prior_intake_report) if args.prior_intake_report else None
    return advance(prior_auth, spec, state, records, intake)


def validate_release(release: Any, spec: dict[str, Any], tranche: int, report: dict[str, Any]) -> None:
    """The owner record that releases `tranche`, checked against the recomputed prior report only."""

    closed(release, {"schema", "spec_sha256", "from_tranche", "to_tranche", "advance_report_sha256",
                     "cited_observed_tokens_per_unit", "cited_operator_minutes", "token_overrun_accepted",
                     "approved_by", "approved_at", "signature"}, set(), "release")
    if any(OWNER_PLACEHOLDER in text for text in _strings(release)):
        raise ContractError("owner_field_unfilled", "release")
    if release["schema"] != "pilot-release/1" or release["spec_sha256"] != PILOT_JSON_SHA256 \
            or release["to_tranche"] != tranche or release["from_tranche"] != tranche - 1:
        raise ContractError("release_scope", repr((release["from_tranche"], release["to_tranche"])))
    report_bytes = render(report)
    if release["advance_report_sha256"] != sha256_bytes(report_bytes):
        raise ContractError("release_not_bound_to_report", "advance report digest")
    metrics = report["metrics"]
    if release["cited_observed_tokens_per_unit"] != metrics["observed_tokens_per_unit"] \
            or release["cited_operator_minutes"] != metrics["operator_minutes_total"]:
        raise ContractError("release_cites_wrong_evidence", "observed cost or labor")
    if release["token_overrun_accepted"] is True and metrics["observed_tokens_per_unit"] is None:
        raise ContractError("token_overrun_unobserved", "an unreported token figure cannot be accepted")
    if report["eligible_for_owner_release"] is not True:
        overrun_only = report["failed_gates"] == ["observed_tokens_per_unit"] and not report["unreliable_triggers"]
        if not (overrun_only and release["token_overrun_accepted"] is True):
            raise ContractError("release_without_held_gates", repr(report["failed_gates"]))
    if release["approved_by"] != "owner" or not isinstance(release["signature"], str) \
            or not release["signature"].strip() or not cc.ISO_TS.match(str(release["approved_at"])):
        raise ContractError("authorization_not_owner", "release")


def check_release(args: argparse.Namespace, spec: dict[str, Any], frame: dict[str, Any],
                  auth: dict[str, Any]) -> None:
    """Tranche N>1: the owner release must bind the prior report recomputed from the ledger, never a cited copy."""

    tranche = auth["tranche"]
    if tranche > 1:
        if args.release is None:
            raise ContractError("release_missing", f"tranche {tranche} needs an owner release record")
        recomputed = recompute_prior_report(args, spec, frame, tranche)
        if args.prior_report is not None and _read_bytes(args.prior_report) != render(recomputed):
            raise ContractError("release_report_not_recomputed", "the cited report differs from the ledger")
        validate_release(load_strict(args.release), spec, tranche, recomputed)


def preflight(args: argparse.Namespace, spec: dict[str, Any], frame: dict[str, Any]) -> dict[str, Any]:
    auth = load_auth(args.auth, spec, frame)
    tranche = auth["tranche"]
    lines = read_anchored_ledger(args)
    check_release(args, spec, frame, auth)
    if auth["human_labelling"]["mode"] == "human":
        if args.roster is None:
            raise ContractError("roster_missing", "human labelling selected")
        roles = cc.validate_roster(load_strict(args.roster), auth, _read_bytes(args.roster))
        human_l2 = auth["roles"]["labeller_L2"]
        if human_l2.get("kind") == "human" and human_l2["labeller_id"] not in roles:
            raise ContractError("human_labeller_not_in_roster", human_l2["labeller_id"])
    out = args.root / auth["output_root"]
    if out.exists() and any(out.iterdir()):
        raise ContractError("output_root_not_empty", str(out))
    state = replay_ledger(lines, auth, spec)
    return {"tranche": tranche, "call_cap": auth["call_cap"], "planned_calls": len(planned_slots(spec, tranche)),
            "ledger_attempts_total": state["total"], "mode": auth["human_labelling"]["mode"],
            "anchor_trust": ANCHOR_TRUST, "live_calls_made": 0}


# --- append-only ledger ---------------------------------------------------


def read_ledger(root: Path) -> list[str]:
    path = ledger_path(root)
    if not path.exists():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ContractError("unreadable", f"{path}: {error}") from None
    if text and not text.endswith("\n"):
        raise ContractError("ledger_truncated", str(path))
    return text.splitlines()


# --- external continuity anchor --------------------------------------------
#
# The ledger lives under the operator-controlled root, so the file alone cannot prove
# that no spent attempt was erased. The anchor records the last known head (seq and
# line digest) outside that root; the ledger must extend it. A missing anchor is never
# a genesis one. Only the toy file backend exists: it detects a deleted, truncated or
# rewritten ledger, but whoever controls the anchor file can reset it, so it proves no
# tamper resistance. Live use needs an owner-held append-only backend behind this interface.

ANCHOR_SCHEMA = "pilot-ledger-anchor/1"
ANCHOR_TRUST = "toy-untrusted: not an owner-held anchor; not valid for live use"


def anchor_path(spec_text: Any, root: Path) -> Path:
    if not isinstance(spec_text, str) or not spec_text.startswith("toy-file:"):
        raise ContractError("trusted_anchor_unavailable", f"{spec_text!r}: no trusted anchor backend is configured")
    path = Path(spec_text[len("toy-file:"):]).resolve()
    if path.is_relative_to(root.resolve()):
        raise ContractError("anchor_inside_operator_root", str(path))
    return path


def read_anchor(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ContractError("anchor_missing", f"{path}: ledger continuity is unknown")
    anchor = closed(_parse(_read_bytes(path), str(path)), {"schema", "seq", "head_sha256"}, set(), "anchor")
    seq, head = anchor["seq"], anchor["head_sha256"]
    if anchor["schema"] != ANCHOR_SCHEMA or isinstance(seq, bool) or not isinstance(seq, int) or seq < 0 \
            or not isinstance(head, str) or not re.fullmatch(r"[0-9a-f]{64}", head) or (seq == 0) != (head == GENESIS):
        raise ContractError("anchor_malformed", str(path))
    return anchor


def check_continuity(lines: list[str], anchor: dict[str, Any]) -> None:
    """The ledger must contain the anchored head at the anchored seq; anything shorter or different is refused."""

    seq = anchor["seq"]
    head = GENESIS if seq == 0 else (sha256_bytes(lines[seq - 1].encode("utf-8")) if len(lines) >= seq else None)
    if head != anchor["head_sha256"]:
        raise ContractError("ledger_continuity_mismatch", f"ledger does not extend anchored seq {seq}")


def read_anchored_ledger(args: argparse.Namespace) -> list[str]:
    lines = read_ledger(args.root)
    check_continuity(lines, read_anchor(anchor_path(args.anchor, args.root)))
    return lines


def advance_anchor(args: argparse.Namespace, seq: int, head: str) -> None:
    path = anchor_path(args.anchor, args.root)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps({"schema": ANCHOR_SCHEMA, "seq": seq, "head_sha256": head}) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def _usage(usage: Any, where: str) -> dict[str, Any]:
    closed(usage, {"input_tokens", "output_tokens", "reasoning_tokens"}, set(), where)
    for value in usage.values():
        if value != "not_reported" and not (isinstance(value, int) and not isinstance(value, bool) and value >= 0):
            raise ContractError("bad_usage", where)
    return usage


def _ids(entry: dict[str, Any], fields: tuple[str, ...], where: str) -> None:
    """Identifier fields are non-empty strings, checked before any lookup can hash them."""

    for field in fields:
        if field in entry and (not isinstance(entry[field], str) or not entry[field]):
            raise ContractError("bad_field_type", f"{where}: {field}")


def replay_ledger(lines: list[str], auth: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    """Replay the hash-chained ledger. Every attempt, retries included, counts against both caps."""

    tranche = auth["tranche"]
    allowed = {t: set(planned_slots(spec, t)) for t in range(1, spec["ramp"]["max_rung"] + 1)}
    attempts: dict[str, dict[str, Any]] = {}
    results: dict[str, dict[str, Any]] = {}
    slot_attempts: dict[tuple, list[str]] = {}
    per_tranche: dict[int, int] = {}
    blocked: set[int] = set()
    previous = GENESIS
    for number, line in enumerate(lines, 1):
        where = f"ledger line {number}"
        try:
            entry = json.loads(line, object_pairs_hook=cc._reject_duplicates)
        except json.JSONDecodeError as error:
            raise ContractError("malformed_json", f"{where}: {error.msg}") from None
        if not isinstance(entry, dict) or entry.get("seq") != number or entry.get("prev_sha256") != previous:
            raise ContractError("ledger_chain_broken", where)
        previous = sha256_bytes(line.encode("utf-8"))
        if entry.get("type") == "attempt":
            closed(entry, {"seq", "prev_sha256", "type", "call_id", "tranche", "unit", "role", "slot", "model_id",
                           "reasoning_effort", "started_at"}, {"retry_of"}, where)
            _ids(entry, ("call_id", "unit", "role", "slot", "model_id", "reasoning_effort", "retry_of"), where)
            if entry["call_id"] in attempts:
                raise ContractError("duplicate_call_id", repr(entry["call_id"]))
            t = check_tranche(spec, entry["tranche"])
            key = (entry["unit"], entry["role"], entry["slot"])
            if key not in allowed[t]:
                raise ContractError("slot_not_planned", f"{where}: {key}")
            if t in blocked:
                raise ContractError("tranche_blocked", f"{where}: quota stop recorded for tranche {t}")
            if t == tranche:
                role = auth["roles"][entry["role"]]
                if role.get("kind") != "model" or (role["model_id"], role["reasoning_effort"]) \
                        != (entry["model_id"], entry["reasoning_effort"]):
                    raise ContractError("unauthorized_model", f"{where}: {entry['model_id']}")
            if not isinstance(entry["started_at"], str) or not cc.ISO_TS.match(entry["started_at"]):
                raise ContractError("bad_timestamp", where)
            prior = slot_attempts.setdefault((t, *key), [])
            if "retry_of" in entry:
                original = attempts.get(entry["retry_of"])
                outcome = results.get(entry["retry_of"], {}).get("outcome")
                if original is None or outcome != "transport_failure" or "retry_of" in original \
                        or prior[-1:] != [entry["retry_of"]]:
                    raise ContractError("retry_not_allowed", where)
            elif prior:
                raise ContractError("slot_already_attempted", f"{where}: no reroll or replacement of {key}")
            prior.append(entry["call_id"])
            attempts[entry["call_id"]] = entry
            per_tranche[t] = per_tranche.get(t, 0) + 1
            if per_tranche[t] > tranche_cap(spec, t):
                raise ContractError("call_cap_exceeded", f"{where}: tranche {t}")
            if len(attempts) > spec["ramp"]["total_cap"]:
                raise ContractError("global_cap_exceeded", where)
        elif entry.get("type") == "result":
            closed(entry, {"seq", "prev_sha256", "type", "call_id", "outcome", "usage", "latency_ms", "ended_at"},
                   set(), where)
            _ids(entry, ("call_id", "outcome"), where)
            if entry["call_id"] not in attempts or entry["call_id"] in results:
                raise ContractError("result_without_open_attempt", repr(entry["call_id"]))
            if entry["outcome"] not in OUTCOMES:
                raise ContractError("unknown_ledger_value", where)
            _usage(entry["usage"], where)
            if not _positive_int(entry["latency_ms"]) or not isinstance(entry["ended_at"], str) \
                    or not cc.ISO_TS.match(entry["ended_at"]):
                raise ContractError("bad_timing", where)
            results[entry["call_id"]] = entry
            if entry["outcome"] == "quota_stop":
                blocked.add(attempts[entry["call_id"]]["tranche"])
        else:
            raise ContractError("unknown_ledger_value", f"{where}: type")
    return {"attempts": attempts, "results": results, "slot_attempts": slot_attempts, "per_tranche": per_tranche,
            "total": len(attempts), "head": previous, "blocked": blocked}


def tranche_tokens(state: dict[str, Any], tranche: int) -> dict[str, int] | None:
    """Spent tokens, or None when any result did not report them: unknown is never counted as 0."""

    totals = {"input_tokens": 0, "output_tokens": 0}
    for call_id, result in state["results"].items():
        if state["attempts"][call_id]["tranche"] == tranche:
            if "not_reported" in (result["usage"]["input_tokens"], result["usage"]["output_tokens"]):
                return None
            for field in totals:
                totals[field] += result["usage"][field]
    return totals


def record_budget(args: argparse.Namespace, spec: dict[str, Any], frame: dict[str, Any]) -> dict[str, Any]:
    """Append one entry. An attempt is admitted only while both caps and the token ceiling hold."""

    auth = load_auth(args.auth, spec, frame)
    if args.init and auth["tranche"] != 1:
        raise ContractError("ledger_init_scope", "only tranche 1 starts a ledger")
    if args.init and ledger_path(args.root).exists():
        raise ContractError("ledger_already_initialized", str(ledger_path(args.root)))
    lines = read_anchored_ledger(args)
    check_release(args, spec, frame, auth)
    if not lines and not args.init:
        raise ContractError("ledger_missing", "a missing or emptied ledger is never a fresh one; --init starts it")
    state = replay_ledger(lines, auth, spec)
    try:
        entry = json.loads(args.entry, object_pairs_hook=cc._reject_duplicates)
    except json.JSONDecodeError as error:
        raise ContractError("malformed_json", f"entry: {error.msg}") from None
    if not isinstance(entry, dict) or "seq" in entry or "prev_sha256" in entry:
        raise ContractError("entry_shape", "seq and prev_sha256 are assigned by the ledger")
    if entry.get("type") == "attempt":
        if entry.get("tranche") != auth["tranche"]:
            raise ContractError("tranche_not_authorized", repr(entry.get("tranche")))
        used = tranche_tokens(state, auth["tranche"])
        if used is None:
            raise ContractError("token_usage_unknown", "an unreported usage figure blocks token-bounded attempts")
        if any(used[field] >= auth["token_ceiling"][field] for field in used):
            raise ContractError("token_ceiling_reached", repr(used))
    record = {"seq": len(lines) + 1, "prev_sha256": state["head"], **entry}
    line = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    after = replay_ledger(lines + [line], auth, spec)
    path = ledger_path(args.root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    advance_anchor(args, record["seq"], after["head"])
    tranche = auth["tranche"]
    return {"appended_seq": record["seq"], "tranche_attempts": after["per_tranche"].get(tranche, 0),
            "tranche_cap": auth["call_cap"], "global_attempts": after["total"],
            "global_cap": spec["ramp"]["total_cap"], "anchor_trust": ANCHOR_TRUST, "live_calls_made": 0}


# --- tranche records and advancement --------------------------------------


def validate_records(records: Any, auth: dict[str, Any], spec: dict[str, Any], state: dict[str, Any],
                     ledger_bytes: bytes) -> dict[str, Any]:
    """Closed schema. Effect data (on/off verdicts, deltas) has no field and is refused as unknown."""

    tranche = auth["tranche"]
    closed(records, {"schema", "spec_sha256", "tranche", "ledger_sha256", "units", "preservation_controls",
                     "human_intake"}, set(), "records")
    if records["schema"] != "pilot-records/1" or records["spec_sha256"] != PILOT_JSON_SHA256 \
            or records["tranche"] != tranche:
        raise ContractError("records_scope", repr(records["tranche"]))
    if records["ledger_sha256"] != sha256_bytes(ledger_bytes):
        raise ContractError("records_ledger_mismatch", "ledger digest")
    cells = spec["cell_schedule"][str(tranche)]
    units = records["units"]
    if not isinstance(units, dict) or sorted(units) != sorted(cells):
        raise ContractError("records_units_mismatch", repr(sorted(units) if isinstance(units, dict) else units))
    ok_calls = {cid for cid, r in state["results"].items() if r["outcome"] == "ok"
                and state["attempts"][cid]["tranche"] == tranche}
    for cell in cells:
        unit = closed(units[cell], {"evidence", "labels", "twin", "operator_minutes", "human_minutes"}, set(), cell)
        unit_ok = {cid for cid in ok_calls if state["attempts"][cid]["unit"] == cell}
        evidence = unit["evidence"]
        if not isinstance(evidence, dict) or set(evidence) != unit_ok:
            raise ContractError("evidence_calls_mismatch", cell)
        if any(value not in ("valid", "invalid") for value in evidence.values()):
            raise ContractError("unknown_evidence_value", cell)
        closed(unit["labels"], {"v", "t"}, set(), f"{cell} labels")
        for text in ("v", "t"):
            closed(unit["labels"][text], {"L1", "L2"}, set(), f"{cell} {text}")
            for labeller in ("L1", "L2"):
                label = unit["labels"][text][labeller]
                if label is None:
                    continue
                closed(label, {"call_id", "target", "ambiguous"}, set(), f"{cell} {text} {labeller}")
                if not isinstance(label["call_id"], str):
                    raise ContractError("bad_field_type", f"{cell} {text} {labeller} call_id")
                attempt = state["attempts"].get(label["call_id"])
                if label["call_id"] not in unit_ok or attempt["role"] != f"labeller_{labeller}" \
                        or attempt["slot"] != text:
                    raise ContractError("label_not_bound_to_call", f"{cell} {text} {labeller}")
                if not isinstance(label["target"], bool) or not isinstance(label["ambiguous"], bool):
                    raise ContractError("bad_field_type", f"{cell} {text} {labeller}")
        if unit["twin"] not in ("both-labellers", "adjudicated", "invalid"):
            raise ContractError("unknown_twin_value", cell)
        if unit["twin"] == "both-labellers":
            twin = unit["labels"]["t"]
            if any(twin[l] is None or twin[l]["target"] is not False or evidence[twin[l]["call_id"]] != "valid"
                   for l in ("L1", "L2")):
                raise ContractError("twin_validity_unsupported", cell)
        if unit["twin"] == "adjudicated":
            # The frozen return schema has no adjudication record, so no adjudication can be bound offline.
            raise ContractError("twin_adjudication_unbound", f"{cell}: no bound adjudication return exists")
        for field in ("operator_minutes", "human_minutes"):
            value = unit[field]
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ContractError("bad_labor_minutes", f"{cell} {field}")
    controls = records["preservation_controls"]
    want = CONTROL_IDS if spec["fixed_blocks"][str(tranche)] else ()
    if not isinstance(controls, dict) or set(controls) - set(want):
        raise ContractError("preservation_controls_mismatch", repr(controls))
    for control, verdict in controls.items():
        closed(verdict, {"call_id", "verdict"}, set(), control)
        if not isinstance(verdict["call_id"], str):
            raise ContractError("bad_field_type", f"{control} call_id")
        attempt = state["attempts"].get(verdict["call_id"])
        if verdict["call_id"] not in ok_calls or attempt["slot"] != control:
            raise ContractError("control_not_bound_to_call", control)
        if verdict["verdict"] not in ("detected", "missed"):
            raise ContractError("unknown_control_value", control)
    intake = records["human_intake"]
    if auth["human_labelling"]["mode"] == "human":
        closed(intake, {"mode", "intake_report_sha256"}, set(), "human_intake")
    else:
        closed(intake, {"mode"}, set(), "human_intake")
    if intake["mode"] != auth["human_labelling"]["mode"]:
        raise ContractError("human_intake_mode_mismatch", repr(intake["mode"]))
    return records


def _slot_status(state: dict[str, Any], records: dict[str, Any], key: tuple) -> str:
    calls = state["slot_attempts"].get(key, [])
    if not calls or calls[-1] not in state["results"]:
        return "incomplete"
    final = calls[-1]
    outcome = state["results"][final]["outcome"]
    if outcome in ("semantic_failure", "refusal"):
        return "invalid"
    if outcome != "ok":
        return "incomplete"
    unit = key[1]
    if unit == "fixed":
        return "valid"
    return records["units"][unit]["evidence"][final]


def _rate(numerator: int, denominator: int) -> str | None:
    return f"{numerator}/{denominator}" if denominator else None


def advance(auth: dict[str, Any], spec: dict[str, Any], state: dict[str, Any], records: dict[str, Any],
            intake_report: bytes | None) -> dict[str, Any]:
    """Mechanical §8 gates from the 10 allowlisted inputs only. Never releases a tranche."""

    tranche = auth["tranche"]
    gates_spec = spec["advancement"]
    rung = spec["ramp"]["rungs"][tranche - 1]
    cells = spec["cell_schedule"][str(tranche)]
    statuses = {key: _slot_status(state, records, (tranche, *key)) for key in planned_slots(spec, tranche)}
    valid = sum(1 for s in statuses.values() if s == "valid")
    invalid = sum(1 for s in statuses.values() if s == "invalid")
    complete = sum(1 for cell in cells if all(statuses[(cell, r, s)] == "valid" for r, s in UNIT_SLOTS))
    twin_valid = sum(1 for cell in cells if records["units"][cell]["twin"] != "invalid")
    agree = ambiguous = 0
    for cell in cells:
        for text in ("v", "t"):
            l1, l2 = (records["units"][cell]["labels"][text][l] for l in ("L1", "L2"))
            if l1 is None or l2 is None or l1["ambiguous"] or l2["ambiguous"]:
                ambiguous += 1
            if l1 is not None and l2 is not None and l1["target"] == l2["target"]:
                agree += 1
    texts = 2 * len(cells)
    unit_tokens = 0
    tokens_reported = True
    for call_id, attempt in state["attempts"].items():
        if attempt["tranche"] != tranche or attempt["unit"] == "fixed" or attempt["slot"].startswith("repeat-"):
            continue
        usage = state["results"].get(call_id, {}).get("usage")
        if usage is None or "not_reported" in (usage["input_tokens"], usage["output_tokens"]):
            tokens_reported = False
            continue
        unit_tokens += usage["input_tokens"] + usage["output_tokens"]
    tokens_per_unit = Fraction(unit_tokens, len(cells)) if tokens_reported else None
    minutes = sum(records["units"][c]["operator_minutes"] + records["units"][c]["human_minutes"] for c in cells)
    controls = records["preservation_controls"]
    missed = sorted(c for c, v in controls.items() if v["verdict"] == "missed")
    intake_valid = auth["human_labelling"]["mode"] == "model-consensus"
    if auth["human_labelling"]["mode"] == "human" and intake_report is not None:
        report = _parse(intake_report, "intake report")
        intake_valid = records["human_intake"]["intake_report_sha256"] == sha256_bytes(intake_report) \
            and isinstance(report, dict) and report.get("status") == "complete" and report.get("missing") == []
    attempted = sum(1 for key in statuses if state["slot_attempts"].get((tranche, *key)))
    attempts = state["per_tranche"].get(tranche, 0)
    projected = None
    if tranche < spec["ramp"]["max_rung"]:
        next_planned = len(planned_slots(spec, tranche + 1))
        projected = math.ceil(Fraction(next_planned * attempts, attempted)) if attempted else None

    evidence_rate = Fraction(invalid, valid + invalid) if valid + invalid else None
    agreement = Fraction(agree, texts)
    ambiguity = Fraction(ambiguous, texts)
    gates = {
        "evidence_invalid_rate": evidence_rate is not None
        and evidence_rate <= _fraction(gates_spec["evidence_invalid_rate_max"]),
        "label_target_agreement_rate": agreement >= _fraction(gates_spec["label_target_agreement_rate_min"]),
        "ambiguous_rate": ambiguity <= _fraction(gates_spec["ambiguous_rate_max"]),
        "twin_valid_rate": twin_valid >= _count_gate(gates_spec["twin_valid_units_min_per_tranche"][str(tranche)],
                                                     rung),
        "complete_unit_rate": complete >= _count_gate(gates_spec["complete_units_min_per_tranche"][str(tranche)],
                                                      rung),
        "preservation_controls_detected": len(controls) == len(CONTROL_IDS if spec["fixed_blocks"][str(tranche)]
                                                               else ()) and not missed,
        "observed_tokens_per_unit": tokens_per_unit is not None and tokens_per_unit
        <= _fraction(gates_spec["observed_tokens_per_unit_max_factor_of_high_estimate"]) * UNIT_HIGH_ESTIMATE_TOKENS,
        "human_intake_valid": intake_valid,
        "projected_next_tranche_calls": projected is None and tranche == spec["ramp"]["max_rung"]
        or projected is not None and projected <= tranche_cap(spec, tranche + 1),
        "tranche_not_blocked": tranche not in state["blocked"],
    }
    triggers = spec["unreliable_triggers"]
    unreliable = []
    if evidence_rate is not None and evidence_rate > _fraction(triggers["evidence_invalid_rate_gt"]):
        unreliable.append("evidence_invalid_rate")
    if agreement < _fraction(triggers["label_target_agreement_rate_lt"]):
        unreliable.append("label_target_agreement_rate")
    if missed and triggers["preservation_control_missed"]:
        unreliable.append("preservation_control_missed")
    failed = sorted(name for name, held in gates.items() if not held)
    if unreliable:
        outcome = "measurement-unreliable"
    elif failed or tranche < spec["ramp"]["max_rung"]:
        outcome = "inconclusive"
    else:
        outcome = "measurement-feasible"
    return {
        "schema": "pilot-advance-report/1", "spec_sha256": PILOT_JSON_SHA256, "tranche": tranche,
        "inputs_used": list(ADVANCEMENT_INPUTS),
        "metrics": {
            "evidence_invalid_rate": _rate(invalid, valid + invalid),
            "label_target_agreement_rate": _rate(agree, texts), "ambiguous_rate": _rate(ambiguous, texts),
            "twin_valid_units": _rate(twin_valid, rung), "complete_units": _rate(complete, rung),
            "observed_tokens_per_unit": None if tokens_per_unit is None else str(tokens_per_unit),
            "operator_minutes_total": minutes, "operator_minutes_per_unit": str(Fraction(minutes, len(cells))),
            "human_intake_valid": intake_valid, "projected_next_tranche_calls": projected,
            "tranche_attempts": attempts, "preservation_controls_missed": missed,
        },
        "failed_gates": failed, "unreliable_triggers": unreliable, "outcome": outcome,
        "eligible_for_owner_release": not failed and not unreliable and tranche < spec["ramp"]["max_rung"],
        "owner_release_record": "required; this report never releases a tranche",
        "automatic_release": False, "live_calls_made": 0,
    }


# --- dry run and intake ---------------------------------------------------


def dry_run(spec: dict[str, Any], frame: dict[str, Any], tranche: int) -> dict[str, Any]:
    slots = planned_slots(spec, tranche)
    cap = tranche_cap(spec, tranche)
    return {
        "schema": "pilot-dry-run/1", "spec_sha256": PILOT_JSON_SHA256, "prereg_v1_2_sha256": cc.PREREG_JSON_SHA256,
        "core_sha256": frame["hashes"]["CORE.md"], "taxonomy_sha256": frame["hashes"]["taxonomy.json"],
        "tranche": tranche, "cells": spec["cell_schedule"][str(tranche)], "planned_calls": len(slots),
        "call_cap": cap, "retry_reserve": cap - len(slots), "global_cap": spec["ramp"]["total_cap"],
        "output_root": (PILOT_ROOT / f"tranche-{tranche}").as_posix(),
        "ledger": (PILOT_ROOT / "ledger.jsonl").as_posix(),
        "slots": [{"unit": u, "role": r, "slot": s} for u, r, s in slots],
        "live_calls_made": 0,
    }


def authorization_template(spec: dict[str, Any], frame: dict[str, Any], tranche: int) -> dict[str, Any]:
    owner = OWNER_PLACEHOLDER
    model = {"kind": "model", "model_id": owner, "family": owner, "reasoning_effort": owner, "credential_ref": owner}
    return {
        "schema": "pilot-authorization/1", "spec_id": PILOT_SPEC_ID, "spec_sha256": PILOT_JSON_SHA256,
        "tranche": tranche, "cells": spec["cell_schedule"][str(tranche)], "call_cap": tranche_cap(spec, tranche),
        "core_sha256": frame["hashes"]["CORE.md"], "taxonomy_sha256": frame["hashes"]["taxonomy.json"],
        "roles": {name: dict(model) for name in ROLES},
        "output_root": (PILOT_ROOT / f"tranche-{tranche}").as_posix(),
        "human_labelling": {"mode": owner, "roster_sha256": owner, "window_closes_at": owner},
        "labor_budget_hours": owner, "token_ceiling": {"input_tokens": owner, "output_tokens": owner},
        "approved_by": owner, "approved_at": owner, "signature": owner,
    }


# --- CLI ------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name: str, auth: bool = True) -> argparse.ArgumentParser:
        sub = commands.add_parser(name)
        sub.add_argument("--frozen", type=Path, required=True)
        sub.add_argument("--root", type=Path, default=cc.REPOSITORY_ROOT)
        if auth:
            sub.add_argument("--auth", type=Path, required=True)
        return sub

    for name in ("dry-run", "authorization-template"):
        command(name, auth=False).add_argument("--tranche", type=int, required=True)
    pre = command("preflight")
    pre.add_argument("--roster", type=Path)
    budget = command("record-budget")
    for sub in (pre, budget):
        sub.add_argument("--anchor", required=True)
        sub.add_argument("--release", type=Path)
        sub.add_argument("--prior-report", type=Path)
        sub.add_argument("--prior-auth", type=Path)
        sub.add_argument("--prior-records", type=Path)
        sub.add_argument("--prior-intake-report", type=Path)
    budget.add_argument("--entry", required=True)
    budget.add_argument("--init", action="store_true")
    command("validate-ledger")
    intake = command("validate-intake")
    intake.add_argument("--packets", type=Path, required=True)
    for name in ("validate-records", "advance-or-stop"):
        sub = command(name)
        sub.add_argument("--records", type=Path, required=True)
        sub.add_argument("--intake-report", type=Path)
    args = parser.parse_args(argv)
    exit_code = 0
    try:
        frame = cc.load_frozen(args.frozen)
        spec = load_pilot_spec()
        if args.command == "dry-run":
            result: Any = dry_run(spec, frame, check_tranche(spec, args.tranche))
        elif args.command == "authorization-template":
            result = authorization_template(spec, frame, check_tranche(spec, args.tranche))
        elif args.command == "preflight":
            result = preflight(args, spec, frame)
        elif args.command == "record-budget":
            result = record_budget(args, spec, frame)
        else:
            auth = load_auth(args.auth, spec, frame)
            if args.command == "validate-intake":
                out = args.root / auth["output_root"]
                roster_path = out / "labels" / "human" / "roster.json"
                roles = cc.validate_roster(load_strict(roster_path), auth, _read_bytes(roster_path))
                result = cc.collect_returns(out, load_strict(args.packets), roles, frame)
                exit_code = 0 if result["status"] == "complete" else 1
            else:
                lines = read_ledger(args.root)
                state = replay_ledger(lines, auth, spec)
                if args.command == "validate-ledger":
                    tranche = auth["tranche"]
                    result = {"tranche_attempts": state["per_tranche"].get(tranche, 0), "tranche_cap": auth["call_cap"],
                              "global_attempts": state["total"], "global_cap": spec["ramp"]["total_cap"]}
                else:
                    ledger_bytes = "".join(line + "\n" for line in lines).encode("utf-8")
                    records = validate_records(load_strict(args.records), auth, spec, state, ledger_bytes)
                    result = {"records": "valid", "tranche": auth["tranche"]}
                    if args.command == "advance-or-stop":
                        if auth["human_labelling"]["mode"] == "human" and args.intake_report is None:
                            raise ContractError("intake_report_missing", "human labelling selected")
                        report = _read_bytes(args.intake_report) if args.intake_report else None
                        result = advance(auth, spec, state, records, report)
                        exit_code = 0 if not result["failed_gates"] and not result["unreliable_triggers"] else 2
    except (ContractError, TypeError, KeyError, AttributeError, ValueError) as error:
        if not isinstance(error, ContractError):
            # Backstop: a malformed value that slipped past a typed check is a refusal, never a traceback.
            error = ContractError("malformed_input", f"{type(error).__name__}: {error}")
        if getattr(args, "command", None) == "advance-or-stop":
            print(json.dumps({"outcome": "unknown", "refusal": error.code}, indent=2))
        print(f"REFUSE {error}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(render(result))
    sys.stdout.flush()
    print("OK" if exit_code == 0 else "STOP", file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
