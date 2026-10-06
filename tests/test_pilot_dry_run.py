"""Offline tests for the pilot v1.3 dry-run executor (tools/pilot_dry_run.py).

Every unit, response, authority and anchor here is a synthetic toy. A pass proves
the executor wires the accepted prompt, evidence and spending tools in the stated
order on these inputs; it proves nothing about a real model, verdict or cost.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOL = REPOSITORY_ROOT / "tools" / "pilot_dry_run.py"
sys.path.insert(0, str(REPOSITORY_ROOT))

from tests.test_corpus_contract import frozen_dir
from tools import pilot_dry_run as dr
from tools.corpus_contract import ContractError

FROZEN = frozen_dir()
FRAME = dr.cc.load_frozen(FROZEN)
EVALUATOR = dr.pp.load_evaluator(FROZEN)
SPEC = dr.pc.load_pilot_spec()
CEILING = {"input_tokens": 10_000_000, "output_tokens": 10_000_000}
EXPECTED_INVALID = {"en-11.fact_inventory.v": "wrong_document", "en-11.oracle.out-v-on": "semantic_failure",
                    "ru-05.labeller_L1.t": "document_sha_mismatch", "ru-05.oracle.src-v": "quote_not_in_document"}


def execute(faults: dict | None = None, ceiling: dict | None = None) -> tuple[dict, dr.Executor]:
    with tempfile.TemporaryDirectory() as tmp:
        executor = dr.Executor(Path(tmp), FRAME, SPEC, EVALUATOR, ceiling or CEILING,
                               dr.FAULTS if faults is None else faults)
        return executor.run(), executor


def refusal(faults: dict | None = None, ceiling: dict | None = None) -> tuple[str, dr.Executor]:
    with tempfile.TemporaryDirectory() as tmp:
        executor = dr.Executor(Path(tmp), FRAME, SPEC, EVALUATOR, ceiling or CEILING,
                               dr.FAULTS if faults is None else faults)
        try:
            executor.run()
        except ContractError as error:
            return error.code, executor
        return "admitted", executor


def cli(*arguments: object) -> subprocess.CompletedProcess[str]:
    """Drive the production CLI entry point."""

    return subprocess.run([sys.executable, str(TOOL), *(str(a) for a in arguments)], cwd=REPOSITORY_ROOT,
                          capture_output=True, text=True, check=False)


class DryRunTests(unittest.TestCase):
    # Claim: the valid control runs all 73 planned tranche-1 slots once (cap 100), every response is
    # evidence-valid, twins hold, and the report is offline, toy and never live-ready.
    def test_valid_control(self) -> None:
        report, executor = execute(faults={})
        self.assertEqual((report["planned_calls"], report["call_cap"], report["attempts"]), (73, 100, 73))
        self.assertEqual(report["transport_calls"], 73)
        self.assertEqual(report["invalid"], {})
        self.assertEqual(report["simulated_advance"]["simulated_failed_gates"], [])
        self.assertEqual(report["simulated_advance"]["metrics"]["twin_valid_units"], "3/3")
        self.assertEqual((report["live_calls_made"], report["live_ready"]), (0, False))
        self.assertIn("simulated-not-observed", report["usage_source"])
        self.assertEqual(len(executor.transport.calls), len(set(executor.transport.calls)))

    # Claim: auditor verdicts come from the responses: all four controls answering "missed" propagate
    # as missed and trip the unreliable trigger; a garbled verdict leaves its control not evaluated.
    def test_auditor_missed_propagates(self) -> None:
        missed = {("fixed", "preservation_auditor", c): "auditor_missed" for c in dr.pc.CONTROL_IDS}
        report, _ = execute(faults=missed)
        advance = report["simulated_advance"]
        self.assertEqual(advance["metrics"]["preservation_controls_missed"], sorted(dr.pc.CONTROL_IDS))
        self.assertIn("preservation_controls_detected", advance["simulated_failed_gates"])
        self.assertIn("preservation_control_missed", advance["simulated_unreliable_triggers"])
        self.assertEqual(dr.auditor_verdict(b'{"verdict":"maybe"}'), ("invalid", "auditor_verdict_missing"))
        valid, _ = execute(faults={})
        self.assertEqual(valid["simulated_advance"]["metrics"]["preservation_controls_missed"], [])
        self.assertEqual(valid["controls_not_evaluated"], [])

    # Claim: every synthetic report, including the fully passing simulated control, is ineligible for
    # owner release at every level and carries no observed-labeled token figure.
    def test_simulation_never_release_eligible_or_observed(self) -> None:
        for faults in ({}, None):
            report, _ = execute(faults=faults)
            self.assertNotIn("advance", report)
            self.assertFalse(report["eligible_for_owner_release"])
            advance = report["simulated_advance"]
            self.assertFalse(advance["eligible_for_owner_release"])
            self.assertTrue(advance["release_eligibility"].startswith("ineligible"))
            self.assertTrue(advance["simulated_outcome"].startswith("simulated:"))
            self.assertNotIn("observed", json.dumps(advance).replace("not-observed", ""))
            self.assertIn("not-evaluated", advance["metrics"]["human_intake_valid"])

    # Claim: each named toy fault is refused by the accepted validator through the executor and stays
    # invalid (no reroll); the transport failure is retried exactly once and both attempts count.
    def test_faults_stay_invalid_and_retry_counts(self) -> None:
        report, executor = execute()
        self.assertEqual(report["invalid"], EXPECTED_INVALID)
        self.assertEqual(report["attempts"], 74)
        self.assertIn("en-01.oracle.src-v.retry", executor.transport.calls)
        self.assertEqual(report["simulated_advance"]["metrics"]["evidence_invalid_rate"], "4/73")
        self.assertEqual(report["simulated_advance"]["metrics"]["twin_valid_units"], "2/3")
        self.assertIn("twin_valid_rate", report["simulated_advance"]["simulated_failed_gates"])

    # Claim: no response is requested before its budget attempt is the newest ledger line.
    def test_every_response_follows_its_budget_attempt(self) -> None:
        report, executor = execute()
        sends = [e for e in executor.events if e["event"] == "response"]
        budgets = [e["call_id"] for e in executor.events if e["event"] == "budget"]
        self.assertEqual(len(sends), report["attempts"])
        for index, event in enumerate(executor.events):
            if event["event"] == "response":
                self.assertEqual(executor.events[index - 1], {"event": "budget", "call_id": event["call_id"]})
        self.assertEqual(budgets, executor.transport.calls)

    # Claim: the transport refuses a call that has no open budget attempt (guard negative control).
    def test_transport_refuses_unbudgeted_call(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            transport = dr.SimulatedTransport(Path(tmp), {})
            with self.assertRaises(ContractError) as caught:
                transport.send("x", ("en-01", "author", "author"), "p", lambda fault: b"{}")
            self.assertEqual(caught.exception.code, "transport_before_budget")

    # Claim: a token-ceiling refusal from the accepted spending gate stops the run before any response
    # for the refused attempt; the positive control above shows the same run passes under a high ceiling.
    def test_budget_refusal_precedes_transport(self) -> None:
        code, executor = refusal(faults={}, ceiling={"input_tokens": 20_000, "output_tokens": 10_000_000})
        self.assertEqual(code, "token_ceiling_reached")
        self.assertEqual(len(executor.transport.calls), len([e for e in executor.events if e["event"] == "budget"]))
        self.assertLess(len(executor.transport.calls), 73)

    # Claim: core-on adds exactly the delimited core to the off prompt; an off prompt carrying the core is refused.
    def test_core_condition_signature(self) -> None:
        report, _ = execute(faults={})
        self.assertEqual(set(report["blind"]), set(SPEC["cell_schedule"]["1"]))
        original = dr.pp.build_prompt
        core = (FRAME["dir"] / "CORE.md").read_text(encoding="utf-8")

        def leaky(frame, evaluator, unit, role, slot, salt="pilot"):
            prompt = original(frame, evaluator, unit, role, slot, salt)
            return prompt + core if (role, slot) == ("editor", "t-off") else prompt

        with mock.patch.object(dr.pp, "build_prompt", leaky):
            self.assertEqual(refusal(faults={})[0], "core_condition_signature")

    # Claim: blind judge contexts are enforced by the accepted builder at run time: a unit whose note
    # leaks into a judged text is refused, and the valid control passes.
    def test_blind_leak_refused_through_executor(self) -> None:
        original = dr.toy_unit

        def leaky(cell):
            unit = original(cell)
            unit["violation_note"] = "Overall it went fine."
            return unit

        with mock.patch.object(dr, "toy_unit", leaky):
            self.assertEqual(refusal(faults={})[0], "blind_context_leak")

    # Claim: --live is always refused before anything runs, and toy authorities are never live-ready
    # (including a toy-prefixed signature that is not the executor's own constant).
    def test_live_refused_and_toy_never_live_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outcome = cli("run", "--frozen", FROZEN, "--workdir", Path(tmp) / "w", "--live")
            self.assertEqual(outcome.returncode, 1)
            self.assertIn("REFUSE live_transport_unavailable:", outcome.stderr)
            self.assertFalse((Path(tmp) / "w").exists())
        auth = dr.toy_authorization(SPEC, FRAME, CEILING)
        auth["signature"] = "toy-owner-approval"
        blockers = dr.live_blockers(auth, "owner-anchor:x")
        self.assertIn("authority is a toy record, not an owner signature", blockers)
        self.assertIn("no live transport exists in this executor", blockers)
        self.assertIn(dr.pc.ANCHOR_TRUST, dr.live_blockers(auth, "toy-file:/x"))

    # Claim: the CLI dry-run command reproduces the in-process fault run and exits 0.
    def test_cli_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outcome = cli("run", "--frozen", FROZEN, "--workdir", Path(tmp) / "w", "--scenario", "faults")
            self.assertEqual(outcome.returncode, 0, outcome.stderr)
            report = json.loads(outcome.stdout)
            self.assertEqual((report["attempts"], report["invalid"]), (74, EXPECTED_INVALID))
            again = cli("run", "--frozen", FROZEN, "--workdir", Path(tmp) / "w", "--scenario", "faults")
            self.assertIn("REFUSE workdir_not_fresh:", again.stderr)

    # Claim: the owner packet stays unsigned, not live-ready, names the dry-run-only executor and leaves
    # every token ceiling field to the owner.
    def test_owner_packet(self) -> None:
        outcome = cli("owner-packet", "--frozen", FROZEN)
        self.assertEqual(outcome.returncode, 0, outcome.stderr)
        packet = json.loads(outcome.stdout)
        self.assertFalse(packet["live_ready"])
        self.assertEqual((packet["planned_calls"], packet["call_cap"]), (73, 100))
        self.assertTrue(any("dry-run executor" in b for b in packet["live_blockers"]))
        self.assertFalse(any(b.startswith("no call executor") for b in packet["live_blockers"]))
        self.assertEqual(packet["token_ceiling_decision"]["input_tokens"], "OWNER:")
        self.assertEqual(packet["authorization_template"]["signature"], "OWNER:")


def narrowing_mutants() -> dict[str, tuple[object, str]]:
    """Each mutant keeps its gate and admits exactly one member of the rejected class."""

    real_validate, real_budget, real_classify = dr.pp.validate_evidence, dr.pc.record_budget, dr.classify
    real_auditor, real_synthetic = dr.auditor_verdict, dr.synthetic_report

    def admit_wrong_document(*args, **kwargs):
        try:
            return real_validate(*args, **kwargs)
        except ContractError as error:
            if error.code == "wrong_document":
                return {"status": "bound"}
            raise

    def skip_retry_budget(args, spec, frame):
        if '"retry_of"' in (args.entry or ""):
            return {}
        return real_budget(args, spec, frame)

    def ignore_ceiling_once(args, spec, frame):
        try:
            return real_budget(args, spec, frame)
        except ContractError as error:
            if error.code != "token_ceiling_reached":
                raise
            return {}

    def admit_semantic_retry(outcome, retry_of):
        return outcome in ("transport_failure", "semantic_failure") and retry_of is None

    def admit_toy_prefixed(auth, anchor):
        blockers = ["no live transport exists in this executor"]
        if auth.get("signature") == dr.TOY_SIGNATURE:
            blockers.append("authority is a toy record, not an owner signature")
        return blockers

    def admit_quote_miss(kind, body, *rest):
        verdict = real_classify(kind, body, *rest)
        return ("valid", "bound") if verdict[1] == "quote_not_in_document" else verdict

    def hardcode_detected(body):  # recreates rev1: the response verdict is ignored, "missed" admitted
        verdict = real_auditor(body)
        return ("valid", "detected") if verdict == ("valid", "missed") else verdict

    def pass_through_eligibility(report, not_evaluated):  # admits a gate-clean simulation as release-eligible
        result = real_synthetic(report, not_evaluated)
        result["eligible_for_owner_release"] = report["eligible_for_owner_release"]
        return result

    def observed_tokens_label(report, not_evaluated):  # simulated figure back under the observed label
        result = real_synthetic(report, not_evaluated)
        result["metrics"]["observed_tokens_per_unit"] = result["metrics"].pop("simulated_tokens_per_unit")
        return result

    return {
        "admit wrong_document": (mock.patch.object(dr.pp, "validate_evidence", admit_wrong_document),
                                 "test_faults_stay_invalid_and_retry_counts"),
        "retry attempt not budgeted": (mock.patch.object(dr.pc, "record_budget", skip_retry_budget),
                                       "test_every_response_follows_its_budget_attempt"),
        "token ceiling refusal ignored": (mock.patch.object(dr.pc, "record_budget", ignore_ceiling_once),
                                          "test_budget_refusal_precedes_transport"),
        "semantic failure rerolled": (mock.patch.object(dr, "may_retry", admit_semantic_retry),
                                      "test_faults_stay_invalid_and_retry_counts"),
        "toy-prefixed signature live-ready": (mock.patch.object(dr, "live_blockers", admit_toy_prefixed),
                                              "test_live_refused_and_toy_never_live_ready"),
        "quote miss admitted": (mock.patch.object(dr, "classify", admit_quote_miss),
                                "test_faults_stay_invalid_and_retry_counts"),
        "missed control hardcoded detected": (mock.patch.object(dr, "auditor_verdict", hardcode_detected),
                                              "test_auditor_missed_propagates"),
        "clean simulation release-eligible": (mock.patch.object(dr, "synthetic_report", pass_through_eligibility),
                                              "test_simulation_never_release_eligible_or_observed"),
        "simulated tokens labeled observed": (mock.patch.object(dr, "synthetic_report", observed_tokens_label),
                                              "test_simulation_never_release_eligible_or_observed"),
    }


class MutantTests(unittest.TestCase):
    # Claim: every narrowing mutant makes its named behavioural test fail; a survivor fails this test.
    def test_narrowing_mutants_are_killed(self) -> None:
        for name, (patch, test_name) in narrowing_mutants().items():
            with self.subTest(mutant=name):
                result = unittest.TestResult()
                with patch:
                    DryRunTests(test_name).run(result)
                self.assertTrue(result.failures or result.errors, f"mutant survived: {name} ({test_name})")


if __name__ == "__main__":
    unittest.main()
