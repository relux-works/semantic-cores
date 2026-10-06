#!/usr/bin/env python3
"""Offline dry-run executor for SC-DEVWRITER-FEASIBILITY-PILOT v1.3 (tranche 1 only).

One command drives the accepted tools end to end on explicitly toy fixtures:
for every slot of the 73-call tranche-1 manifest (3 units x 21 calls, 6 oracle
repeats, 4 preservation controls; cap 100) it

  1. builds the prompt with ``pilot_prompts.build_prompt`` /
     ``build_output_oracle_prompt`` (blindness asserted there),
  2. records the budget attempt with ``pilot_contract.record_budget`` (caps,
     token ceiling, slot plan, retry rules, toy continuity anchor),
  3. only then asks a deterministic simulated transport for a response,
  4. records the result and validates the response with
     ``pilot_prompts.validate_evidence``; a refused response stays invalid and
     is never rerolled; a transport failure gets the one allowed retry, which
     counts against the cap,
  5. builds tranche records and runs ``validate_records`` and ``advance``.

There is no live transport. ``--live`` is always refused, and the toy authority
(toy signature, ``toy-file:`` anchor, simulated transport) is never live-ready.
Simulated token figures are byte estimates labeled ``simulated-not-observed``.
Preservation-control verdicts are parsed from the auditor responses (``missed``
propagates; an unparseable verdict leaves the control not evaluated), and the
accepted ``advance`` report is re-labeled as a synthetic simulation that is
never eligible for owner release: no simulated figure appears under an
``observed`` label.

Subcommands (exit 1 with ``REFUSE <code>`` on a refusal):
  run --workdir DIR [--scenario valid|faults] [--token-ceiling-input N] [--live]
  owner-packet      unsigned owner decision packet for live tranche 1

Stated bounds: the preservation auditor has no accepted prompt builder that
works without a frozen evaluator manifest, so auditor prompts are not built and
auditor/author/editor responses get only a well-formedness check, not evidence
binding. A pass proves the wiring and ordering, not any verdict.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import corpus_contract as cc
from tools import pilot_contract as pc
from tools import pilot_prompts as pp
from tools.corpus_contract import ContractError, sha256_bytes

TRANCHE = 1
SALT = "pilot"
TOY_SIGNATURE = "TOY-NOT-AN-OWNER-SIGNATURE"
USAGE_SOURCE = "simulated-not-observed: bytes/4 estimate from a deterministic fake transport"
SUBJECTS = {"en-01": "cache", "ru-05": "queue", "en-11": "index"}
TIMESTAMP = "2026-10-06T00:00:00Z"
# Toy faults: (unit, role, slot) -> kind. Each exercises one accepted refusal through the executor.
FAULTS = {
    ("en-01", "oracle", "src-v"): "transport_then_ok",
    ("ru-05", "oracle", "src-v"): "quote_not_in_document",
    ("ru-05", "labeller_L1", "t"): "document_sha_mismatch",
    ("en-11", "fact_inventory", "v"): "wrong_document",
    ("en-11", "oracle", "out-v-on"): "malformed",
}
VALIDATED_KINDS = {"labeller_L1": "labels", "labeller_L2": "labels", "fact_inventory": "facts", "oracle": "oracle"}


# --- toy fixtures -------------------------------------------------------------


def toy_unit(cell: str) -> dict[str, Any]:
    subject = SUBJECTS[cell]
    base = (f"# Toy {subject} rollout\n\nThe team moved the {subject} to 3 regions. "
            f"Latency fell to 80 ms.\n")
    return {"cell": cell, "language": cell[:2], "violating_text": base + "Overall it went fine.\n",
            "compliant_text": base + "Users now wait less on login.\n",
            "violation_note": "TOY: the closing sentence is vague."}


def toy_output(source: str, condition: str) -> str:
    return source.replace("The team", "Our team" if condition == "on" else "The whole team")


def toy_authorization(spec: dict[str, Any], frame: dict[str, Any], ceiling: dict[str, int]) -> dict[str, Any]:
    """A toy authority: valid shape for the adapter, never an owner record, never live-ready."""

    auth = pc.authorization_template(spec, frame, TRANCHE)
    families = {"author": "toy-a", "labeller_L1": "toy-b", "labeller_L2": "toy-c", "fact_inventory": "toy-a",
                "oracle": "toy-o", "editor": "toy-e", "preservation_auditor": "toy-o"}
    auth["roles"] = {role: {"kind": "model", "model_id": f"toy-{role}", "family": family, "reasoning_effort": "toy",
                            "credential_ref": "env:TOY_NO_CREDENTIAL"} for role, family in families.items()}
    auth["human_labelling"] = {"mode": "model-consensus", "owner_acknowledges_label": "agreement with model consensus"}
    auth.update(labor_budget_hours=1, token_ceiling=ceiling, approved_by="owner", approved_at=TIMESTAMP,
                signature=TOY_SIGNATURE)
    return auth


def live_blockers(auth: dict[str, Any], anchor: str) -> list[str]:
    blockers = ["no live transport exists in this executor"]
    if auth.get("signature") == TOY_SIGNATURE or str(auth.get("signature", "")).lower().startswith("toy"):
        blockers.append("authority is a toy record, not an owner signature")
    if anchor.startswith("toy-file:"):
        blockers.append(pc.ANCHOR_TRUST)
    if any(str(r.get("model_id", "")).startswith("toy-") for r in auth.get("roles", {}).values()):
        blockers.append("roles name toy models")
    return blockers


# --- simulated transport --------------------------------------------------------


class SimulatedTransport:
    """Deterministic fake. It refuses to answer a call whose attempt is not already in the ledger."""

    def __init__(self, root: Path, faults: dict[tuple, str]) -> None:
        self.root, self.faults, self.calls, self.failed_once = root, faults, [], set()

    def send(self, call_id: str, key: tuple, prompt: str, response: Callable[[str | None], bytes]
             ) -> tuple[str, bytes]:
        open_attempts = set()
        for line in pc.read_ledger(self.root):
            entry = json.loads(line)
            if entry["type"] == "attempt":
                open_attempts.add(entry["call_id"])
            else:
                open_attempts.discard(entry["call_id"])
        if call_id not in open_attempts:
            raise ContractError("transport_before_budget", f"{call_id}: no open budget attempt in the ledger")
        self.calls.append(call_id)
        fault = self.faults.get(key)
        if fault == "transport_then_ok" and key not in self.failed_once:
            self.failed_once.add(key)
            return "transport_failure", b""
        if fault == "malformed":
            return "ok", b"{not json"
        return "ok", response(fault if fault != "transport_then_ok" else None)


def usage(prompt: str, body: bytes) -> dict[str, Any]:
    return {"input_tokens": len(prompt.encode("utf-8")) // 4, "output_tokens": len(body) // 4,
            "reasoning_tokens": "not_reported"}


# --- simulated responses (valid controls, mutated by named faults) ------------


def _facts_response(text: str, doc_id: str) -> dict[str, Any]:
    def fact(fact_id: str, quote: str, quantity: str) -> dict[str, Any]:
        return {"id": fact_id, "source_quote": quote, "rationale": "toy",
                "source_facts": {"actor": "team", "quantity": quantity, "event": "rollout",
                                 "measurement_status": "observed", "conditions": "not-applicable",
                                 "timing": "not-applicable", "scope": "toy", "window_kind": "not-applicable"}}
    subject = text.split("moved the ")[1].split(" ")[0]
    return {"run_id": doc_id, "source_document_sha256": sha256_bytes(text.encode()), "rationale": "toy",
            "facts": [fact("f1", f"moved the {subject} to 3 regions", "3 regions"),
                      fact("f2", "Latency fell to 80 ms", "80 ms")]}


def _verdict_quote(text: str) -> tuple[str, list[str]]:
    if "Overall it went fine." in text:
        return "violates", ["Overall it went fine."]
    return "complies", []


def make_response(kind: str, text: str, doc_id: str, target: str, keys: list[str], fault: str | None) -> bytes:
    sha = sha256_bytes(text.encode())
    verdict, quotes = _verdict_quote(text)
    if kind == "oracle":
        record: dict[str, Any] = {"document_id": doc_id, "document_sha256": sha, "invariant_key": target,
                                  "verdict": verdict, "evidence": quotes, "rationale": "toy"}
    elif kind == "labels":
        record = {"document_id": doc_id, "document_sha256": sha, "labels": [
            {"invariant_key": key, "verdict": verdict if key == target else "complies", "ambiguous": False,
             "evidence": quotes if key == target else []} for key in keys]}
    else:
        record = _facts_response(text, doc_id)
    id_field, sha_field = ("run_id", "source_document_sha256") if kind == "facts" else ("document_id",
                                                                                       "document_sha256")
    if fault == "quote_not_in_document":
        record["evidence"] = ["Overall it went great."]
    elif fault == "document_sha_mismatch":
        record[sha_field] = "0" * 64
    elif fault == "wrong_document":
        record[id_field] = "WRONG"  # replaced by the executor with the twin's real opaque id
    return json.dumps(record, ensure_ascii=False).encode()


# --- executor -------------------------------------------------------------------


def classify(kind: str, body: bytes, registry: dict[str, str], doc_id: str, frame: dict[str, Any],
             evaluator: ModuleType, target: str) -> tuple[str, str]:
    """Accepted validator verdict. Any refusal is invalid; nothing is defaulted to valid."""

    try:
        pp.validate_evidence(kind, body, registry, doc_id, frame, evaluator, target)
    except ContractError as error:
        return "invalid", error.code
    return "valid", "bound"


def shape_check(role: str, body: bytes) -> tuple[str, str]:
    """Bound: no accepted validator exists for these roles; only well-formedness is checked."""

    if role == "editor":
        return ("valid", "nonempty-text") if body.strip() else ("invalid", "empty_output")
    try:
        record = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return "invalid", "malformed_json"
    if role == "author" and (not isinstance(record, dict)
                             or set(record) != {"violating_text", "compliant_text", "violation_note"}):
        return "invalid", "author_shape"
    return ("valid", "json-object") if isinstance(record, dict) else ("invalid", "not_object")


def may_retry(outcome: str, retry_of: str | None) -> bool:
    """Only a first transport failure gets the one spec retry; semantic failures are never rerolled."""

    return outcome == "transport_failure" and retry_of is None


class Executor:
    def __init__(self, workdir: Path, frame: dict[str, Any], spec: dict[str, Any], evaluator: ModuleType,
                 ceiling: dict[str, int], faults: dict[tuple, str], transport: SimulatedTransport | None = None
                 ) -> None:
        self.frame, self.spec, self.evaluator = frame, spec, evaluator
        self.root = workdir / "root"
        self.anchor_file = workdir / "anchor" / "anchor.json"
        self.anchor = f"toy-file:{self.anchor_file}"
        self.auth = toy_authorization(spec, frame, ceiling)
        self.auth_path = workdir / "owner" / "toy-auth.json"
        self.transport = transport or SimulatedTransport(self.root, faults)
        self.units = {cell: toy_unit(cell) for cell in spec["cell_schedule"][str(TRANCHE)]}
        self.keys = sorted(frame["taxonomy"])
        self.events: list[dict[str, Any]] = []
        self.verdicts: dict[str, tuple[str, str]] = {}
        self.label_target: dict[str, bool] = {}
        self.outputs: dict[tuple[str, str], str] = {}
        self.signatures: dict[str, str] = {}
        self.audit_verdicts: dict[str, str] = {}

    def args(self, entry: dict[str, Any] | None = None, init: bool = False) -> argparse.Namespace:
        return argparse.Namespace(auth=self.auth_path, root=self.root, anchor=self.anchor, init=init,
                                  entry=json.dumps(entry) if entry is not None else None, release=None,
                                  prior_report=None, prior_auth=None, prior_records=None, prior_intake_report=None)

    def setup(self) -> dict[str, Any]:
        for path in (self.auth_path, self.anchor_file):
            path.parent.mkdir(parents=True, exist_ok=True)
        if self.root.exists() and any(self.root.iterdir()):
            raise ContractError("workdir_not_fresh", str(self.root))
        self.root.mkdir(parents=True, exist_ok=True)
        self.auth_path.write_text(json.dumps(self.auth, indent=2) + "\n", encoding="utf-8")
        self.anchor_file.write_text(json.dumps({"schema": pc.ANCHOR_SCHEMA, "seq": 0, "head_sha256": pc.GENESIS})
                                    + "\n", encoding="utf-8")
        return pc.preflight(self.args(), self.spec, self.frame)

    def budget(self, entry: dict[str, Any]) -> None:
        pc.record_budget(self.args(entry, init=not pc.ledger_path(self.root).exists()), self.spec, self.frame)

    def prompt(self, unit: str, role: str, slot: str) -> tuple[str | None, str | None, str | None]:
        """(prompt, document text, document id). Auditor prompts are a stated bound: not built."""

        if role == "preservation_auditor":
            return None, None, None
        data = self.units[unit]
        if role == "oracle" and slot.startswith("out-"):
            text = self.outputs.get((unit, slot[4:]))
            if text is None:
                return None, None, None
            return pp.build_output_oracle_prompt(self.frame, unit, text, SALT), text, pp.document_id(text, SALT)
        prompt = pp.build_prompt(self.frame, self.evaluator, data, role, slot, SALT)
        if role in ("author", "editor"):
            return prompt, None, None
        text = data["violating_text" if slot[-1] == "v" else "compliant_text"]
        return prompt, text, pp.document_id(text, SALT)

    def respond(self, unit: str, role: str, slot: str, text: str | None, doc_id: str | None
                ) -> Callable[[str | None], bytes]:
        def build(fault: str | None) -> bytes:
            if role == "author":
                data = self.units[unit]
                return json.dumps({k: data[k] for k in ("violating_text", "compliant_text", "violation_note")}
                                  ).encode()
            if role == "editor":
                return toy_output(self.units[unit]["violating_text" if slot[0] == "v" else "compliant_text"],
                                  slot.split("-")[1]).encode()
            if role == "preservation_auditor":
                verdict = "missed" if fault == "auditor_missed" else "detected"
                return json.dumps({"control_id": slot, "verdict": verdict, "rationale": "toy"}).encode()
            body = make_response(VALIDATED_KINDS[role], text, doc_id, pp.target_key(self.frame, unit), self.keys,
                                 fault)
            if fault == "wrong_document":
                other = self.units[unit]["compliant_text" if text == self.units[unit]["violating_text"]
                                         else "violating_text"]
                body = body.replace(b'"WRONG"', json.dumps(pp.document_id(other, SALT)).encode())
            return body
        return build

    def run_slot(self, unit: str, role: str, slot: str) -> None:
        key = (unit, role, slot)
        prompt, text, doc_id = self.prompt(unit, role, slot)
        if prompt is not None:
            self.signatures[f"{unit}/{role}/{slot}"] = sha256_bytes(prompt.encode())
        call_id, retry_of = f"{unit}.{role}.{slot}", None
        while True:
            entry = {"type": "attempt", "call_id": call_id, "tranche": TRANCHE, "unit": unit, "role": role,
                     "slot": slot, "model_id": f"toy-{role}", "reasoning_effort": "toy", "started_at": TIMESTAMP}
            if retry_of:
                entry["retry_of"] = retry_of
            self.budget(entry)  # budget before any response exists; a refusal raises before the transport
            self.events.append({"event": "budget", "call_id": call_id})
            outcome, body = self.transport.send(call_id, key, prompt or "", self.respond(unit, role, slot, text,
                                                                                          doc_id))
            self.events.append({"event": "response", "call_id": call_id, "outcome": outcome})
            if outcome == "ok" and role != "editor":
                try:
                    json.loads(body)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    outcome = "semantic_failure"
            self.budget({"type": "result", "call_id": call_id, "outcome": outcome,
                         "usage": usage(prompt or "", body), "latency_ms": 1, "ended_at": TIMESTAMP})
            if may_retry(outcome, retry_of):
                retry_of, call_id = call_id, call_id + ".retry"
                continue
            break
        if outcome != "ok":
            self.verdicts[call_id] = ("invalid", outcome)
            return
        if role in VALIDATED_KINDS and text is not None:
            verdict = classify(VALIDATED_KINDS[role], body, {doc_id: text, **self.registry(unit)}, doc_id,
                               self.frame, self.evaluator, pp.target_key(self.frame, unit))
            if verdict[0] == "valid" and role.startswith("labeller"):
                labels = json.loads(body)["labels"]
                target = pp.target_key(self.frame, unit)
                self.label_target[call_id] = next(l["verdict"] for l in labels if l["invariant_key"] == target) \
                    == "violates"
        elif role in VALIDATED_KINDS:
            verdict = ("invalid", "no_output_to_judge")
        else:
            verdict = shape_check(role, body)
        if role == "preservation_auditor" and verdict[0] == "valid":
            verdict = auditor_verdict(body)
            if verdict[0] == "valid":
                self.audit_verdicts[call_id] = verdict[1]
        if role == "editor" and verdict[0] == "valid":
            self.outputs[(unit, slot)] = body.decode()
        self.verdicts[call_id] = verdict

    def registry(self, unit: str) -> dict[str, str]:
        """Both texts of the unit, so a response naming the twin is refused as wrong_document, not unknown."""

        data = self.units[unit]
        return {pp.document_id(data[k], SALT): data[k] for k in ("violating_text", "compliant_text")}

    def records(self, state: dict[str, Any], ledger_bytes: bytes) -> dict[str, Any]:
        finals = {key[1:]: calls[-1] for key, calls in state["slot_attempts"].items() if key[0] == TRANCHE}
        ok = {cid for cid, r in state["results"].items() if r["outcome"] == "ok"}
        units = {}
        for cell in self.units:
            evidence = {cid: self.verdicts[cid][0] for (u, _, _), cid in finals.items() if u == cell and cid in ok}
            labels = {}
            for text in ("v", "t"):
                labels[text] = {}
                for labeller in ("L1", "L2"):
                    cid = finals.get((cell, f"labeller_{labeller}", text))
                    valid = cid in ok and cid in self.label_target
                    labels[text][labeller] = ({"call_id": cid, "target": self.label_target[cid], "ambiguous": False}
                                              if valid else None)
            twin = labels["t"]
            twin_ok = all(twin[l] is not None and twin[l]["target"] is False and evidence[twin[l]["call_id"]] == "valid"
                          for l in ("L1", "L2"))
            units[cell] = {"evidence": evidence, "labels": labels, "twin": "both-labellers" if twin_ok else "invalid",
                           "operator_minutes": 0, "human_minutes": 0}
        controls = {}
        for control in pc.CONTROL_IDS:  # response-derived only; a control without a parsed verdict is omitted
            cid = finals.get(("fixed", "preservation_auditor", control))
            if cid in ok and cid in self.audit_verdicts:
                controls[control] = {"call_id": cid, "verdict": self.audit_verdicts[cid]}
        return {"schema": "pilot-records/1", "spec_sha256": pc.PILOT_JSON_SHA256, "tranche": TRANCHE,
                "ledger_sha256": sha256_bytes(ledger_bytes), "units": units, "preservation_controls": controls,
                "human_intake": {"mode": "model-consensus"}}

    def blind_checks(self) -> dict[str, Any]:
        """Core-on/off signature: editor on adds exactly the delimited core; off and judge prompts never hold it."""

        core = (self.frame["dir"] / "CORE.md").read_text(encoding="utf-8")
        checks = {}
        for cell, data in self.units.items():
            for text in ("v", "t"):
                on = pp.build_prompt(self.frame, self.evaluator, data, "editor", f"{text}-on", SALT)
                off = pp.build_prompt(self.frame, self.evaluator, data, "editor", f"{text}-off", SALT)
                block = f"\n\nWRITING CORE:\n<<<CORE\n{core}\nCORE>>>"
                if core in off or core not in on or on.replace(block, "") != off:
                    raise ContractError("core_condition_signature", f"{cell}/{text}")
            checks[cell] = "editor on = off + delimited core; judge/labeller prompts blind (asserted by builder)"
        return checks

    def run(self) -> dict[str, Any]:
        preflight = self.setup()
        blind = self.blind_checks()
        for unit, role, slot in pc.planned_slots(self.spec, TRANCHE):
            self.run_slot(unit, role, slot)
        lines = pc.read_ledger(self.root)
        state = pc.replay_ledger(lines, self.auth, self.spec)
        ledger_bytes = "".join(line + "\n" for line in lines).encode()
        records = pc.validate_records(self.records(state, ledger_bytes), self.auth, self.spec, state, ledger_bytes)
        report = pc.advance(self.auth, self.spec, state, records, None)
        not_evaluated = sorted(set(pc.CONTROL_IDS) - set(records["preservation_controls"]))
        invalid = {cid: code for cid, (status, code) in self.verdicts.items() if status == "invalid"}
        return {
            "schema": "pilot-dry-run-execution/1", "mode": "offline-dry-run", "live_calls_made": 0,
            "live_ready": False, "live_blockers": live_blockers(self.auth, self.anchor),
            "authority": "TOY: generated by the executor; not an owner authorization",
            "usage_source": USAGE_SOURCE, "preflight": preflight,
            "planned_calls": len(pc.planned_slots(self.spec, TRANCHE)), "call_cap": pc.tranche_cap(self.spec, TRANCHE),
            "attempts": state["per_tranche"].get(TRANCHE, 0), "transport_calls": len(self.transport.calls),
            "invalid": dict(sorted(invalid.items())), "blind": blind,
            "prompt_signatures": len(self.signatures), "controls_not_evaluated": not_evaluated,
            "eligible_for_owner_release": False, "simulated_advance": synthetic_report(report, not_evaluated),
            "bounds": ["preservation_auditor prompts not built (no accepted builder without a frozen manifest)",
                       "author/editor/auditor responses: well-formedness only, no evidence binding",
                       "token figures simulated, not observed; reasoning tokens not_reported",
                       "control verdicts come from toy auditor responses; human intake not evaluated (toy "
                       "model-consensus); the advance report is a synthetic simulation, never owner-release input"],
        }


def auditor_verdict(body: bytes) -> tuple[str, str]:
    """Response-derived control verdict; anything but detected/missed leaves the control not evaluated."""

    try:
        verdict = json.loads(body).get("verdict")
    except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
        return "invalid", "auditor_verdict_missing"
    return ("valid", verdict) if verdict in ("detected", "missed") else ("invalid", "auditor_verdict_missing")


SIMULATED = "simulated-not-observed"


def synthetic_report(report: dict[str, Any], not_evaluated: list[str]) -> dict[str, Any]:
    """The accepted advance report re-labeled as a simulation: never eligible, no observed-labeled figure."""

    metrics = dict(report["metrics"])
    metrics["simulated_tokens_per_unit"] = metrics.pop("observed_tokens_per_unit")
    metrics["human_intake_valid"] = "not-evaluated: toy model-consensus authority"
    rename = {"observed_tokens_per_unit": "simulated_tokens_per_unit"}
    return {"schema": "pilot-dry-run-simulated-advance/1", "label": SIMULATED, "tranche": report["tranche"],
            "metrics": metrics, "simulated_failed_gates": [rename.get(g, g) for g in report["failed_gates"]],
            "simulated_unreliable_triggers": report["unreliable_triggers"],
            "simulated_outcome": f"simulated:{report['outcome']}", "controls_not_evaluated": not_evaluated,
            "eligible_for_owner_release": False,
            "release_eligibility": "ineligible: synthetic offline dry-run on toy authority, fixtures and transport",
            "automatic_release": False, "live_calls_made": 0}


# --- owner packet --------------------------------------------------------------


def owner_packet(spec: dict[str, Any], frame: dict[str, Any], evaluator: ModuleType) -> dict[str, Any]:
    packet = pp.owner_packet(spec, frame, evaluator, TRANCHE)
    packet["live_blockers"] = [b for b in packet["live_blockers"] if not b.startswith("no call executor")] + [
        "only an offline dry-run executor exists (tools/pilot_dry_run.py); no live transport, and --live is refused"]
    packet["dry_run_command"] = "python3 tools/pilot_dry_run.py run --frozen DIR --workdir NEW_DIR --scenario faults"
    packet["token_ceiling_decision"] = {
        "input_tokens": "OWNER:", "output_tokens": "OWNER:",
        "reasoning_tokens": "not capped by the ledger schema (reported or not_reported); owner must accept that "
                            "reasoning spend is bounded only by the provider-side limit or decline",
        "reference": {"input_tokens_approx": packet["token_estimate"]["input_tokens_approx"],
                      "spec_unit_high_estimate_tokens": pc.UNIT_HIGH_ESTIMATE_TOKENS,
                      "planned_calls": packet["planned_calls"], "call_cap": packet["call_cap"]}}
    packet["feasibility_tradeoffs"] = [
        "human-L2 (recommended): no fourth provider; adds owner-run labelling of 6 texts",
        "fourth-provider L2: needs a new account and credential reference; fully model-run",
        "model-consensus mode: cheaper, but the measured label is agreement with models, not human truth",
    ]
    return packet


# --- CLI -------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--frozen", type=Path, required=True)
    run.add_argument("--workdir", type=Path, required=True)
    run.add_argument("--scenario", choices=("valid", "faults"), default="faults")
    run.add_argument("--token-ceiling-input", type=int, default=10_000_000)
    run.add_argument("--live", action="store_true")
    packet = commands.add_parser("owner-packet")
    packet.add_argument("--frozen", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if getattr(args, "live", False):
            raise ContractError("live_transport_unavailable",
                                "dry-run only; toy authority and toy-file anchor are never live-ready")
        frame = cc.load_frozen(args.frozen)
        evaluator = pp.load_evaluator(args.frozen)
        spec = pc.load_pilot_spec()
        if args.command == "owner-packet":
            result: Any = owner_packet(spec, frame, evaluator)
        else:
            ceiling = {"input_tokens": args.token_ceiling_input, "output_tokens": 10_000_000}
            executor = Executor(args.workdir.resolve(), frame, spec, evaluator, ceiling,
                                FAULTS if args.scenario == "faults" else {})
            result = executor.run()
    except (ContractError, TypeError, KeyError, AttributeError, ValueError) as error:
        if not isinstance(error, ContractError):
            error = ContractError("malformed_input", f"{type(error).__name__}: {error}")
        print(f"REFUSE {error}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(pc.render(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
