"""Offline tests for the feasibility-pilot v1.3 adapter (tools/pilot_contract.py).

Every ledger, record and label here is a synthetic toy built by the test, not a
model output or a human judgment. A pass proves the adapter enforces the pilot
contract on these inputs, not that any real verdict, label or usage figure is right.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOL = REPOSITORY_ROOT / "tools" / "pilot_contract.py"
sys.path.insert(0, str(REPOSITORY_ROOT))

from tests.test_corpus_contract import FROZEN_ENV, ROSTER, frozen_dir, write_json
from tools import pilot_contract as pc

FAMILIES = {"author": "fam-a", "labeller_L1": "fam-b", "labeller_L2": "fam-c", "fact_inventory": "fam-a",
            "oracle": "fam-o", "editor": "fam-e", "preservation_auditor": "fam-o"}
SPEC = pc.load_pilot_spec()


def run(*arguments: object) -> subprocess.CompletedProcess[str]:
    """Drive the production CLI entry point."""

    return subprocess.run([sys.executable, str(TOOL), *(str(a) for a in arguments)], cwd=REPOSITORY_ROOT,
                          capture_output=True, text=True, check=False)


def build_auth(tranche: int = 1, mode: str = "model-consensus", roster_sha256: str = "") -> dict[str, object]:
    roles = {name: {"kind": "model", "model_id": f"{name}-model", "family": family, "reasoning_effort": "medium",
                    "credential_ref": f"env:{family.upper()}_KEY"} for name, family in FAMILIES.items()}
    human = ({"mode": "human", "roster_sha256": roster_sha256, "window_closes_at": "2026-11-01T00:00:00Z"}
             if mode == "human" else {"mode": "model-consensus",
                                      "owner_acknowledges_label": "agreement with model consensus"})
    return {"schema": "pilot-authorization/1", "spec_id": pc.PILOT_SPEC_ID, "spec_sha256": pc.PILOT_JSON_SHA256,
            "tranche": tranche, "cells": SPEC["cell_schedule"][str(tranche)],
            "call_cap": SPEC["ramp"]["tranche_caps"][tranche - 1],
            "core_sha256": pc.cc.FROZEN_CORE_SHA256, "taxonomy_sha256": pc.cc.FROZEN_TAXONOMY_SHA256,
            "roles": roles, "output_root": f".temp/STORY-261005-3o3qnu/pilot/tranche-{tranche}",
            "human_labelling": human, "labor_budget_hours": 4,
            "token_ceiling": {"input_tokens": 10_000_000, "output_tokens": 10_000_000},
            "approved_by": "owner", "approved_at": "2026-10-06T09:00:00Z", "signature": "owner-signature-toy"}


def attempt(call_id: str, unit: str, role: str, slot: str, tranche: int = 1, **extra: object) -> dict[str, object]:
    return {"type": "attempt", "call_id": call_id, "tranche": tranche, "unit": unit, "role": role, "slot": slot,
            "model_id": f"{role}-model", "reasoning_effort": "medium", "started_at": "2026-10-07T10:00:00Z",
            **extra}


def result(call_id: str, outcome: str = "ok", input_tokens: object = 1000, output_tokens: object = 200
           ) -> dict[str, object]:
    return {"type": "result", "call_id": call_id, "outcome": outcome,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens, "reasoning_tokens": "not_reported"},
            "latency_ms": 1500, "ended_at": "2026-10-07T10:00:02Z"}


def chain(entries: list[dict[str, object]]) -> list[str]:
    lines, previous = [], pc.GENESIS
    for seq, entry in enumerate(entries, 1):
        line = json.dumps({"seq": seq, "prev_sha256": previous, **entry}, sort_keys=True, separators=(",", ":"))
        previous = hashlib.sha256(line.encode()).hexdigest()
        lines.append(line)
    return lines


def call_id(unit: str, role: str, slot: str, suffix: str = "") -> str:
    return f"{unit}.{role}.{slot}{suffix}"


def full_tranche(tranche: int = 1, outcome_for: dict[tuple, str] | None = None, skip: set | None = None,
                 retries: int = 0, usage: dict[tuple, tuple] | None = None) -> list[dict[str, object]]:
    """One attempt + result per planned slot; the first `retries` slots fail in transport and retry once."""

    entries = []
    for index, (unit, role, slot) in enumerate(pc.planned_slots(SPEC, tranche)):
        key = (unit, role, slot)
        if skip and key in skip:
            continue
        cid = call_id(*key)
        tokens = (usage or {}).get(key, (1000, 200))
        if index < retries:
            entries += [attempt(cid, *key, tranche=tranche), result(cid, "transport_failure", 0, 0)]
            entries += [attempt(cid + "r", *key, tranche=tranche, retry_of=cid), result(cid + "r", "ok", *tokens)]
            continue
        entries += [attempt(cid, *key, tranche=tranche),
                    result(cid, (outcome_for or {}).get(key, "ok"), *tokens)]
    return entries


def final_ids(entries: list[dict[str, object]]) -> dict[tuple, str]:
    """The final ok call per slot, as the records must cite it."""

    attempts = {e["call_id"]: e for e in entries if e["type"] == "attempt"}
    finals = {}
    for e in entries:
        if e["type"] == "result" and e["outcome"] == "ok":
            a = attempts[e["call_id"]]
            finals[(a["unit"], a["role"], a["slot"])] = e["call_id"]
    return finals


def build_records(entries: list[dict[str, object]], ledger_bytes: bytes, tranche: int = 1,
                  mode: str = "model-consensus") -> dict[str, object]:
    finals = final_ids(entries)
    units = {}
    for cell in SPEC["cell_schedule"][str(tranche)]:
        evidence = {cid: "valid" for (unit, _, _), cid in finals.items() if unit == cell}
        labels = {text: {l: ({"call_id": finals[(cell, f"labeller_{l}", text)], "target": text == "v",
                              "ambiguous": False} if (cell, f"labeller_{l}", text) in finals else None)
                         for l in ("L1", "L2")} for text in ("v", "t")}
        units[cell] = {"evidence": evidence, "labels": labels, "twin": "both-labellers", "operator_minutes": 20,
                       "human_minutes": 15}
    controls = {}
    if SPEC["fixed_blocks"][str(tranche)]:
        controls = {c: {"call_id": finals[("fixed", "preservation_auditor", c)], "verdict": "detected"}
                    for c in pc.CONTROL_IDS if ("fixed", "preservation_auditor", c) in finals}
    intake = {"mode": mode}
    if mode == "human":
        intake["intake_report_sha256"] = ""
    return {"schema": "pilot-records/1", "spec_sha256": pc.PILOT_JSON_SHA256, "tranche": tranche,
            "ledger_sha256": hashlib.sha256(ledger_bytes).hexdigest(), "units": units,
            "preservation_controls": controls, "human_intake": intake}


class Pilot:
    """One temporary pilot root: an owner record, a ledger and tranche records."""

    def __init__(self) -> None:
        self.frozen = frozen_dir()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        # Toy continuity anchor, outside the operator root; owner-written genesis.
        self.anchor_tmp = tempfile.TemporaryDirectory()
        self.anchor = Path(self.anchor_tmp.name) / "anchor.json"

    def close(self) -> None:
        self.tmp.cleanup()
        self.anchor_tmp.cleanup()

    def auth_file(self, auth: object, name: str = "auth.json") -> Path:
        return write_json(self.root / "owner" / name, auth)

    def write_ledger(self, entries: list[dict[str, object]] | list[str]) -> bytes:
        lines = chain(entries) if entries and isinstance(entries[0], dict) else entries
        data = "".join(line + "\n" for line in lines).encode()
        path = pc.ledger_path(self.root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return data

    def reset(self) -> None:
        shutil.rmtree(self.root / pc.PILOT_ROOT, ignore_errors=True)
        self.set_anchor(0, pc.GENESIS)

    def set_anchor(self, seq: int, head: str) -> None:
        write_json(self.anchor, {"schema": pc.ANCHOR_SCHEMA, "seq": seq, "head_sha256": head})

    def cli(self, command: str, auth: object | None, *extra: object, anchor: object = None
            ) -> subprocess.CompletedProcess[str]:
        args = [command, "--frozen", self.frozen, "--root", self.root]
        if auth is not None:
            args += ["--auth", auth if isinstance(auth, Path) else self.auth_file(auth)]
        if command in ("preflight", "record-budget"):
            args += ["--anchor", anchor or f"toy-file:{self.anchor}"]
        return run(*args, *extra)

    def record(self, auth: object, entry: object, init: bool = False, *extra: object,
               anchor: object = None) -> subprocess.CompletedProcess[str]:
        return self.cli("record-budget", auth, "--entry", entry if isinstance(entry, str) else json.dumps(entry),
                        *(["--init"] if init else []), *extra, anchor=anchor)

    def advance(self, entries: list[dict[str, object]], auth: dict[str, object] | None = None,
                edit=None, intake: bytes | None = None, command: str = "advance-or-stop"
                ) -> subprocess.CompletedProcess[str]:
        auth = auth or build_auth()
        data = self.write_ledger(entries)
        records = build_records(entries, data, auth["tranche"], auth["human_labelling"]["mode"])
        extra = []
        if intake is not None:
            path = self.root / "owner" / "intake-report.json"
            path.write_bytes(intake)
            records["human_intake"]["intake_report_sha256"] = hashlib.sha256(intake).hexdigest()
            extra = ["--intake-report", path]
        if edit:
            edit(records)
        records_path = write_json(self.root / "owner" / "records.json", records)
        return self.cli(command, auth, "--records", records_path, *extra)


class PilotTestCase(unittest.TestCase):
    pilot: Pilot

    @classmethod
    def setUpClass(cls) -> None:
        cls.pilot = Pilot()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.pilot.close()

    def setUp(self) -> None:
        self.pilot.reset()

    def assertRefused(self, outcome: subprocess.CompletedProcess[str], code: str) -> None:
        self.assertEqual(outcome.returncode, 1, outcome.stdout + outcome.stderr)
        self.assertIn(f"REFUSE {code}:", outcome.stderr)

    def assertAccepted(self, outcome: subprocess.CompletedProcess[str]) -> dict[str, object]:
        self.assertEqual(outcome.returncode, 0, outcome.stdout + outcome.stderr)
        return json.loads(outcome.stdout)


def changed(auth: dict[str, object], path: list[str], value: object) -> dict[str, object]:
    auth = copy.deepcopy(auth)
    target = auth
    for key in path[:-1]:
        target = target[key]
    if value is KeyError:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return auth


class SpecAndDryRunTests(PilotTestCase):
    # Claim: the dry-run manifest reproduces the frozen ledger (73/126/252 planned, caps 100/138/262) byte-identically.
    def test_dry_run_matches_frozen_ledger_and_is_reproducible(self) -> None:
        for tranche, planned, cap in ((1, 73, 100), (2, 126, 138), (3, 252, 262)):
            with self.subTest(tranche=tranche):
                first = self.pilot.cli("dry-run", None, "--tranche", tranche)
                manifest = self.assertAccepted(first)
                self.assertEqual((manifest["planned_calls"], manifest["call_cap"]), (planned, cap))
                self.assertEqual(manifest["live_calls_made"], 0)
                self.assertEqual(first.stdout, self.pilot.cli("dry-run", None, "--tranche", tranche).stdout)
        self.assertRefused(self.pilot.cli("dry-run", None, "--tranche", 4), "unknown_tranche")

    # Negative: a spec file whose bytes differ from the accepted digest is refused before any check runs.
    def test_spec_digest_is_pinned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            altered = Path(tmp) / "spec.json"
            altered.write_bytes(pc.PILOT_JSON.read_bytes().replace(b'"total_cap": 500', b'"total_cap": 501'))
            original = pc.PILOT_JSON
            pc.PILOT_JSON = altered
            try:
                with self.assertRaises(pc.ContractError) as caught:
                    pc.load_pilot_spec()
            finally:
                pc.PILOT_JSON = original
        self.assertEqual(caught.exception.code, "pilot_spec_hash_mismatch")

    # Negative: a re-pinned spec whose identity or derived plan differs from this adapter is still refused.
    def test_spec_identity_checked_behind_digest(self) -> None:
        original = (pc.PILOT_JSON, pc.PILOT_JSON_SHA256)
        for old, new in ((b'"version": "1.3"', b'"version": "1.2"'), (b'"label_L2": 2', b'"label_L2": 1'),
                         (b'"automatic_release": false', b'"automatic_release": true')):
            with self.subTest(change=new), tempfile.TemporaryDirectory() as tmp:
                altered = Path(tmp) / "spec.json"
                data = pc.PILOT_JSON.read_bytes().replace(old, new)
                altered.write_bytes(data)
                pc.PILOT_JSON, pc.PILOT_JSON_SHA256 = altered, hashlib.sha256(data).hexdigest()
                try:
                    with self.assertRaises(pc.ContractError) as caught:
                        pc.load_pilot_spec()
                finally:
                    pc.PILOT_JSON, pc.PILOT_JSON_SHA256 = original
                self.assertEqual(caught.exception.code, "pilot_spec_identity")

    # Negative: the generated owner template is refused until every OWNER: field is filled by the owner.
    def test_template_refused_until_owner_fills_it(self) -> None:
        template = self.assertAccepted(self.pilot.cli("authorization-template", None, "--tranche", 1))
        self.assertRefused(self.pilot.cli("preflight", template), "owner_field_unfilled")
        partial = changed(build_auth(), ["roles", "editor", "model_id"], "gpt OWNER: pick")
        self.assertRefused(self.pilot.cli("preflight", partial), "owner_field_unfilled")


class AuthorizationTests(PilotTestCase):
    # Positive control: a complete owner record for tranche 1 passes preflight and makes no call.
    def test_valid_authorization_passes_preflight(self) -> None:
        report = self.assertAccepted(self.pilot.cli("preflight", build_auth()))
        self.assertEqual((report["call_cap"], report["planned_calls"], report["live_calls_made"]), (100, 73, 0))

    # Negative: each accepted pilot field that is wrong refuses with its own code at preflight.
    def test_mismatched_fields_refused(self) -> None:
        base = build_auth()
        cases = [
            (["spec_sha256"], pc.cc.PREREG_JSON_SHA256, "authorization_spec_mismatch"),
            (["schema"], "stage2-authorization/1", "authorization_scope"),
            (["core_sha256"], "0" * 64, "authorization_core_mismatch"),
            (["tranche"], 4, "unknown_tranche"),
            (["tranche"], True, "unknown_tranche"),
            (["cells"], ["en-01", "ru-05", "en-12"], "authorization_cells_mismatch"),
            (["cells"], ["en-11", "ru-05", "en-01"], "authorization_cells_mismatch"),
            (["call_cap"], 101, "authorization_cap_mismatch"),
            (["call_cap"], 99, "authorization_cap_mismatch"),
            (["roles", "labeller_L2", "family"], "fam-b", "labellers_not_independent"),
            (["roles", "labeller_L1", "family"], "fam-o", "labeller_family_collides"),
            (["roles", "labeller_L2", "family"], "fam-e", "labeller_family_collides"),
            (["roles", "oracle", "family"], "fam-e", "judge_family_collides_with_editor"),
            (["roles", "preservation_auditor", "family"], "fam-e", "judge_family_collides_with_editor"),
            (["roles", "editor", "credential_ref"], "sk-live-abcdefghijkl", "credential_value_not_reference"),
            (["roles", "editor", "credential_ref"], "env:KEY=hunter2", "credential_value_not_reference"),
            (["roles", "editor", "reasoning_effort"], " ", "authorization_role_incomplete"),
            (["roles", "editor"], KeyError, "missing_key"),
            (["roles", "labeller_L2"], {"kind": "human", "labeller_id": "aud-1"}, "human_labeller_without_roster"),
            (["output_root"], ".temp/STORY-261005-3o3qnu/pilot/tranche-2", "output_root_not_isolated"),
            (["output_root"], ".temp/STORY-261005-3o3qnu/pilot/tranche-1/../tranche-2", "output_root_not_isolated"),
            (["output_root"], ".temp/STORY-261005-3o3qnu/stage-2", "output_root_not_isolated"),
            (["human_labelling"], {"mode": "agent-fallback"}, "human_labelling_decision_missing"),
            (["token_ceiling", "input_tokens"], 0, "token_ceiling_invalid"),
            (["labor_budget_hours"], 0, "labor_budget_invalid"),
            (["approved_by"], "agent", "authorization_not_owner"),
            (["signature"], "", "authorization_not_owner"),
            (["live_calls_authorized"], True, "unknown_key"),
        ]
        for path, value, code in cases:
            with self.subTest(field=".".join(path), value=value):
                self.assertRefused(self.pilot.cli("preflight", changed(base, path, value)), code)

    # Negative: duplicate keys and a missing record fail closed; a missing record is never treated as absent-ok.
    def test_unreadable_records_fail_closed(self) -> None:
        path = self.pilot.root / "owner" / "dup.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"schema": "pilot-authorization/1", "schema": "x"}')
        self.assertRefused(self.pilot.cli("preflight", path), "duplicate_key")
        self.assertRefused(self.pilot.cli("preflight", self.pilot.root / "absent.json"), "authorization_missing")

    # Negative: human labelling needs the owner-pinned roster, and a human L2 must be on it; positive control passes.
    def test_human_roster_and_human_l2(self) -> None:
        roster = write_json(self.pilot.root / "owner" / "roster.json", ROSTER)
        digest = hashlib.sha256(roster.read_bytes()).hexdigest()
        auth = build_auth(mode="human", roster_sha256=digest)
        self.assertRefused(self.pilot.cli("preflight", auth), "roster_missing")
        self.assertAccepted(self.pilot.cli("preflight", auth, "--roster", roster))
        human_l2 = changed(auth, ["roles", "labeller_L2"], {"kind": "human", "labeller_id": "aud-1"})
        self.assertAccepted(self.pilot.cli("preflight", human_l2, "--roster", roster))
        stranger = changed(auth, ["roles", "labeller_L2"], {"kind": "human", "labeller_id": "agent-9"})
        self.assertRefused(self.pilot.cli("preflight", stranger, "--roster", roster), "human_labeller_not_in_roster")
        self.assertRefused(self.pilot.cli("preflight", changed(auth, ["human_labelling", "roster_sha256"], "0" * 64),
                                          "--roster", roster), "roster_not_owner_pinned")

    # Negative: a non-empty output root is refused, so one tranche cannot write into another's outputs.
    def test_output_root_must_be_empty(self) -> None:
        out = self.pilot.root / ".temp/STORY-261005-3o3qnu/pilot/tranche-1"
        out.mkdir(parents=True)
        (out / "stale.json").write_text("{}")
        self.assertRefused(self.pilot.cli("preflight", build_auth()), "output_root_not_empty")


def zero_but(value: int) -> dict[tuple, tuple]:
    return {key: ((value, 0) if key[1:] == ("author", "author") else (0, 0)) for key in pc.planned_slots(SPEC, 1)}


class ReleaseTests(PilotTestCase):
    """Tranche 2 release: the prior report is always recomputed from the ledger and tranche-1 records."""

    def tranche1(self, entries: list[dict[str, object]], expect: int) -> bytes:
        outcome = self.pilot.advance(entries)
        self.assertEqual(outcome.returncode, expect, outcome.stderr)
        return outcome.stdout.encode()

    def release(self, report: bytes, **changes: object) -> dict[str, object]:
        metrics = json.loads(report)["metrics"]
        record = {"schema": "pilot-release/1", "spec_sha256": pc.PILOT_JSON_SHA256, "from_tranche": 1,
                  "to_tranche": 2, "advance_report_sha256": hashlib.sha256(report).hexdigest(),
                  "cited_observed_tokens_per_unit": metrics["observed_tokens_per_unit"],
                  "cited_operator_minutes": metrics["operator_minutes_total"], "token_overrun_accepted": False,
                  "approved_by": "owner", "approved_at": "2026-10-08T09:00:00Z", "signature": "owner-signature-toy"}
        record.update(changes)
        return record

    def preflight2(self, report: bytes | None, release: object | None, prior_auth: object | None = None,
                   prior: bool = True) -> subprocess.CompletedProcess[str]:
        return self.pilot.cli("preflight", build_auth(2), *self.release_args(report, release, prior_auth, prior))

    def release_args(self, report: bytes | None, release: object | None, prior_auth: object | None = None,
                     prior: bool = True) -> list[object]:
        extra: list[object] = []
        if release is not None:
            extra += ["--release", write_json(self.pilot.root / "owner" / "release.json", release)]
        if prior:
            extra += ["--prior-auth", self.pilot.auth_file(prior_auth or build_auth(1), "prior-auth.json"),
                      "--prior-records", self.pilot.root / "owner" / "records.json"]
        if report is not None:
            report_path = self.pilot.root / "owner" / "report.json"
            report_path.write_bytes(report)
            extra += ["--prior-report", report_path]
        return extra

    # Claim: tranche 2 starts only with an owner release bound byte-exactly to the recomputed eligible report.
    def test_release_gate(self) -> None:
        report = self.tranche1(full_tranche(), 0)
        self.assertRefused(self.preflight2(report, None), "release_missing")
        self.assertAccepted(self.preflight2(report, self.release(report)))
        self.assertAccepted(self.preflight2(None, self.release(report)))
        self.assertRefused(self.preflight2(report, self.release(report), prior=False), "release_evidence_missing")
        self.assertRefused(self.preflight2(report, self.release(report), prior_auth=build_auth(2)), "release_scope")
        self.assertRefused(self.preflight2(None, self.release(report, advance_report_sha256="0" * 64)),
                           "release_not_bound_to_report")
        self.assertRefused(self.preflight2(report, self.release(report, cited_operator_minutes=1)),
                           "release_cites_wrong_evidence")
        self.assertRefused(self.preflight2(report, self.release(report, approved_by="agent")),
                           "authorization_not_owner")
        self.assertRefused(self.preflight2(report, self.release(report, to_tranche=3)), "release_scope")

    # Negative (rev2 F1, reviewer repro test_forged_prior_report_admits_tranche2): a hand-edited "eligible"
    # report for a tranche whose real gates stopped never releases tranche 2, with or without --prior-report.
    def test_forged_prior_report_refused(self) -> None:
        real = self.tranche1(full_tranche(outcome_for={("en-01", "author", "author"): "refusal"}), 2)
        body = json.loads(real)
        body.update(failed_gates=[], unreliable_triggers=[], eligible_for_owner_release=True)
        forged = pc.render(body)
        self.assertRefused(self.preflight2(forged, self.release(forged)), "release_report_not_recomputed")
        self.assertRefused(self.preflight2(None, self.release(forged)), "release_not_bound_to_report")
        self.assertRefused(self.preflight2(real, self.release(real)), "release_without_held_gates")

    # Negative (rev2): records bound to a ledger prefix that omits later tranche-1 entries are refused;
    # tranche-2 entries after the prefix are admitted (positive control).
    def test_prior_tranche_extended_refused(self) -> None:
        entries = full_tranche()
        report = self.tranche1(entries, 0)
        self.pilot.write_ledger(entries + [attempt("t2", *pc.planned_slots(SPEC, 2)[0], tranche=2)])
        self.assertAccepted(self.preflight2(report, self.release(report)))
        self.pilot.reset()
        head = self.tranche1(entries[:-1], 2)
        self.pilot.write_ledger(entries)
        self.assertRefused(self.preflight2(head, self.release(head)), "prior_tranche_extended")

    # Negative (rev2): deleting the ledger after tranche 1 cannot reset spent caps into a tranche-2 release.
    def test_deleted_ledger_blocks_release(self) -> None:
        report = self.tranche1(full_tranche(), 0)
        pc.ledger_path(self.pilot.root).unlink()
        self.assertRefused(self.preflight2(report, self.release(report)), "records_ledger_mismatch")

    # Negative: a stopped tranche cannot be released; only a real token-only overrun with owner acceptance can.
    def test_release_refused_for_failed_gates(self) -> None:
        stopped = self.tranche1(full_tranche(outcome_for={("en-01", "author", "author"): "refusal"}), 2)
        self.assertRefused(self.preflight2(stopped, self.release(stopped, token_overrun_accepted=True)),
                           "release_without_held_gates")
        self.pilot.reset()
        overrun = self.tranche1(full_tranche(usage=zero_but(166_676)), 2)
        self.assertEqual(json.loads(overrun)["failed_gates"], ["observed_tokens_per_unit"])
        self.assertRefused(self.preflight2(overrun, self.release(overrun)), "release_without_held_gates")
        self.assertAccepted(self.preflight2(overrun, self.release(overrun, token_overrun_accepted=True)))

    # Negative (rev2 F2, reviewer repro test_unreported_tokens_released_as_overrun): an unobserved
    # (not_reported) token figure cannot be accepted as an overrun.
    def test_unobserved_tokens_overrun_refused(self) -> None:
        report = self.tranche1(full_tranche(usage={("en-01", "author", "author"): ("not_reported", "not_reported")}), 2)
        self.assertIsNone(json.loads(report)["metrics"]["observed_tokens_per_unit"])
        self.assertRefused(self.preflight2(report, self.release(report, token_overrun_accepted=True)),
                           "token_overrun_unobserved")


class LedgerTests(PilotTestCase):
    # Positive control: attempt then result append through the CLI and count against both caps.
    def test_record_budget_appends_chain(self) -> None:
        auth = build_auth()
        key = ("en-01", "author", "author")
        report = self.assertAccepted(self.pilot.record(auth, attempt("a1", *key), init=True))
        self.assertEqual((report["tranche_attempts"], report["tranche_cap"], report["global_cap"]), (1, 100, 500))
        self.assertAccepted(self.pilot.record(auth, result("a1")))
        self.assertAccepted(self.pilot.cli("validate-ledger", auth))

    # Negative: no semantic reroll, replacement or second retry; one transport retry on the same slot is admitted.
    def test_retry_and_reroll_rules(self) -> None:
        auth = build_auth()
        key = ("en-01", "editor", "v-on")
        self.assertAccepted(self.pilot.record(auth, attempt("e1", *key), init=True))
        self.assertAccepted(self.pilot.record(auth, result("e1", "semantic_failure")))
        self.assertRefused(self.pilot.record(auth, attempt("e2", *key)), "slot_already_attempted")
        self.assertRefused(self.pilot.record(auth, attempt("e2", *key, retry_of="e1")), "retry_not_allowed")
        key2 = ("en-01", "editor", "v-off")
        self.assertAccepted(self.pilot.record(auth, attempt("f1", *key2)))
        self.assertRefused(self.pilot.record(auth, attempt("f2", *key2, retry_of="f1")), "retry_not_allowed")
        self.assertAccepted(self.pilot.record(auth, result("f1", "transport_failure")))
        self.assertRefused(self.pilot.record(auth, attempt("f2", "en-01", "editor", "t-off", retry_of="f1")),
                           "retry_not_allowed")
        self.assertAccepted(self.pilot.record(auth, attempt("f2", *key2, retry_of="f1")))
        self.assertAccepted(self.pilot.record(auth, result("f2", "transport_failure")))
        self.assertRefused(self.pilot.record(auth, attempt("f3", *key2, retry_of="f2")), "retry_not_allowed")
        self.assertRefused(self.pilot.record(auth, attempt("f3", *key2, retry_of="f1")), "retry_not_allowed")

    # Negative: unplanned cells or roles, another tranche, or an unauthorized model/effort are refused.
    def test_attempt_binding(self) -> None:
        auth = build_auth()
        cases = [
            (attempt("x", "ru-09", "author", "author"), "slot_not_planned"),
            (attempt("x", "en-01", "oracle", "out-v-off-2"), "slot_not_planned"),
            (attempt("x", "fixed", "preservation_auditor", "control-en-3"), "slot_not_planned"),
            (attempt("x", "ru-02", "author", "author", tranche=2), "tranche_not_authorized"),
            (dict(attempt("x", "en-01", "author", "author"), model_id="other-model"), "unauthorized_model"),
            (dict(attempt("x", "en-01", "author", "author"), reasoning_effort="high"), "unauthorized_model"),
            (dict(attempt("x", "en-01", "author", "author"), cost=1), "unknown_key"),
            (dict(attempt("x", "en-01", "author", "author"), seq=1), "entry_shape"),
            ('{"type": "attempt", "type": "result"}', "duplicate_key"),
        ]
        for entry, code in cases:
            with self.subTest(code=code, entry=entry):
                self.assertRefused(self.pilot.record(auth, entry, init=True), code)

    # Boundary: 100 attempts (73 slots + 27 retries) fit tranche 1; the 101st attempt is refused.
    def test_tranche_cap_boundary(self) -> None:
        auth = build_auth()
        entries = full_tranche(retries=27)
        self.pilot.write_ledger(entries)
        self.assertEqual(self.assertAccepted(self.pilot.cli("validate-ledger", auth))["tranche_attempts"], 100)
        self.pilot.reset()
        last_key = pc.planned_slots(SPEC, 1)[-1]
        head = full_tranche(skip={last_key}, retries=27)
        head += [attempt(call_id(*last_key), *last_key), result(call_id(*last_key), "transport_failure")]
        self.pilot.write_ledger(head)
        self.assertRefused(self.pilot.record(auth, attempt(call_id(*last_key) + "r", *last_key,
                                                           retry_of=call_id(*last_key))), "call_cap_exceeded")

    # Negative: an edited, deleted or truncated ledger line breaks the append-only chain.
    def test_chain_tamper_refused(self) -> None:
        auth = build_auth()
        lines = chain(full_tranche()[:6])
        edited = list(lines)
        edited[1] = edited[1].replace('"outcome":"ok"', '"outcome":"semantic_failure"')
        self.assertNotEqual(edited[1], lines[1])
        for name, tampered in (("edited", edited), ("deleted", lines[:2] + lines[3:])):
            with self.subTest(name=name):
                self.pilot.write_ledger(tampered)
                self.assertRefused(self.pilot.cli("validate-ledger", auth), "ledger_chain_broken")
        pc.ledger_path(self.pilot.root).write_text("\n".join(lines))
        self.assertRefused(self.pilot.cli("validate-ledger", auth), "ledger_truncated")

    # Negative: after a quota stop or at the token ceiling, no further attempt is admitted.
    def test_quota_stop_and_token_ceiling(self) -> None:
        auth = build_auth()
        self.pilot.write_ledger([attempt("a", "en-01", "author", "author"), result("a", "quota_stop")])
        self.assertRefused(self.pilot.record(auth, attempt("b", "ru-05", "author", "author")), "tranche_blocked")
        self.pilot.write_ledger([attempt("a", "en-01", "author", "author"), result("a", "ok", 500, 10)])
        capped = changed(auth, ["token_ceiling", "input_tokens"], 500)
        self.assertRefused(self.pilot.record(capped, attempt("b", "ru-05", "author", "author")),
                           "token_ceiling_reached")
        self.assertAccepted(self.pilot.record(changed(auth, ["token_ceiling", "input_tokens"], 501),
                                              attempt("b", "ru-05", "author", "author")))


    # Negative (rev2 F2): an unreported usage figure blocks further attempts instead of counting as 0 tokens.
    def test_unknown_usage_blocks_attempts(self) -> None:
        auth = build_auth()
        next_attempt = attempt("b", "ru-05", "author", "author")
        for usage in (("not_reported", 10), (10, "not_reported")):
            with self.subTest(usage=usage):
                self.pilot.write_ledger([attempt("a", "en-01", "author", "author"), result("a", "ok", *usage)])
                self.assertRefused(self.pilot.record(auth, next_attempt), "token_usage_unknown")
        self.pilot.write_ledger([attempt("a", "en-01", "author", "author"), result("a", "ok", 10, 10)])
        self.assertAccepted(self.pilot.record(auth, next_attempt))

    # Negative (rev2): a missing or emptied ledger is never silently a fresh one; only an explicit
    # tranche-1 --init on an absent file starts one. Erasing a spent ledger is covered by the anchor
    # (SpendingBoundaryTests); here the anchor is genesis so only the --init rule decides.
    def test_ledger_init_is_explicit(self) -> None:
        auth = build_auth()
        first = attempt("a", "en-01", "author", "author")
        self.assertRefused(self.pilot.record(auth, first), "ledger_missing")
        self.assertRefused(self.pilot.record(build_auth(2), attempt("a", *pc.planned_slots(SPEC, 2)[0], tranche=2),
                                             init=True), "ledger_init_scope")
        self.assertAccepted(self.pilot.record(auth, first, init=True))
        self.assertRefused(self.pilot.record(auth, result("a"), init=True), "ledger_already_initialized")
        pc.ledger_path(self.pilot.root).write_text("")
        self.pilot.set_anchor(0, pc.GENESIS)
        self.assertRefused(self.pilot.record(auth, result("a")), "ledger_missing")
        self.assertRefused(self.pilot.record(auth, first, init=True), "ledger_already_initialized")


class SpendingBoundaryTests(PilotTestCase):
    """TASK-261006-1upioy: the spending entrypoint (record-budget) carries the release and continuity gates."""

    tranche1 = ReleaseTests.tranche1
    release = ReleaseTests.release
    release_args = ReleaseTests.release_args

    def ledger_bytes(self) -> bytes:
        path = pc.ledger_path(self.pilot.root)
        return path.read_bytes() if path.exists() else b""

    def record2(self, report: bytes | None, release: object | None, **kwargs: object
                ) -> subprocess.CompletedProcess[str]:
        entry = attempt("t2", *pc.planned_slots(SPEC, 2)[0], tranche=2)
        return self.pilot.record(build_auth(2), entry, False, *self.release_args(report, release, **kwargs))

    # Negative (reviewer bound test_bound_record_without_release): after a really STOPPED tranche 1, a
    # syntactically valid tranche-2 authorization cannot append a tranche-2 attempt through record-budget,
    # with no release, the real report, a forged report or a missing prior; the ledger is byte-unchanged.
    # Positive control: an eligible tranche 1 plus its release admits the attempt and counts it.
    def test_record_budget_requires_release(self) -> None:
        stopped = self.tranche1(full_tranche(outcome_for={("en-01", "author", "author"): "refusal"}), 2)
        before = self.ledger_bytes()
        forged_body = json.loads(stopped)
        forged_body.update(failed_gates=[], unreliable_triggers=[], eligible_for_owner_release=True)
        forged = pc.render(forged_body)
        cases = [
            (self.record2(None, None), "release_missing"),
            (self.record2(None, self.release(stopped), prior=False), "release_evidence_missing"),
            (self.record2(stopped, self.release(stopped)), "release_without_held_gates"),
            (self.record2(stopped, self.release(stopped, token_overrun_accepted=True)), "release_without_held_gates"),
            (self.record2(forged, self.release(forged)), "release_report_not_recomputed"),
            (self.record2(None, self.release(forged)), "release_not_bound_to_report"),
        ]
        for outcome, code in cases:
            with self.subTest(code=code):
                self.assertRefused(outcome, code)
        self.assertEqual(self.ledger_bytes(), before)
        self.pilot.reset()
        eligible = self.tranche1(full_tranche(), 0)
        before = self.ledger_bytes()
        self.assertRefused(self.record2(None, None), "release_missing")
        report = self.assertAccepted(self.record2(eligible, self.release(eligible)))
        self.assertEqual((report["tranche_attempts"], report["global_attempts"]), (1, 74))
        self.assertTrue(self.ledger_bytes().startswith(before) and len(self.ledger_bytes()) > len(before))

    # Negative (reviewer bound test_bound_delete_reinit): once attempts are anchored, deleting, emptying,
    # truncating or rewriting the ledger is refused before any append, including --init; a missing,
    # malformed, in-root or non-toy anchor fails closed. Positive control: an intact ledger keeps appending.
    # Bound: the toy file anchor is operator-reachable; resetting the anchor too is not detected (no claim).
    def test_ledger_reset_refused(self) -> None:
        auth = build_auth()
        first, second = attempt("a", "en-01", "author", "author"), attempt("b", "ru-05", "author", "author")
        self.assertAccepted(self.pilot.record(auth, first, init=True))
        self.assertAccepted(self.pilot.record(auth, result("a")))
        report = self.assertAccepted(self.pilot.record(auth, second))
        self.assertEqual((report["global_attempts"], report["anchor_trust"]), (2, pc.ANCHOR_TRUST))
        spent = self.ledger_bytes()
        lines = spent.decode().splitlines(keepends=True)
        path = pc.ledger_path(self.pilot.root)
        rewritten = "".join(line + "\n" for line in chain([first, result("a"), dict(second, unit="ru-06")]))
        tampered = [
            ("deleted-init", None, True),
            ("emptied", b"", False),
            ("truncated", "".join(lines[:2]).encode(), False),
            ("rewritten", rewritten.encode(), False),
        ]
        for name, data, init in tampered:
            with self.subTest(name=name):
                if data is None:
                    path.unlink()
                else:
                    path.write_bytes(data)
                self.assertRefused(self.pilot.record(auth, first if init else result("b"), init),
                                   "ledger_continuity_mismatch")
                self.assertRefused(self.pilot.cli("preflight", auth), "ledger_continuity_mismatch")
                path.write_bytes(spent)
        anchor = self.pilot.anchor.read_bytes()
        in_root = self.pilot.root / "owner" / "anchor.json"
        in_root.write_bytes(anchor)
        anchors = [
            (f"toy-file:{self.pilot.anchor}.absent", "anchor_missing"),
            (f"toy-file:{in_root}", "anchor_inside_operator_root"),
            (f"owner-kms:{self.pilot.anchor}", "trusted_anchor_unavailable"),
        ]
        for spec, code in anchors:
            with self.subTest(anchor=spec):
                self.assertRefused(self.pilot.record(auth, result("b"), anchor=spec), code)
        for body in ({"schema": pc.ANCHOR_SCHEMA, "seq": 0, "head_sha256": "1" * 64},
                     {"schema": pc.ANCHOR_SCHEMA, "seq": -1, "head_sha256": pc.GENESIS},
                     {"schema": pc.ANCHOR_SCHEMA, "seq": 3, "head_sha256": "X" * 64}):
            with self.subTest(anchor=body):
                write_json(self.pilot.anchor, body)
                self.assertRefused(self.pilot.record(auth, result("b")), "anchor_malformed")
        self.pilot.anchor.write_bytes(anchor)
        self.assertEqual(self.ledger_bytes(), spent)
        self.assertAccepted(self.pilot.record(auth, result("b")))


class RobustnessTests(PilotTestCase):
    """rev2 F3: malformed values through every subcommand are typed refusals, never tracebacks."""

    # Negative: every ledger identifier of the wrong JSON type is refused as bad_field_type.
    def test_unhashable_ledger_ids_refused(self) -> None:
        auth = build_auth()
        for field in ("call_id", "unit", "role", "slot", "model_id", "reasoning_effort", "retry_of"):
            with self.subTest(field=field):
                self.pilot.reset()
                entry = dict(attempt("x", "en-01", "author", "author"), **{field: ["x"]})
                outcome = self.pilot.record(auth, entry, init=True)
                self.assertNotIn("Traceback", outcome.stderr)
                self.assertRefused(outcome, "bad_field_type")
        for field, value in (("call_id", ["a"]), ("outcome", {"ok": 1})):
            with self.subTest(result_field=field):
                self.pilot.write_ledger([attempt("a", "en-01", "author", "author")])
                self.assertRefused(self.pilot.record(auth, dict(result("a"), **{field: value})), "bad_field_type")
        self.pilot.write_ledger([dict(attempt("a", "en-01", "author", "author"), call_id={"x": 1})])
        self.assertRefused(self.pilot.cli("validate-ledger", auth), "bad_field_type")

    # Negative: unhashable label/control call ids give REFUSE bad_field_type and advance outcome unknown.
    def test_unhashable_records_ids_report_unknown(self) -> None:
        def label(r):
            r["units"]["en-01"]["labels"]["v"]["L1"]["call_id"] = ["x"]

        def control(r):
            r["preservation_controls"]["control-en-1"]["call_id"] = {"x": 1}

        for edit in (label, control):
            with self.subTest(edit=edit.__name__):
                outcome = self.pilot.advance(full_tranche(), edit=edit)
                self.assertRefused(outcome, "bad_field_type")
                self.assertEqual(json.loads(outcome.stdout)["outcome"], "unknown")

    # Negative: a type error that escapes every typed check is still REFUSE malformed_input + outcome unknown.
    def test_cli_backstop_refuses_type_errors(self) -> None:
        self.pilot.advance(full_tranche())
        stdout, stderr = io.StringIO(), io.StringIO()
        argv = ["advance-or-stop", "--frozen", str(self.pilot.frozen), "--root", str(self.pilot.root),
                "--auth", str(self.pilot.root / "owner" / "auth.json"),
                "--records", str(self.pilot.root / "owner" / "records.json")]
        with mock.patch.object(pc, "advance", side_effect=TypeError("unhashable type: 'list'")), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                code = pc.main(argv)
            except TypeError as error:
                code = error
        if not isinstance(code, int):
            self.fail(f"traceback escaped the CLI: {code!r}")
        self.assertEqual(code, 1)
        self.assertIn("REFUSE malformed_input:", stderr.getvalue())
        self.assertEqual(json.loads(stdout.getvalue())["outcome"], "unknown")


class RecordsTests(PilotTestCase):
    # Positive control: complete toy records bound to the ledger validate.
    def test_valid_records(self) -> None:
        self.assertAccepted(self.pilot.advance(full_tranche(), command="validate-records"))

    # Negative: effect fields, unbound labels, unsupported twin claims and ledger drift fail closed.
    def test_records_refusals(self) -> None:
        def unit(edit):
            return lambda r: edit(r["units"]["en-01"])

        def first_evidence(r):
            evidence = r["units"]["en-01"]["evidence"]
            del evidence[next(iter(evidence))]

        cases = [
            (lambda r: r.update(on_off_delta="1/3"), "unknown_key"),
            (unit(lambda u: u.update(oracle_on_verdicts={})), "unknown_key"),
            (unit(lambda u: u["labels"]["v"]["L1"].update(effect=True)), "unknown_key"),
            (lambda r: r.update(ledger_sha256="0" * 64), "records_ledger_mismatch"),
            (lambda r: r["units"].pop("en-11"), "records_units_mismatch"),
            (first_evidence, "evidence_calls_mismatch"),
            (unit(lambda u: u["evidence"].update({next(iter(u["evidence"])): "plausible"})), "unknown_evidence_value"),
            (unit(lambda u: u["labels"]["v"]["L1"].update(call_id=u["labels"]["v"]["L2"]["call_id"])),
             "label_not_bound_to_call"),
            (unit(lambda u: u["labels"]["t"]["L1"].update(call_id=u["labels"]["v"]["L1"]["call_id"])),
             "label_not_bound_to_call"),
            (unit(lambda u: u["labels"]["t"]["L2"].update(target=True)), "twin_validity_unsupported"),
            (unit(lambda u: u.update(twin="adjudicated")), "twin_adjudication_unbound"),
            (unit(lambda u: u.update(operator_minutes=-1)), "bad_labor_minutes"),
            (lambda r: r["preservation_controls"].update(
                {"control-en-3": r["preservation_controls"]["control-en-1"]}), "preservation_controls_mismatch"),
            (lambda r: r["preservation_controls"]["control-ru-2"].update(
                call_id=r["preservation_controls"]["control-ru-1"]["call_id"]), "control_not_bound_to_call"),
            (lambda r: r.update(human_intake={"mode": "human", "intake_report_sha256": ""}), "unknown_key"),
        ]
        for edit, code in cases:
            with self.subTest(code=code):
                self.assertRefused(self.pilot.advance(full_tranche(), edit=edit, command="validate-records"), code)

    # Negative (rev2): "adjudicated" carries no bound adjudication return, so it is refused even with human labelling.
    def test_adjudicated_twin_refused_in_human_mode(self) -> None:
        auth = build_auth(mode="human", roster_sha256="0" * 64)
        ok = self.pilot.advance(full_tranche(), auth=auth, command="validate-records")
        self.assertAccepted(ok)
        outcome = self.pilot.advance(full_tranche(), auth=auth, command="validate-records",
                                     edit=lambda r: r["units"]["en-01"].update(twin="adjudicated"))
        self.assertRefused(outcome, "twin_adjudication_unbound")

    # Negative: a malformed records file yields outcome unknown, never a stop-or-advance verdict.
    def test_unreadable_records_report_unknown(self) -> None:
        auth = build_auth()
        self.pilot.write_ledger(full_tranche())
        bad = self.pilot.root / "owner" / "bad.json"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_text("{not json")
        outcome = self.pilot.cli("advance-or-stop", auth, "--records", bad)
        self.assertRefused(outcome, "malformed_json")
        self.assertEqual(json.loads(outcome.stdout)["outcome"], "unknown")


class AdvancementTests(PilotTestCase):
    def report(self, entries, expect: int, **kwargs) -> dict[str, object]:
        outcome = self.pilot.advance(entries, **kwargs)
        self.assertIn(outcome.returncode, (0, 2) if expect is None else (expect,), outcome.stdout + outcome.stderr)
        return json.loads(outcome.stdout)

    # Positive control: every gate holds; the report is eligible for an owner release but releases nothing.
    def test_all_gates_hold_without_release(self) -> None:
        report = self.report(full_tranche(), 0)
        self.assertEqual(report["failed_gates"], [])
        self.assertEqual(report["inputs_used"], list(SPEC["advancement"]["inputs"]))
        self.assertEqual((report["outcome"], report["eligible_for_owner_release"], report["automatic_release"]),
                         ("inconclusive", True, False))

    # Boundary: T1 complete units are 3/3 — one unit missing one call stops the tranche.
    def test_complete_units_strict(self) -> None:
        report = self.report(full_tranche(skip={("ru-05", "editor", "t-on")}), 2)
        self.assertIn("complete_unit_rate", report["failed_gates"])
        self.assertEqual(report["metrics"]["complete_units"], "2/3")

    # Boundary: T1 twin-valid units are 3/3 — one invalid twin stops the tranche.
    def test_twin_valid_strict(self) -> None:
        report = self.report(full_tranche(), 2, edit=lambda r: r["units"]["en-11"].update(twin="invalid"))
        self.assertEqual(report["failed_gates"], ["twin_valid_rate"])

    # Boundary: evidence-invalid 7/73 holds, 8/73 fails the 1/10 gate, 19/73 trips the >1/4 unreliable trigger.
    # The same failures also make units incomplete; this test asserts only the evidence gate and trigger.
    def test_evidence_invalid_boundaries(self) -> None:
        slots = [s for s in pc.planned_slots(SPEC, 1) if s[0] != "fixed"]
        for count, failed, unreliable in ((7, False, False), (8, True, False), (18, True, False), (19, True, True)):
            with self.subTest(count=count):
                bad = set(slots[-count:])
                report = self.report(full_tranche(outcome_for={k: "semantic_failure" for k in bad}), None)
                self.assertEqual(report["metrics"]["evidence_invalid_rate"], f"{count}/73")
                self.assertEqual("evidence_invalid_rate" in report["failed_gates"], failed)
                self.assertEqual("evidence_invalid_rate" in report["unreliable_triggers"], unreliable)

    # Negative: evidence marked invalid in records counts exactly like a semantic failure.
    def test_invalid_evidence_counts(self) -> None:
        def mark(records):
            for cell in ("en-01", "ru-05", "en-11"):
                evidence = records["units"][cell]["evidence"]
                for cid in [c for c in evidence if "repeat" in c][:2] + [c for c in evidence if "out-" in c][:1]:
                    evidence[cid] = "invalid"

        report = self.report(full_tranche(), 2, edit=mark)
        self.assertEqual(report["metrics"]["evidence_invalid_rate"], "9/73")
        self.assertIn("evidence_invalid_rate", report["failed_gates"])

    # Boundary: agreement 5/6 holds, 4/6 fails 3/4, 2/6 trips the <1/2 trigger; ambiguity 1/6 holds, 2/6 fails 1/4.
    def test_label_agreement_and_ambiguity(self) -> None:
        def disagree(n):
            def edit(records):
                texts = [(c, t) for c in ("en-01", "ru-05", "en-11") for t in ("v",)] + [("en-01", "t")]
                for cell, text in texts[:n]:
                    label = records["units"][cell]["labels"][text]["L2"]
                    label["target"] = not label["target"]
                    if text == "t":
                        records["units"][cell]["twin"] = "invalid"
            return edit

        self.assertNotIn("label_target_agreement_rate", self.report(full_tranche(), 0, edit=disagree(1))["failed_gates"])
        two = self.report(full_tranche(), 2, edit=disagree(2))
        self.assertIn("label_target_agreement_rate", two["failed_gates"])
        self.assertEqual(two["unreliable_triggers"], [])
        four = self.report(full_tranche(), 2, edit=disagree(4))
        self.assertEqual(four["unreliable_triggers"], ["label_target_agreement_rate"])
        self.assertEqual(four["outcome"], "measurement-unreliable")

        def ambiguous(n):
            return lambda r: [r["units"][c]["labels"]["v"]["L1"].update(ambiguous=True) for c in ("en-01", "ru-05")[:n]]

        self.assertEqual(self.report(full_tranche(), 0, edit=ambiguous(1))["failed_gates"], [])
        self.assertEqual(self.report(full_tranche(), 2, edit=ambiguous(2))["failed_gates"], ["ambiguous_rate"])

    # Negative: one missed preservation control is unreliable, regardless of every other gate.
    def test_missed_preservation_control(self) -> None:
        report = self.report(full_tranche(), 2,
                             edit=lambda r: r["preservation_controls"]["control-ru-1"].update(verdict="missed"))
        self.assertEqual(report["unreliable_triggers"], ["preservation_control_missed"])
        self.assertEqual(report["outcome"], "measurement-unreliable")

    # Boundary: unit tokens ≤ 3/2 × 111,117 holds at 166,675 and fails at 166,676; unreported usage fails.
    def test_token_gate(self) -> None:
        self.assertEqual(self.report(full_tranche(usage=zero_but(166_675)), 0)["failed_gates"], [])
        self.assertEqual(self.report(full_tranche(usage=zero_but(166_676)), 2)["failed_gates"],
                         ["observed_tokens_per_unit"])
        unreported = zero_but(1)
        unreported[("en-01", "editor", "v-on")] = ("not_reported", 0)
        self.assertEqual(self.report(full_tranche(usage=unreported), 2)["failed_gates"], ["observed_tokens_per_unit"])

    # Boundary: projected T2 calls with 6 retries (ceil(126*79/73)=137) fit 138; 7 retries (139) do not.
    def test_projected_next_tranche_calls(self) -> None:
        self.assertEqual(self.report(full_tranche(retries=6), 0)["metrics"]["projected_next_tranche_calls"], 137)
        report = self.report(full_tranche(retries=7), 2)
        self.assertEqual((report["metrics"]["projected_next_tranche_calls"], report["failed_gates"]),
                         (139, ["projected_next_tranche_calls"]))

    # Negative: a quota stop blocks advancement even when everything else held.
    def test_quota_stop_blocks(self) -> None:
        entries = full_tranche(skip={("fixed", "preservation_auditor", "control-ru-2")})
        entries += [attempt("q", "fixed", "preservation_auditor", "control-ru-2"), result("q", "quota_stop")]
        report = self.report(entries, 2)
        self.assertEqual(report["failed_gates"], ["preservation_controls_detected", "tranche_not_blocked"])

    # Claim: human intake is valid only with a complete, digest-bound validate-intake report.
    def test_human_intake_gate(self) -> None:
        roster = write_json(self.pilot.root / "owner" / "roster.json", ROSTER)
        auth = build_auth(mode="human", roster_sha256=hashlib.sha256(roster.read_bytes()).hexdigest())
        complete = json.dumps({"status": "complete", "missing": [], "accepted": [], "rejected": []}).encode()
        blocked = json.dumps({"status": "blocked", "missing": ["p1"], "accepted": [], "rejected": []}).encode()
        self.assertEqual(self.report(full_tranche(), 0, auth=auth, intake=complete)["failed_gates"], [])
        self.assertEqual(self.report(full_tranche(), 2, auth=auth, intake=blocked)["failed_gates"],
                         ["human_intake_valid"])
        drift = self.report(full_tranche(), 2, auth=auth, intake=complete,
                            edit=lambda r: r["human_intake"].update(intake_report_sha256="0" * 64))
        self.assertEqual(drift["failed_gates"], ["human_intake_valid"])
        self.assertRefused(self.pilot.advance(full_tranche(), auth=auth), "intake_report_missing")

    # Claim: only the last rung can end measurement-feasible; earlier rungs wait for an owner release.
    def test_last_rung_outcome(self) -> None:
        report = self.report(full_tranche(3), 0, auth=build_auth(3))
        self.assertEqual((report["outcome"], report["eligible_for_owner_release"]), ("measurement-feasible", False))


BEHAVIORAL_CLASSES = ["SpecAndDryRunTests", "AuthorizationTests", "ReleaseTests", "LedgerTests",
                      "SpendingBoundaryTests", "RobustnessTests", "RecordsTests", "AdvancementTests"]

RECORD_RELEASE = "    lines = read_anchored_ledger(args)\n    check_release(args, spec, frame, auth)\n    if not lines"
CONTINUITY = ('    head = GENESIS if seq == 0 else (sha256_bytes(lines[seq - 1].encode("utf-8")) if len(lines) >= seq else None)\n'
              '    if head != anchor["head_sha256"]:')

# Each mutant keeps its gate present and narrows it to admit one member of the class it must reject.
# Columns: needle in tools/pilot_contract.py, replacement, the named test that must fail.
NARROWING_MUTANTS = [
    ('if auth["spec_sha256"] != PILOT_JSON_SHA256:',
     'if auth["spec_sha256"] not in (PILOT_JSON_SHA256, cc.PREREG_JSON_SHA256):', "test_mismatched_fields_refused"),
    ('if not _positive_int(auth["call_cap"]) or auth["call_cap"] != tranche_cap(spec, tranche):',
     'if not _positive_int(auth["call_cap"]) or auth["call_cap"] > tranche_cap(spec, tranche) + 1:',
     "test_mismatched_fields_refused"),
    ('if families["labeller_L1"] == families["labeller_L2"]:',
     'if families["labeller_L1"] == families["labeller_L2"] != "fam-b":', "test_mismatched_fields_refused"),
    ('if families[labeller] in (families["oracle"], families["editor"]):',
     'if families[labeller] in (families["oracle"],):', "test_mismatched_fields_refused"),
    ('for judge in ("oracle", "preservation_auditor"):', 'for judge in ("oracle",):',
     "test_mismatched_fields_refused"),
    ('or auth["output_root"].rstrip("/") != expected_root:',
     'or not auth["output_root"].startswith(expected_root):', "test_mismatched_fields_refused"),
    ('if auth["approved_by"] != "owner" or', 'if auth["approved_by"] not in ("owner", "agent") or',
     "test_mismatched_fields_refused"),
    ('if out.exists() and any(out.iterdir()):', 'if out.exists() and any(p.suffix != ".json" for p in out.iterdir()):',
     "test_output_root_must_be_empty"),
    ('if human_l2.get("kind") == "human" and human_l2["labeller_id"] not in roles:',
     'if human_l2.get("kind") == "human" and human_l2["labeller_id"] not in roles and "agent" not in human_l2["labeller_id"]:',
     "test_human_roster_and_human_l2"),
    ('if tranche > 1:', 'if tranche > 2:', "test_release_gate"),
    ('if release["advance_report_sha256"] != sha256_bytes(report_bytes):',
     'if release["advance_report_sha256"] not in (sha256_bytes(report_bytes), "0" * 64):', "test_release_gate"),
    ('if not (overrun_only and release["token_overrun_accepted"] is True):',
     'if not (overrun_only or release["token_overrun_accepted"] is True):', "test_release_refused_for_failed_gates"),
    ('                        or prior[-1:] != [entry["retry_of"]]:',
     '                        or prior[-1:] != [entry["retry_of"]] and len(prior) > 2:', "test_retry_and_reroll_rules"),
    ('if original is None or outcome != "transport_failure"',
     'if original is None or outcome not in ("transport_failure", "semantic_failure")',
     "test_retry_and_reroll_rules"),
    ('            elif prior:', '            elif prior and entry["role"] != "editor":', "test_retry_and_reroll_rules"),
    ('if key not in allowed[t]:', 'if key not in allowed[t] and entry["unit"] != "ru-09":', "test_attempt_binding"),
    ('!= (entry["model_id"], entry["reasoning_effort"]):',
     '[:1] != (entry["model_id"], entry["reasoning_effort"])[:1]:', "test_attempt_binding"),
    ('if per_tranche[t] > tranche_cap(spec, t):', 'if per_tranche[t] > tranche_cap(spec, t) + 1:',
     "test_tranche_cap_boundary"),
    ('if t in blocked:', 'if t in blocked and entry["unit"] != "ru-05":', "test_quota_stop_and_token_ceiling"),
    ('if any(used[field] >= auth["token_ceiling"][field] for field in used):',
     'if any(used[field] > auth["token_ceiling"][field] for field in used):', "test_quota_stop_and_token_ceiling"),
    ('or entry.get("prev_sha256") != previous:', 'or entry.get("prev_sha256") not in (previous, GENESIS) and number < 3:',
     "test_chain_tamper_refused"),
    ('if records["ledger_sha256"] != sha256_bytes(ledger_bytes):',
     'if records["ledger_sha256"] not in (sha256_bytes(ledger_bytes), "0" * 64):', "test_records_refusals"),
    ('if not isinstance(evidence, dict) or set(evidence) != unit_ok:',
     'if not isinstance(evidence, dict) or set(evidence) - unit_ok:', "test_records_refusals"),
    ('if any(twin[l] is None or twin[l]["target"] is not False', 'if any(twin[l] is None or twin["L1"]["target"] is not False',
     "test_records_refusals"),
    ('if outcome in ("semantic_failure", "refusal"):', 'if outcome in ("refusal",):',
     "test_evidence_invalid_boundaries"),
    ('return records["units"][unit]["evidence"][final]', 'return "valid"', "test_invalid_evidence_counts"),
    ('complete = sum(1 for cell in cells if all(statuses[(cell, r, s)] == "valid" for r, s in UNIT_SLOTS))',
     'complete = sum(1 for cell in cells if all(statuses[(cell, r, s)] != "invalid" for r, s in UNIT_SLOTS))',
     "test_complete_units_strict"),
    ('twin_valid = sum(1 for cell in cells if records["units"][cell]["twin"] != "invalid")',
     'twin_valid = sum(1 for cell in cells if records["units"][cell]["twin"] != "invalid") + 1',
     "test_twin_valid_strict"),
    ('if l1 is not None and l2 is not None and l1["target"] == l2["target"]:',
     'if l1 is not None and l2 is not None and (l1["target"] == l2["target"] or text == "v"):',
     "test_label_agreement_and_ambiguity"),
    ('if l1 is None or l2 is None or l1["ambiguous"] or l2["ambiguous"]:',
     'if l1 is None or l2 is None or l1["ambiguous"] and l2["ambiguous"]:', "test_label_agreement_and_ambiguity"),
    ('missed = sorted(c for c, v in controls.items() if v["verdict"] == "missed")',
     'missed = sorted(c for c, v in controls.items() if v["verdict"] == "missed" and c != "control-ru-1")',
     "test_missed_preservation_control"),
    ('if usage is None or "not_reported" in (usage["input_tokens"], usage["output_tokens"]):',
     'if usage is None or "not_reported" == usage["input_tokens"] == usage["output_tokens"]:',
     "test_token_gate"),
    ('projected = math.ceil(Fraction(next_planned * attempts, attempted)) if attempted else None',
     'projected = math.floor(Fraction(next_planned * attempts, attempted)) if attempted else None',
     "test_projected_next_tranche_calls"),
    ('"tranche_not_blocked": tranche not in state["blocked"],', '"tranche_not_blocked": True,',
     "test_quota_stop_blocks"),
    ('and report.get("status") == "complete" and report.get("missing") == []',
     'and report.get("status") in ("complete", "blocked")', "test_human_intake_gate"),
    ('elif failed or tranche < spec["ramp"]["max_rung"]:', 'elif failed:', "test_all_gates_hold_without_release"),
    # rev2 F1: the prior report is recomputed; each mutant trusts the operator copy for an "eligible" report.
    ('if args.prior_report is not None and _read_bytes(args.prior_report) != render(recomputed):',
     ('if args.prior_report is not None and _read_bytes(args.prior_report) != render(recomputed)'
      ' and b\'"eligible_for_owner_release": true\' not in _read_bytes(args.prior_report):'),
     "test_forged_prior_report_refused"),
    ('recomputed = recompute_prior_report(args, spec, frame, tranche)',
     ('recomputed = json.loads(_read_bytes(args.prior_report)) if args.prior_report and'
      ' b\'"eligible_for_owner_release": true\' in _read_bytes(args.prior_report)'
      ' else recompute_prior_report(args, spec, frame, tranche)'), "test_forged_prior_report_refused"),
    ('if entry["tranche"] == tranche - 1 and max(later) > prefix:',
     'if entry["tranche"] == tranche - 1 and max(later) > prefix + 1:', "test_prior_tranche_extended_refused"),
    # rev2 F2
    ('if release["token_overrun_accepted"] is True and metrics["observed_tokens_per_unit"] is None:',
     ('if release["token_overrun_accepted"] is True and metrics["observed_tokens_per_unit"] is None'
      ' and release["cited_observed_tokens_per_unit"] is not None:'), "test_unobserved_tokens_overrun_refused"),
    ('                return None\n            for field in totals:',
     '                continue\n            for field in totals:', "test_unknown_usage_blocks_attempts"),
    # rev2 F3
    ('_ids(entry, ("call_id", "unit", "role", "slot", "model_id", "reasoning_effort", "retry_of"), where)',
     '_ids(entry, ("call_id", "unit", "role", "slot", "model_id", "reasoning_effort"), where)',
     "test_unhashable_ledger_ids_refused"),
    ('if field in entry and (not isinstance(entry[field], str) or not entry[field]):',
     'if field in entry and (not isinstance(entry[field], (str, list)) or not entry[field]):',
     "test_unhashable_ledger_ids_refused"),
    ('                if not isinstance(label["call_id"], str):',
     '                if not isinstance(label["call_id"], (str, list)):', "test_unhashable_records_ids_report_unknown"),
    ('except (ContractError, TypeError, KeyError, AttributeError, ValueError) as error:',
     'except (ContractError, KeyError, AttributeError, ValueError) as error:', "test_cli_backstop_refuses_type_errors"),
    # rev2 ledger init and adjudication
    ('if not lines and not args.init:', 'if not lines and not args.init and not ledger_path(args.root).exists():',
     "test_ledger_init_is_explicit"),
    ('if args.init and auth["tranche"] != 1:', 'if args.init and auth["tranche"] not in (1, 2):',
     "test_ledger_init_is_explicit"),
    ('if args.init and ledger_path(args.root).exists():',
     'if args.init and ledger_path(args.root).exists() and read_ledger(args.root):', "test_ledger_init_is_explicit"),
    ('if unit["twin"] == "adjudicated":',
     'if unit["twin"] == "adjudicated" and auth["human_labelling"]["mode"] != "human":',
     "test_adjudicated_twin_refused_in_human_mode"),
    # TASK-261006-1upioy spending boundary: each mutant admits one spend the gate must refuse.
    (RECORD_RELEASE, RECORD_RELEASE.replace("    check_release(", "    if args.release is not None:\n        check_release("),
     "test_record_budget_requires_release"),
    (CONTINUITY, CONTINUITY.replace("if head !=", "if head is not None and head !="), "test_ledger_reset_refused"),
    ('    check_continuity(lines, read_anchor(anchor_path(args.anchor, args.root)))',
     ('    check_continuity(lines, read_anchor(anchor_path(args.anchor, args.root)) if lines'
      ' else {"seq": 0, "head_sha256": GENESIS})'), "test_ledger_reset_refused"),
    ('if path.is_relative_to(root.resolve()):', 'if path.is_relative_to(root.resolve() / ".temp"):',
     "test_ledger_reset_refused"),
]

# Token-preserving mutants: the searched-for literal stays in the source and the behavior changes.
TOKEN_PRESERVING_MUTANTS = [
    # Keeps the `check_release(` call in record-budget and only skips it when the cited prior report says eligible.
    (RECORD_RELEASE, RECORD_RELEASE.replace(
        "    check_release(", "    if not (args.prior_report and b'\"eligible_for_owner_release\": true' in"
        " _read_bytes(args.prior_report)):\n        check_release("), "test_record_budget_requires_release"),
    ('if any(OWNER_PLACEHOLDER in text for text in _strings(auth)):',
     'if any(text.startswith(OWNER_PLACEHOLDER) for text in _strings(auth)):',
     "test_template_refused_until_owner_fills_it"),
    ('if auth["cells"] != spec["cell_schedule"][str(tranche)]:',
     'if sorted(auth["cells"]) != sorted(spec["cell_schedule"][str(tranche)]):', "test_mismatched_fields_refused"),
    ('if (spec["spec_id"], spec["version"]) != (PILOT_SPEC_ID, "1.3")',
     'if (spec["spec_id"], spec["version"]) != (PILOT_SPEC_ID, "1.3") and False',
     "test_spec_identity_checked_behind_digest"),
    ('"evidence_invalid_rate": evidence_rate is not None\n        and evidence_rate <= _fraction(gates_spec["evidence_invalid_rate_max"]),',
     '"evidence_invalid_rate": evidence_rate is not None\n        and evidence_rate <= _fraction(gates_spec["evidence_invalid_rate_max"]) * 2,',
     "test_evidence_invalid_boundaries"),
]


def run_mutant(needle: str, replacement: str, frozen: Path) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for directory in ("cores", "fixtures", "tests", "tools", ".spec"):
            shutil.copytree(REPOSITORY_ROOT / directory, root / directory,
                            ignore=shutil.ignore_patterns("__pycache__"))
        tool = root / "tools" / "pilot_contract.py"
        source = tool.read_text(encoding="utf-8")
        if source.count(needle) != 1:
            raise AssertionError(f"mutation needle not unique: {needle}")
        tool.write_text(source.replace(needle, replacement), encoding="utf-8")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **{FROZEN_ENV: str(frozen)})
        return subprocess.run([sys.executable, "-m", "unittest", *(f"tests.test_pilot_contract.{c}"
                                                                    for c in BEHAVIORAL_CLASSES)],
                              cwd=root, capture_output=True, text=True, check=False, env=env)


@unittest.skipIf(os.environ.get(FROZEN_ENV), "inside a mutant run")
class MutantTests(unittest.TestCase):
    # Claim: every narrowing and token-preserving mutant is killed by its named behavioral test.
    def test_every_mutant_is_killed_by_named_test(self) -> None:
        frozen = frozen_dir()
        mutants = NARROWING_MUTANTS + TOKEN_PRESERVING_MUTANTS
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
            results = list(pool.map(lambda m: run_mutant(m[0], m[1], frozen), mutants))
        report = []
        for (needle, _, test_name), outcome in zip(mutants, results):
            killed = outcome.returncode != 0 and f"FAIL: {test_name} (" in outcome.stderr
            report.append({"killed": killed, "test": test_name, "needle": needle})
        out = REPOSITORY_ROOT / ".temp" / "TASK-261006-1upioy" / "mutants.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2))
        self.assertEqual([r for r in report if not r["killed"]], [], "surviving mutants")


if __name__ == "__main__":
    unittest.main()
