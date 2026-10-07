"""Focused tests for the offline T1 continuation path (tools/pilot_t1.py prepare-continuation / run).

Every root here is synthetic and every native process is the fake transport; no model is called. The
decision files are explicit SYNTHETIC TEST FIXTURES, never owner decisions or signatures. A pass proves the
executor's import/carry/refusal mechanics on synthetic evidence; it proves nothing about the genuineness of a
real owner decision (the offline gate checks only distinctness and binding) or about real model output.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tests.test_pilot_t1 import FROZEN, Harness
from tools import pilot_t1 as t1

SYNTHETIC = "SYNTHETIC-TEST-FIXTURE; NOT AN OWNER DECISION; INELIGIBLE AS AUTHORITY\n"


def tree(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


class Continuation:
    """A stopped synthetic parent (author valid, Gemini transport failure with unknown usage) plus a child."""

    def __init__(self, tmp: Path, child_mode: str = "", parent_mode: str = "gemini-config-fail") -> None:
        self.parent = Harness(tmp / "p", parent_mode)
        self.parent_sha = self.parent.freeze()
        out = self.parent.run(self.parent_sha)
        assert "unknown_usage" in out.stderr, out.stderr
        self.ledger_sha = hashlib.sha256((self.parent.root / "ledger.jsonl").read_bytes()).hexdigest()
        self.child = tmp / "p" / "c1-root"
        self.env = dict(self.parent.env, FAKE_ROOT=str(self.child), FAKE_MODE=child_mode)
        self.decision = tmp / "decision.md"

    def prepare(self, parent_sha: str | None = None, ledger_sha: str | None = None):
        return self.parent.cli("prepare-continuation", "--root", self.child, "--parent-root", self.parent.root,
                               "--parent-manifest-sha256", parent_sha or self.parent_sha,
                               "--parent-ledger-sha256", ledger_sha or self.ledger_sha, "--frozen", FROZEN)

    def child_sha(self) -> str:
        return hashlib.sha256((self.child / "manifest.json").read_bytes()).hexdigest()

    def decide(self, text: str | None = None) -> Path:
        self.decision.write_text(text if text is not None else
                                 f"{SYNTHETIC}{t1.DECISION_MARKER} {self.child_sha()}\n", "utf-8")
        return self.decision

    def run_child(self, *extra: object):
        saved, self.parent.env = self.parent.env, self.env
        try:
            return self.parent.cli("run", "--root", self.child, "--frozen", FROZEN, "--owner-provenance",
                                   self.parent.provenance, "--manifest-sha256", self.child_sha(), *extra)
        finally:
            self.parent.env = saved

    def child_ledger(self) -> list[dict]:
        return [json.loads(line) for line in (self.child / "ledger.jsonl").read_text().splitlines()]

    def child_calls(self) -> list[dict]:
        return [c for c in self.parent.calls() if ".c1" in c["attempt"] or c["cwd"].startswith(str(self.child))]


class ContinuationTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # Claim: prepare leaves the stopped parent byte-identical, carries every parent charge (2 attempts incl.
    # the no-output Gemini attempt, the whole unknown reservation, operator max(observed, 600s)), imports the
    # exact author unit bytes, and the parent still refuses `run` without writing a byte.
    def test_prepare_carries_parent_and_parent_stays_stopped(self) -> None:
        c = Continuation(self.tmp)
        before = tree(c.parent.root)
        parent_state = t1.tally(c.parent.ledger())
        out = c.prepare()
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual(tree(c.parent.root), before)
        carried = result["carried"]
        self.assertEqual(carried["attempts"], 2)
        self.assertEqual((carried["input_tokens"], carried["output_tokens"]),
                         (parent_state["input_tokens"], parent_state["output_tokens"]))
        self.assertGreaterEqual(carried["output_tokens"], 2000)  # the unknown Gemini reservation stays charged
        self.assertEqual(carried["operator_seconds"], max(parent_state["operator_seconds"], 600))
        self.assertEqual(result["imported_slots"], ["en-01/author/author"])
        self.assertEqual(result["transport_failed_slots"], {"en-01/labeller_L1/v": "en-01.labeller_L1.v"})
        self.assertEqual(result["remaining_slots"], 72)
        self.assertEqual(result["remaining_planned_reservation"], {"input_tokens": 453_000, "output_tokens": 186_000})
        self.assertEqual(result["live_calls_made"], 0)
        self.assertEqual((c.child / "artifacts" / "unit-en-01.json").read_bytes(),
                         (c.parent.root / "artifacts" / "unit-en-01.json").read_bytes())
        state = t1.tally(c.child_ledger())
        self.assertEqual((state["attempts"], state["input_tokens"], state["output_tokens"]),
                         (2, carried["input_tokens"], carried["output_tokens"]))
        self.assertIsNone(state["stopped"])
        refused = c.parent.run(c.parent_sha)
        self.assertIn("run_stopped", refused.stderr)
        self.assertEqual(tree(c.parent.root), before)

    # Claim: the child dispatches nothing without a separate decision; the parent owner provenance (prior-only
    # authority) and a decision not naming this child manifest are refused, all before any native call.
    def test_decision_required_distinct_and_bound(self) -> None:
        c = Continuation(self.tmp)
        self.assertEqual(c.prepare().returncode, 0)
        calls = len(c.parent.calls())
        self.assertIn("continuation_decision_missing", c.run_child().stderr)
        self.assertIn("continuation_decision_unbound",
                      c.run_child("--continuation-decision", c.parent.provenance).stderr)
        prior = c.parent.provenance.read_text() + f"{t1.DECISION_MARKER} {c.child_sha()}\n"
        self.assertIn("continuation_decision_unbound", c.run_child("--continuation-decision", c.decide(
            c.parent.provenance.read_text())).stderr)
        self.assertIn("continuation_decision_unbound", c.run_child("--continuation-decision", c.decide(
            f"{SYNTHETIC}{t1.DECISION_MARKER} {c.parent_sha}\n")).stderr)
        self.assertEqual(len(c.parent.calls()), calls)
        self.assertEqual([e for e in c.child_ledger() if e["type"] == "decision"], [])
        # Positive control: a distinct, bound (synthetic) decision admits; the quote-carrying one is distinct too.
        self.assertEqual(c.run_child("--continuation-decision", c.decide(prior), "--max-dispatch", 0).returncode, 0)
        self.assertIn("continuation_decision_unexpected", c.parent.run(c.parent_sha, "--continuation-decision",
                                                                       c.decision).stderr)

    # Claim: with a bound decision the child never re-asks the imported author, gives the failed Gemini slot
    # exactly one transport-repaired attempt (no further retry), and keeps cumulative charges.
    def test_child_reuses_author_and_one_repaired_attempt(self) -> None:
        c = Continuation(self.tmp, "gemini-config-fail")
        self.assertEqual(c.prepare().returncode, 0)
        parent_calls = len(c.parent.calls())
        out = c.run_child("--continuation-decision", c.decide())
        self.assertIn("unknown_usage", out.stderr)
        new = c.parent.calls()[parent_calls:]
        self.assertEqual([x["attempt"] for x in new], ["en-01.labeller_L1.v.c1"])
        reserve = [e for e in c.child_ledger() if e["type"] == "reserve"]
        self.assertEqual(reserve[0]["retry_of"], "en-01.labeller_L1.v")
        state = t1.tally(c.child_ledger())
        self.assertEqual(state["attempts"], 3)
        self.assertEqual(sum(e["type"] == "decision" for e in c.child_ledger()), 1)

    # Claim: a repaired transport proceeds past the imported author into new slots, observed slots are
    # recorded apart from the imported one, and no author prompt is ever dispatched again.
    def test_child_progresses_without_author_reroll(self) -> None:
        c = Continuation(self.tmp)
        self.assertEqual(c.prepare().returncode, 0)
        parent_calls = len(c.parent.calls())
        out = c.run_child("--continuation-decision", c.decide(), "--max-dispatch", 3)
        self.assertEqual(out.returncode, 0, out.stderr)
        new = c.parent.calls()[parent_calls:]
        self.assertEqual(len(new), 3)
        self.assertFalse(any(".author." in x["attempt"] for x in new))
        slots = {e["slot_key"]: e for e in c.child_ledger() if e["type"] == "slot"}
        self.assertTrue(slots["en-01/author/author"]["imported"])
        self.assertEqual(slots["en-01/labeller_L1/v"]["status"], "valid")
        self.assertNotIn("imported", slots["en-01/labeller_L1/v"])
        self.assertEqual(json.loads(out.stdout)["attempts"], 5)
        # A changed decision after one is recorded is refused.
        self.assertIn("continuation_decision_changed",
                      c.run_child("--continuation-decision", c.decide(f"{SYNTHETIC}other\n{t1.DECISION_MARKER} "
                                                                       f"{c.child_sha()}\n")).stderr)

    # Claim: prepare refuses a wrong parent digest, an unstopped parent, a reused root, a corrupt parent
    # ledger, and a changed author unit / native envelope / prompt, creating no child root.
    def test_prepare_refuses_tamper_and_misuse(self) -> None:
        c = Continuation(self.tmp)
        self.assertIn("parent_manifest_hash_mismatch", c.prepare("0" * 64).stderr)
        self.assertIn("parent_ledger_hash_mismatch", c.prepare(ledger_sha="0" * 64).stderr)
        cases = [
            ("ledger.jsonl", lambda b: b.replace(b'"seconds":', b'"seconds": ', 1), "parent_ledger_hash_mismatch"),
            ("artifacts/unit-en-01.json", lambda b: b.replace(b'"en-01"', b'"en-01" ', 1), "parent_evidence_tampered"),
            ("artifacts/unit-en-01.json", lambda b: b.replace(b"violating_text\": \"", b"violating_text\": \"X", 1),
             "parent_evidence_tampered"),
            ("native/en-01.author.author/stdout.txt", lambda b: b.replace(b'"output_tokens": 50', b'"output_tokens": 5'),
             "parent_evidence_tampered"),
            ("ledger.jsonl", lambda b: b.replace(b'"output_tokens":50', b'"output_tokens":5', 1), "ledger_corrupt"),
            ("native/en-01.author.author/prompt.txt", lambda b: b + b" ", "parent_evidence_tampered"),
        ]
        for name, change, code in cases:
            path = c.parent.root / name
            good = path.read_bytes()
            path.write_bytes(change(good))
            out = c.prepare(ledger_sha=hashlib.sha256((c.parent.root / "ledger.jsonl").read_bytes()).hexdigest()
                            if code == "ledger_corrupt" else None)
            self.assertIn(code, out.stderr, name)
            self.assertFalse(c.child.exists())
            path.write_bytes(good)
        self.assertEqual(c.prepare().returncode, 0)
        self.assertIn("output_root_used", c.prepare().stderr)
        live = Harness(self.tmp / "live")
        sha = live.freeze()
        out = live.cli("prepare-continuation", "--root", self.tmp / "x", "--parent-root", live.root,
                       "--parent-manifest-sha256", sha, "--parent-ledger-sha256",
                       hashlib.sha256((live.root / "ledger.jsonl").read_bytes()).hexdigest(), "--frozen", FROZEN)
        self.assertIn("parent_not_stopped", out.stderr)

    # Claim (rev2 regression, reviewer reproduction): a stopped parent whose failed slot carried a model
    # response (claude-no-usage: author text, no usage envelope) or any non-empty/ambiguous stdout on the
    # failed Gemini slot is refused at prepare, so no slot with output is redispatched. Positive control: the
    # real-shaped parent (valid author + empty-stdout Gemini) still prepares.
    def test_prepare_refuses_failed_slot_with_output(self) -> None:
        c = Continuation(self.tmp / "a", parent_mode="claude-no-usage")
        self.assertIn('"result"', (c.parent.root / "native/en-01.author.author/stdout.txt").read_text())
        out = c.prepare()
        self.assertIn("parent_failed_slot_has_output", out.stderr)
        self.assertFalse(c.child.exists())
        g = Continuation(self.tmp / "b")
        stdout = g.parent.root / "native/en-01.labeller_L1.v/stdout.txt"
        for partial in (b'{"response": "lab', b"\n  x"):  # partial JSON / framing without usage
            stdout.write_bytes(partial)
            self.assertIn("parent_failed_slot_has_output", g.prepare().stderr)
            self.assertFalse(g.child.exists())
        stdout.unlink()  # unreadable envelope is not a proved absence
        self.assertIn("parent_failed_slot_has_output", g.prepare().stderr)
        stdout.write_bytes(b"")
        self.assertEqual(g.prepare().returncode, 0)

    # Claim: after prepare, a reset carry (re-chained ledger with zero/dropped unknown charge), a changed
    # imported unit, or a parent changed since prepare refuses the child run before any call.
    def test_child_refuses_reset_and_changed_imports(self) -> None:
        c = Continuation(self.tmp)
        self.assertEqual(c.prepare().returncode, 0)
        sha = c.child_sha()
        good_ledger = (c.child / "ledger.jsonl").read_bytes()
        lines = c.child_ledger()
        for reset in ({"input_tokens": 0, "output_tokens": 0, "attempts": 0},
                      {"output_tokens": lines[1]["carried"]["output_tokens"] - 2000}):
            (c.child / "ledger.jsonl").unlink()
            led = t1.Ledger(c.child, sha, create=True)
            for entry in lines[1:]:
                body = {k: v for k, v in entry.items() if k not in ("seq", "prev_sha256")}
                if body["type"] == "import":
                    body["carried"] = {**body["carried"], **reset}
                led.append(body)
            self.assertIn("continuation_carry_mismatch", c.run_child("--continuation-decision", c.decide()).stderr)
        (c.child / "ledger.jsonl").write_bytes(good_ledger)
        unit = c.child / "artifacts" / "unit-en-01.json"
        good_unit = unit.read_bytes()
        unit.write_bytes(good_unit.replace(b"violating_text\": \"", b"violating_text\": \"X", 1))
        self.assertIn("imported_unit_changed", c.run_child("--continuation-decision", c.decide()).stderr)
        unit.write_bytes(good_unit)
        t1.Ledger(c.parent.root, c.parent_sha).append({"type": "session", "seconds": 1})
        self.assertIn("parent_changed_since_prepare", c.run_child("--continuation-decision", c.decide()).stderr)
        self.assertEqual(c.parent.calls()[-1]["attempt"], "en-01.labeller_L1.v")  # nothing new dispatched


if __name__ == "__main__":
    unittest.main()
