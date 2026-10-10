"""Focused tests for the offline T1 continuation path (tools/pilot_t1.py prepare-continuation / run).

Every root here is synthetic and every native process is the fake transport; no model is called. The
decision files are explicit SYNTHETIC TEST FIXTURES, never owner decisions or signatures. A pass proves the
executor's import/carry/refusal mechanics on synthetic evidence; it proves nothing about the genuineness of a
real owner decision (the offline gate checks only distinctness and binding) or about real model output.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_pilot_t1 import FROZEN, Harness
from tools import pilot_t1 as t1

SYNTHETIC = "SYNTHETIC-TEST-FIXTURE; NOT AN OWNER DECISION; INELIGIBLE AS AUTHORITY\n"
C2_SYNTHETIC = "SYNTHETIC-C2-TEST-FIXTURE; NOT AN OWNER DECISION; INELIGIBLE AS AUTHORITY\n"

# This roster is derived from the frozen normative selection, not from
# pilot_t1.ROUTES.  The L1/L2 aliases are the declared route names in the C2
# amendment and the manifest envelope respectively.  Keeping the expected set
# independent means a missing implementation route cannot make its own
# completeness test disappear.
_NORMATIVE_ROLE_ALIASES = {"L1": "labeller_L1", "L2": "labeller_L2"}
_NORMATIVE_SELECTION = json.loads(t1.SELECTION_JSON.read_text("utf-8"))
NORMATIVE_ROUTE_ROLES = tuple(
    _NORMATIVE_ROLE_ALIASES.get(entry["role"], entry["role"])
    for entry in _NORMATIVE_SELECTION["roles"]
)
NORMATIVE_NON_L1_ROLES = tuple(role for role in NORMATIVE_ROUTE_ROLES if role != "labeller_L1")


def tree(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _write_c2_native(root: Path, attempt: str, route: dict, code: int = 0,
                     input_tokens: int = 1, output_tokens: int = 1) -> dict:
    """Persist synthetic native evidence that the production parser can revalidate."""

    out = root / "native" / attempt
    out.mkdir(parents=True)
    (out / "prompt.txt").write_bytes(b"")
    transport = route["transport"]
    if transport == "claude":
        stdout = json.dumps({"is_error": False, "result": "{}", "usage": {
            "input_tokens": input_tokens, "output_tokens": output_tokens,
        }}).encode()
        usage = {"known": True, "input_tokens": input_tokens, "output_tokens": output_tokens,
                 "list_price_usd_telemetry": None}
    elif transport == "codex":
        stdout = (b'{"type":"turn.completed","usage":{"input_tokens":' + str(input_tokens).encode()
                  + b',"output_tokens":' + str(output_tokens).encode()
                  + b',"reasoning_output_tokens":0}}\n')
        (out / "last_message.txt").write_text("{}")
        usage = {"known": True, "input_tokens": input_tokens, "output_tokens": output_tokens}
    elif transport == "rwh":
        (out / "rwh").mkdir()
        (out / "rwh" / "report.json").write_text(json.dumps({
            "status": "completed", "final_message": "{}",
            "tokens": {"inputTokens": input_tokens, "outputTokens": output_tokens},
        }))
        stdout = b""
        usage = {"known": False, "lower_bound": True, "input_tokens": input_tokens,
                 "output_tokens": output_tokens, "hidden_retries": "unknown", "max_model_steps": t1.MUSE_STEPS}
    else:
        stdout = json.dumps({"response": "{}", "stats": {"models": {
            "m": {"tokens": {"prompt": input_tokens, "candidates": output_tokens, "thoughts": 0}}
        }}}).encode()
        usage = {"known": True, "input_tokens": input_tokens, "output_tokens": output_tokens}
    (out / "stdout.txt").write_bytes(stdout)
    (out / "stderr.txt").write_bytes(b"")
    (out / "exit_code.txt").write_text(f"{code}\n0.0s\n")
    return usage


def _append_c2_tail(c: C2Continuation, chains: dict[str, int], usage_by_key: dict[str, dict] | None = None,
                    session_seconds: int | None = None) -> None:
    """Replace only the synthetic local tail; parent/import prefix remains canonical."""

    manifest = json.loads((c.child / "manifest.json").read_text())
    lines = c.child_ledger()[:3]
    execution_start_seq = len(lines) + 1
    failed = manifest["c2_continuation"]["transport_failed_slots"]
    usage_by_key = usage_by_key or {}
    for key, count in chains.items():
        _cell, role, _slot = key.split("/")
        route = manifest["routes"][role]
        base = key.replace("/", ".")
        if key in failed:
            first, first_retry = base + ".c2", failed[key]
        else:
            first, first_retry = base, None
        for index in range(count):
            attempt = first if index == 0 else first + ".retry"
            retry_of = first_retry if index == 0 else first
            code = 1 if count == 2 and index == 0 else 0
            usage = _write_c2_native(root=c.child, attempt=attempt, route=route, code=code,
                                     **usage_by_key.get(key, {"input_tokens": 1, "output_tokens": 1}))
            lines.extend((
                {"type": "reserve", "attempt": attempt, "slot_key": key, "retry_of": retry_of,
                 "route": route, "reserved": manifest["slot_reservations"][key], "prepared_input_estimate": 0,
                 "prompt_sha256": hashlib.sha256(b"").hexdigest()},
                {"type": "result", "attempt": attempt,
                 "outcome": "transport_failure" if code else "ok", "usage": usage,
                 "native_visible_calls": 1, "hidden_retries": "unknown"},
            ))
        lines.append({"type": "slot", "slot_key": key, "status": "valid", "code": "synthetic-budget-boundary",
                      "final": first if count == 1 else first + ".retry",
                      "label_claim": t1.LABEL_CLAIM if role in t1.VALIDATED else None})
    execution_id = f"synthetic-execution-{execution_start_seq}"
    session_seq = len(lines) + 1
    lines.append({"type": "session", "execution_id": execution_id,
                  "seconds": session_seconds if session_seconds is not None else 1})
    lines.append({"type": "execution", "execution_id": execution_id, "status": "completed",
                  "start_seq": execution_start_seq, "end_seq": session_seq, "session_seq": session_seq})
    c.replace_child_ledger(lines[1:])


def _set_codex_final(c: C2Continuation, key: str, text: str) -> None:
    """Mutate only the persisted Codex final while retaining its numeric native envelope."""

    (c.child / "native" / key.replace("/", ".") / "last_message.txt").write_text(text)


def _install_codex_usage(c: C2Continuation, input_tokens: int, output_tokens: int) -> None:
    """Make the temporary Codex fake emit a chosen known charge without changing the shared fixture."""

    binary = c.original.bin / "codex"
    source = binary.read_text("utf-8")
    marker = '"input_tokens": tokens, "output_tokens": 40,'
    replacement = (f'"input_tokens": {input_tokens}, "output_tokens": {output_tokens},')
    if marker not in source:
        raise AssertionError("the temporary fake Codex fixture shape changed")
    binary.write_text(source.replace(marker, replacement, 1).replace(
        '"reasoning_output_tokens": 10', '"reasoning_output_tokens": 0', 1), "utf-8")
    binary.chmod(0o755)


def _append_synthetic_execution(lines: list[dict], seconds: int = 1, status: str = "completed") -> None:
    """Bind a hand-built local tail to the same finite execution/session shape as production."""

    execution_start_seq = next((index + 1 for index, entry in enumerate(lines) if "seq" not in entry), len(lines) + 1)
    execution_id = f"synthetic-execution-{execution_start_seq}"
    session_seq = len(lines) + 1
    lines.append({"type": "session", "execution_id": execution_id, "seconds": seconds})
    lines.append({"type": "execution", "execution_id": execution_id, "status": status,
                  "start_seq": execution_start_seq, "end_seq": session_seq, "session_seq": session_seq})


def _rewrite_ledger(root: Path, mutate) -> str:
    """Re-chain a synthetic ledger after one caller-controlled persisted mutation."""

    entries = [json.loads(line) for line in (root / "ledger.jsonl").read_text().splitlines()]
    (root / "ledger.jsonl").unlink()
    manifest_sha = hashlib.sha256((root / "manifest.json").read_bytes()).hexdigest()
    ledger = t1.Ledger(root, manifest_sha, create=True)
    for entry in entries[1:]:
        body = {key: value for key, value in entry.items() if key not in ("seq", "prev_sha256")}
        mutate(body)
        ledger.append(body)
    return hashlib.sha256((root / "ledger.jsonl").read_bytes()).hexdigest()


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


class C2Continuation:
    """A stopped synthetic C1 plus an additive C2 preregistration and child."""

    def __init__(self, tmp: Path, child_mode: str = "", parent_mode: str = "gemini-config-fail") -> None:
        self.c1 = Continuation(tmp / "c1", child_mode="gemini-config-fail", parent_mode=parent_mode)
        self.assert_c1 = self.c1.prepare()
        assert self.assert_c1.returncode == 0, self.assert_c1.stderr
        c1_run = self.c1.run_child("--continuation-decision", self.c1.decide())
        assert "unknown_usage" in c1_run.stderr, c1_run.stderr
        self.original = self.c1.parent
        self.c1_root = self.c1.child
        self.original_sha = self.c1.parent_sha
        self.original_ledger_sha = self.c1.ledger_sha
        self.c1_sha = self.c1.child_sha()
        self.c1_ledger_sha = hashlib.sha256((self.c1_root / "ledger.jsonl").read_bytes()).hexdigest()
        # Keep the synthetic child beside the Harness root so the fixture's
        # call log remains the production transport's single observation log.
        self.child = self.original.tmp / "c2-root"
        self.env = dict(self.original.env, FAKE_ROOT=str(self.child), FAKE_MODE=child_mode)
        self.decision = tmp / "c2-decision.md"

    def prepare(self, **overrides: object):
        args = {
            "--root": self.child, "--c1-root": self.c1_root, "--c1-manifest-sha256": self.c1_sha,
            "--c1-ledger-sha256": self.c1_ledger_sha, "--original-root": self.original.root,
            "--original-manifest-sha256": self.original_sha, "--original-ledger-sha256": self.original_ledger_sha,
            "--frozen": FROZEN,
        }
        args.update(overrides)
        command = ["prepare-c2"]
        for key, value in args.items():
            command.extend((key, value))
        return self.original.cli(*command)

    def child_sha(self) -> str:
        return hashlib.sha256((self.child / "manifest.json").read_bytes()).hexdigest()

    def decide(self, text: str | None = None) -> Path:
        self.decision.write_text(text if text is not None else
                                 f"{C2_SYNTHETIC}{t1.C2_DECISION_MARKER} {self.child_sha()}\n", "utf-8")
        return self.decision

    def run_child(self, *extra: object):
        saved, self.original.env = self.original.env, self.env
        try:
            return self.original.cli("run", "--root", self.child, "--frozen", FROZEN, "--owner-provenance",
                                     self.original.provenance, "--manifest-sha256", self.child_sha(), *extra)
        finally:
            self.original.env = saved

    def child_ledger(self) -> list[dict]:
        return [json.loads(line) for line in (self.child / "ledger.jsonl").read_text().splitlines()]

    def replace_child_ledger(self, entries: list[dict]) -> None:
        """Rewrite only the synthetic child ledger, preserving the production manifest binding."""

        manifest_sha = self.child_sha()
        (self.child / "ledger.jsonl").unlink()
        ledger = t1.Ledger(self.child, manifest_sha, create=True)
        for entry in entries:
            ledger.append(entry)

    def rebind_manifest(self, mutate) -> str:
        manifest = json.loads((self.child / "manifest.json").read_text())
        mutate(manifest)
        body = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True).encode() + b"\n"
        (self.child / "manifest.json").write_bytes(body)
        entries = self.child_ledger()[1:]
        (self.child / "ledger.jsonl").unlink()
        ledger = t1.Ledger(self.child, hashlib.sha256(body).hexdigest(), create=True)
        for entry in entries:
            ledger.append({k: v for k, v in entry.items() if k not in ("seq", "prev_sha256")})
        return hashlib.sha256(body).hexdigest()

    def rebind_c1_manifest(self, mutate, mutate_entry=None) -> tuple[str, str]:
        manifest = json.loads((self.c1_root / "manifest.json").read_text())
        mutate(manifest)
        body = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True).encode() + b"\n"
        (self.c1_root / "manifest.json").write_bytes(body)
        entries = self.c1.child_ledger()[1:]
        (self.c1_root / "ledger.jsonl").unlink()
        manifest_sha = hashlib.sha256(body).hexdigest()
        ledger = t1.Ledger(self.c1_root, manifest_sha, create=True)
        for entry in entries:
            body_entry = {k: v for k, v in entry.items() if k not in ("seq", "prev_sha256")}
            if mutate_entry is not None:
                mutate_entry(body_entry)
            ledger.append(body_entry)
        ledger_sha = hashlib.sha256((self.c1_root / "ledger.jsonl").read_bytes()).hexdigest()
        return manifest_sha, ledger_sha

    def rebind_original_manifest(self, mutate) -> tuple[str, str]:
        manifest = json.loads((self.original.root / "manifest.json").read_text())
        mutate(manifest)
        body = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True).encode() + b"\n"
        (self.original.root / "manifest.json").write_bytes(body)
        entries = self.original.ledger()[1:]
        (self.original.root / "ledger.jsonl").unlink()
        manifest_sha = hashlib.sha256(body).hexdigest()
        ledger = t1.Ledger(self.original.root, manifest_sha, create=True)
        for entry in entries:
            ledger.append({k: v for k, v in entry.items() if k not in ("seq", "prev_sha256")})
        ledger_sha = hashlib.sha256((self.original.root / "ledger.jsonl").read_bytes()).hexdigest()
        return manifest_sha, ledger_sha

    def rebind_valid_historical_binary_mutation(self, role: str, forged: str) -> tuple[str, str, str, str]:
        """Mutate both pinned parents while preserving their otherwise valid lineage evidence."""

        original_sha, original_ledger_sha = self.rebind_original_manifest(
            lambda manifest: manifest["routes"][role].update({"binary": forged}))

        def update_c1_manifest(manifest: dict) -> None:
            manifest["routes"][role].update({"binary": forged})
            manifest["continuation"].update(parent_manifest_sha256=original_sha,
                                              parent_ledger_sha256=original_ledger_sha)

        def update_c1_entry(entry: dict) -> None:
            if entry.get("type") == "import":
                entry.update(parent_manifest_sha256=original_sha, parent_ledger_sha256=original_ledger_sha)
            if entry.get("type") == "reserve" and entry.get("slot_key", "").split("/")[1:2] == [role]:
                entry["route"] = {**entry["route"], "binary": forged}

        c1_sha, _ = self.rebind_c1_manifest(update_c1_manifest, update_c1_entry)
        decision = f"{SYNTHETIC}{t1.DECISION_MARKER} {c1_sha}\n"
        self.c1.decision.write_text(decision, "utf-8")
        decision_sha = hashlib.sha256(decision.encode()).hexdigest()
        _, c1_ledger_sha = self.rebind_c1_manifest(
            lambda _manifest: None,
            lambda entry: entry.update(sha256=decision_sha)
            if entry.get("type") == "decision" else None,
        )
        return original_sha, original_ledger_sha, c1_sha, c1_ledger_sha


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

    def test_prepare_refuses_failed_author_result_with_native_success_before_import(self) -> None:
        """A persisted failed author result is not importable merely because native bytes parse as success."""

        c = Continuation(self.tmp / "failed-author")
        ledger_sha = _rewrite_ledger(
            c.parent.root,
            lambda entry: entry.update(outcome="transport_failure")
            if entry.get("type") == "result" and entry.get("attempt") == "en-01.author.author" else None,
        )
        self.assertIn('"result"', (c.parent.root / "native/en-01.author.author/stdout.txt").read_text())
        out = c.prepare(ledger_sha=ledger_sha)
        self.assertNotEqual(out.returncode, 0, out.stdout)
        self.assertIn("parent_shape_unsupported", out.stderr)
        self.assertFalse(c.child.exists())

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


class C2ContinuationTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # Claim: the real prepare-c2 entry point revalidates both roots, carries the stopped C1 total exactly once,
    # preserves the old roots, imports the exact author bytes, and derives the owner-approved max editor/L1
    # release while changing no other route or cap.
    def test_prepare_accepts_exact_historical_binaries_and_derives_max_editor_l1_release(self) -> None:
        c = C2Continuation(self.tmp)
        before_original = tree(c.original.root)
        before_c1 = tree(c.c1_root)
        calls = len(c.original.calls())
        out = c.prepare()
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        carried = t1.tally(c.c1.child_ledger())
        expected_carried = {field: carried[field] for field in
                            ("attempts", "input_tokens", "output_tokens", "operator_seconds",
                             "native_visible_calls", "muse_requests")}
        self.assertEqual(result["carried"], expected_carried)
        self.assertEqual(result["remaining_slots"], 72)
        self.assertEqual(result["remaining_planned_reservation"], {"input_tokens": 453000, "output_tokens": 186000})
        self.assertEqual(result["headroom_after_carry"],
                         {"attempts": t1.C2_POOLS["attempts"] - carried["attempts"],
                          "input_tokens": t1.C2_POOLS["input_tokens"] - carried["input_tokens"],
                          "output_tokens": t1.C2_POOLS["output_tokens"] - carried["output_tokens"],
                          "operator_seconds": t1.C2_POOLS["operator_seconds"] - carried["operator_seconds"]})
        self.assertEqual(result["live_calls_made"], 0)
        self.assertEqual(len(c.original.calls()), calls)
        self.assertEqual(tree(c.original.root), before_original)
        self.assertEqual(tree(c.c1_root), before_c1)
        self.assertEqual((c.child / "artifacts" / "unit-en-01.json").read_bytes(),
                         (c.original.root / "artifacts" / "unit-en-01.json").read_bytes())
        manifest = json.loads((c.child / "manifest.json").read_text())
        self.assertEqual(manifest["schema"], "pilot-t1-manifest/1+c2-l1-amendment")
        self.assertEqual(manifest["routes"]["labeller_L1"]["model_id"], "gpt-6-luna")
        self.assertEqual(manifest["routes"]["labeller_L1"]["effort"], "max")
        self.assertEqual(manifest["routes"]["labeller_L1"]["transport"], "codex")
        self.assertEqual(manifest["routes"]["labeller_L1"]["credential_ref"],
                         "codex-chatgpt-login:~/.codex/auth.json")
        self.assertEqual(manifest["routes"]["editor"]["model_id"], "gpt-6-luna")
        self.assertEqual(manifest["routes"]["editor"]["effort"], "max")
        self.assertEqual(manifest["routes"]["editor"]["transport"], "codex")
        amendment_text = t1.C2_AMENDMENT.read_text("utf-8")
        self.assertIn("Status: **OWNER-APPROVED OFFLINE RELEASE; NO PROVIDER CALL.**", amendment_text)
        self.assertIn("| `labeller_L1` | `gpt-6-luna` | `max` | existing Codex CLI |", amendment_text)
        original_routes = json.loads((c.original.root / "manifest.json").read_text())["routes"]
        self.assertEqual(set(original_routes), set(NORMATIVE_ROUTE_ROLES))
        self.assertEqual(set(NORMATIVE_NON_L1_ROLES), set(original_routes) - {"labeller_L1"})
        for role in NORMATIVE_NON_L1_ROLES:
            expected = dict(original_routes[role])
            if role == "editor":
                self.assertEqual(original_routes[role]["effort"], "medium")
                expected["effort"] = "max"
            self.assertEqual(manifest["routes"][role], expected)
            self.assertEqual(manifest["routes"][role]["binary"], original_routes[role]["binary"])
        l1_changed = {"model_id", "effort", "transport", "credential_ref", "binary"}
        for key, value in original_routes["labeller_L1"].items():
            if key not in l1_changed:
                self.assertEqual(manifest["routes"]["labeller_L1"][key], value)
        self.assertEqual(manifest["routes"]["labeller_L1"]["binary"],
                         manifest["routes"]["editor"]["binary"])
        self.assertNotEqual(manifest["routes"]["labeller_L1"], original_routes["labeller_L1"])
        state = t1.tally(c.child_ledger())
        self.assertEqual((state["attempts"], state["input_tokens"], state["output_tokens"]),
                         (carried["attempts"], carried["input_tokens"], carried["output_tokens"]))

    def test_prepare_refuses_every_declared_historical_binary_mutation_before_child_or_provider(self) -> None:
        """The public prepare-c2 entry rejects each finite binary target in both pinned parents."""

        self.assertEqual(len(NORMATIVE_NON_L1_ROLES), 6)
        self.assertEqual(set(NORMATIVE_ROUTE_ROLES), {
            "author", "fact_inventory", "preservation_auditor", "oracle", "editor",
            "labeller_L1", "labeller_L2",
        })
        for parent_name in ("original", "c1"):
            for role in NORMATIVE_ROUTE_ROLES:
                with self.subTest(parent=parent_name, role=role):
                    c = C2Continuation(self.tmp / f"binary-{parent_name}-{role}")
                    calls = len(c.original.calls())
                    forged = f"/tmp/forged-{parent_name}-{role}-binary"
                    if parent_name == "original":
                        original_sha, original_ledger_sha, c1_sha, c1_ledger_sha = \
                            c.rebind_valid_historical_binary_mutation(role, forged)
                        out = c.prepare(**{
                            "--root": self.tmp / f"binary-{parent_name}-{role}-child",
                            "--original-manifest-sha256": original_sha,
                            "--original-ledger-sha256": original_ledger_sha,
                            "--c1-manifest-sha256": c1_sha,
                            "--c1-ledger-sha256": c1_ledger_sha,
                        })
                        expected_code = "parent_route_incompatible"
                    else:
                        manifest_sha, ledger_sha = c.rebind_c1_manifest(
                            lambda manifest, role=role, forged=forged:
                            manifest["routes"][role].update({"binary": forged}))
                        out = c.prepare(**{
                            "--root": self.tmp / f"binary-{parent_name}-{role}-child",
                            "--c1-manifest-sha256": manifest_sha,
                            "--c1-ledger-sha256": ledger_sha,
                        })
                        expected_code = "c1_route_drift"
                    self.assertNotEqual(out.returncode, 0, out.stdout)
                    self.assertIn(expected_code, out.stderr)
                    self.assertFalse((self.tmp / f"binary-{parent_name}-{role}-child").exists())
                    self.assertEqual(len(c.original.calls()), calls)

    def test_prepare_refuses_forged_author_binary_from_both_pinned_parents(self) -> None:
        """Narrowing the historical binary gate to editor-only must admit neither parent forgery."""

        c = C2Continuation(self.tmp / "binary-mutant-bound")
        original_sha, original_ledger_sha, c1_sha, c1_ledger_sha = \
            c.rebind_valid_historical_binary_mutation("author", "/tmp/forged-author-binary")
        out = c.prepare(**{
            "--root": self.tmp / "binary-mutant-bound-child",
            "--original-manifest-sha256": original_sha,
            "--original-ledger-sha256": original_ledger_sha,
            "--c1-manifest-sha256": c1_sha,
            "--c1-ledger-sha256": c1_ledger_sha,
        })
        self.assertNotEqual(out.returncode, 0, out.stdout)
        self.assertIn("parent_route_incompatible", out.stderr)
        self.assertFalse((self.tmp / "binary-mutant-bound-child").exists())

    # Claim: C2 uses the production run entry point, reuses Codex editor argv/parsing for L1, gives the failed
    # slot one .c2 attempt, and never dispatches the imported author.
    def test_c2_run_substitutes_codex_l1_once(self) -> None:
        c = C2Continuation(self.tmp)
        self.assertEqual(c.prepare().returncode, 0)
        prior_calls = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)
        self.assertEqual(out.returncode, 0, out.stderr)
        new = c.original.calls()[prior_calls:]
        self.assertEqual(len(new), 1)
        self.assertEqual(new[0]["bin"], "codex")
        self.assertEqual(new[0]["attempt"], "en-01.labeller_L1.v.c2")
        self.assertEqual(new[0]["argv"][:4], ["exec", "-m", "gpt-6-luna", "-c"])
        self.assertIn('model_reasoning_effort="max"', new[0]["argv"])
        self.assertIn('--sandbox', new[0]["argv"])
        self.assertNotIn(".author.", new[0]["attempt"])
        slots = {e["slot_key"]: e for e in c.child_ledger() if e["type"] == "slot"}
        self.assertTrue(slots["en-01/author/author"]["imported"])
        self.assertEqual(slots["en-01/labeller_L1/v"]["status"], "valid")
        reserve = [e for e in c.child_ledger() if e["type"] == "reserve"]
        self.assertEqual(len(reserve), 1)
        self.assertEqual(reserve[0]["retry_of"], "en-01.labeller_L1.v.c1")
        self.assertEqual(reserve[0]["route"]["transport"], "codex")
        self.assertEqual(json.loads(out.stdout)["attempts"], 4)

    # Claim: the public C2 run entry records a known charge before refusing its cumulative pool overrun;
    # the refusal is same-invocation, the ledger remains hash-valid, and a resume dispatches nothing.
    def test_c2_public_entry_fails_closed_after_known_charge_over_reservation(self) -> None:
        for field in ("input_tokens", "output_tokens"):
            with self.subTest(field=field):
                c = C2Continuation(self.tmp / f"live-overreservation-{field}")
                carried = t1.tally(c.c1.child_ledger())
                amount = t1.C2_POOLS[field] - carried[field] + 1
                usage = {"input_tokens": 1, "output_tokens": 1}
                usage[field] = amount
                _install_codex_usage(c, **usage)
                self.assertEqual(c.prepare().returncode, 0)
                manifest = json.loads((c.child / "manifest.json").read_text())
                key = "en-01/labeller_L1/v"
                self.assertGreater(amount, manifest["slot_reservations"][key][field])
                before_calls = len(c.original.calls())

                out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)

                self.assertNotEqual(out.returncode, 0)
                self.assertIn("c2_cumulative_pool_exhausted", out.stderr)
                self.assertIn(f"{field}: {t1.C2_POOLS[field] + 1} > {t1.C2_POOLS[field]}", out.stderr)
                self.assertEqual(out.stdout, "")
                self.assertEqual(len(c.original.calls()), before_calls + 1)
                entries = c.child_ledger()
                result = next(entry for entry in entries if entry.get("type") == "result")
                self.assertEqual(result["outcome"], "ok")
                self.assertEqual(result["usage"][field], amount)
                self.assertEqual(t1.tally(entries)[field], t1.C2_POOLS[field] + 1)
                self.assertEqual(entries[-1]["type"], "execution")
                self.assertEqual(entries[-1]["status"], "stopped")
                t1.Ledger(c.child, c.child_sha())  # the completed charge and refusal remain hash-chained

                resumed = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)
                self.assertNotEqual(resumed.returncode, 0)
                self.assertIn("c2_cumulative_pool_exhausted", resumed.stderr)
                self.assertEqual(resumed.stdout, "")
                self.assertEqual(len(c.original.calls()), before_calls + 1)

    # Claim: the public C2 run entry accepts a known native charge exactly at each hard token pool boundary;
    # the fake Codex is the only transport and the report carries the exact cumulative total.
    def test_c2_public_entry_accepts_exact_known_charge_boundaries(self) -> None:
        for field in ("input_tokens", "output_tokens"):
            with self.subTest(field=field):
                c = C2Continuation(self.tmp / f"live-exact-{field}")
                carried = t1.tally(c.c1.child_ledger())
                amount = t1.C2_POOLS[field] - carried[field]
                usage = {"input_tokens": 1, "output_tokens": 1}
                usage[field] = amount
                _install_codex_usage(c, **usage)
                self.assertEqual(c.prepare().returncode, 0)
                manifest = json.loads((c.child / "manifest.json").read_text())
                key = "en-01/labeller_L1/v"
                self.assertGreater(amount, manifest["slot_reservations"][key][field])
                before_calls = len(c.original.calls())

                out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)

                self.assertEqual(out.returncode, 0, out.stderr)
                report = json.loads(out.stdout)
                report_field = {"input_tokens": "input_tokens_charged",
                                "output_tokens": "output_tokens_charged"}[field]
                self.assertEqual(report[report_field], t1.C2_POOLS[field])
                self.assertEqual(t1.tally(c.child_ledger())[field], t1.C2_POOLS[field])
                self.assertEqual(len(c.original.calls()), before_calls + 1)
                result = next(entry for entry in c.child_ledger() if entry.get("type") == "result")
                self.assertEqual(result["usage"][field], amount)

    # Claim: an exact attempts boundary is accepted after a real C2 dispatch, while the next capacity unit is
    # still unavailable; synthetic prior entries only pre-charge the isolated ledger and never call a provider.
    def test_c2_public_entry_accepts_exact_attempt_boundary(self) -> None:
        c = C2Continuation(self.tmp / "live-exact-attempts")
        self.assertEqual(c.prepare().returncode, 0)
        manifest = json.loads((c.child / "manifest.json").read_text())
        imported = {entry["slot_key"] for entry in c.child_ledger() if entry["type"] == "slot"}
        live_key = "en-01/labeller_L1/v"
        keys = [f"{cell}/{role}/{slot}" for cell, role, slot in manifest["slots"]
                if f"{cell}/{role}/{slot}" not in imported and f"{cell}/{role}/{slot}" != live_key
                and manifest["routes"][role]["transport"] != "rwh"]
        carried = t1.tally(c.child_ledger())
        local_attempts = t1.C2_POOLS["attempts"] - carried["attempts"] - 1
        full_pairs, single = divmod(local_attempts, 2)
        self.assertGreaterEqual(len(keys), full_pairs + bool(single))
        chains = {key: 2 for key in keys[:full_pairs]}
        if single:
            chains[keys[full_pairs]] = 1
        _append_c2_tail(c, chains)
        self.assertEqual(t1.tally(c.child_ledger())["attempts"], t1.C2_POOLS["attempts"] - 1)
        before_calls = len(c.original.calls())

        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)

        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["attempts"], t1.C2_POOLS["attempts"])
        self.assertEqual(t1.tally(c.child_ledger())["attempts"], t1.C2_POOLS["attempts"])
        self.assertEqual(len(c.original.calls()), before_calls + 1)

    # Claim: the public C2 run entry refuses a known over-cap transport failure before reserving its retry,
    # records a terminal failed slot and exact refusal, and reopens the same refusal without another call.
    def test_c2_public_entry_fails_closed_before_retry_after_known_failed_overcap(self) -> None:
        c = C2Continuation(self.tmp / "live-failed-overcap", child_mode="codex-fail")
        self.assertEqual(c.prepare().returncode, 0)

        # Finish the inherited failed L1 slot so the next L1 slot is a fresh C2 attempt with no retry_of.
        failed_key = "en-01/labeller_L1/v"
        _append_c2_tail(c, {failed_key: 1})
        carried = t1.tally(c.child_ledger())
        amount = t1.C2_POOLS["input_tokens"] - carried["input_tokens"] + 1
        _install_codex_usage(c, input_tokens=amount, output_tokens=1)
        before_calls = len(c.original.calls())

        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)

        self.assertNotEqual(out.returncode, 0)
        self.assertEqual(out.stderr.strip(),
                         f"REFUSE c2_cumulative_pool_exhausted: input_tokens: {t1.C2_POOLS['input_tokens'] + 1} "
                         f"> {t1.C2_POOLS['input_tokens']}")
        self.assertEqual(out.stdout, "")
        new_calls = c.original.calls()[before_calls:]
        self.assertEqual([call["attempt"] for call in new_calls], ["en-01.labeller_L1.t"])
        entries = c.child_ledger()
        result = next(entry for entry in entries
                      if entry.get("type") == "result" and entry.get("attempt") == "en-01.labeller_L1.t")
        self.assertEqual(result["outcome"], "transport_failure")
        self.assertTrue(result["usage"]["known"])
        self.assertEqual(result["usage"]["input_tokens"], amount)
        slot = next(entry for entry in entries
                     if entry.get("type") == "slot" and entry.get("slot_key") == "en-01/labeller_L1/t")
        self.assertEqual((slot["status"], slot["code"], slot["final"]),
                         ("invalid", "transport_failure", "en-01.labeller_L1.t"))
        stop = next(entry for entry in entries if entry["type"] == "stop")
        self.assertEqual(stop["code"], "c2_cumulative_pool_exhausted")
        session = next(entry for entry in reversed(entries) if entry["type"] == "session")
        execution = next(entry for entry in reversed(entries) if entry["type"] == "execution")
        self.assertEqual(execution["status"], "stopped")
        self.assertLess(stop["seq"], session["seq"])
        self.assertEqual(execution["end_seq"], session["seq"])
        self.assertEqual(t1.tally(entries)["input_tokens"], t1.C2_POOLS["input_tokens"] + 1)
        t1.Ledger(c.child, c.child_sha())

        resumed = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)

        self.assertNotEqual(resumed.returncode, 0)
        self.assertEqual(resumed.stderr.strip(), out.stderr.strip())
        self.assertEqual(resumed.stdout, "")
        self.assertEqual(len(c.original.calls()), before_calls + 1)

    # Claim: operator seconds are validated after the session charge is appended, so exact capacity succeeds
    # and one extra recorded second refuses in the same Run.execute invocation with no provider call.
    def test_c2_run_enforces_operator_seconds_after_session(self) -> None:
        for over in (False, True):
            with self.subTest(over=over):
                c = C2Continuation(self.tmp / f"operator-boundary-{'over' if over else 'exact'}")
                self.assertEqual(c.prepare().returncode, 0)
                carried = t1.tally(c.child_ledger())
                prior_seconds = t1.C2_POOLS["operator_seconds"] - carried["operator_seconds"] - 1
                _append_c2_tail(c, {}, session_seconds=prior_seconds)
                decision = c.decide()
                before_calls = len(c.original.calls())
                with mock.patch.dict(os.environ, c.original.env, clear=False), \
                        mock.patch.object(t1.time, "monotonic",
                                          side_effect=(100.0, 101.0 if over else 100.0)):
                    run = t1.Run(c.child, FROZEN, c.child_sha(), c.original.provenance, decision, "c2")
                    if over:
                        with self.assertRaises(t1.ContractError) as caught:
                            run.execute(0)
                        self.assertEqual(caught.exception.code, "c2_cumulative_pool_exhausted")
                        self.assertIn("operator_seconds: 7201 > 7200", str(caught.exception))
                    else:
                        report = run.execute(0)
                        self.assertEqual(report["operator_seconds"], t1.C2_POOLS["operator_seconds"])
                self.assertEqual(len(c.original.calls()), before_calls)
                self.assertEqual(t1.tally(c.child_ledger())["operator_seconds"],
                                 t1.C2_POOLS["operator_seconds"] + int(over))
                t1.Ledger(c.child, c.child_sha())

    # Claim: the public C2 entry binds a post-session operator-cap refusal inside its execution span, so the
    # next resume reports the persisted budget stop and dispatches no additional fake provider call.
    def test_c2_public_entry_operator_overrun_resume_refuses_budget_without_dispatch(self) -> None:
        c = C2Continuation(self.tmp / "operator-public-resume")
        self.assertEqual(c.prepare().returncode, 0)
        carried = t1.tally(c.c1.child_ledger())
        _append_c2_tail(c, {}, session_seconds=t1.C2_POOLS["operator_seconds"] - carried["operator_seconds"] - 2)
        decision = c.decide()
        before_calls = len(c.original.calls())
        args = [
            "run", "--root", c.child, "--frozen", FROZEN,
            "--owner-provenance", c.original.provenance, "--manifest-sha256", c.child_sha(),
            "--c2-decision", decision, "--max-dispatch", 1,
        ]

        # The direct main() invocation is the public CLI entry; the fake Codex emits known native usage.
        with mock.patch.dict(os.environ, c.env, clear=False), \
                mock.patch.object(t1.time, "monotonic",
                                  side_effect=(100.0, 100.0, 100.0, 100.0, 102.0)), \
                mock.patch("sys.stderr", new_callable=io.StringIO) as first_stderr:
            first = t1.main([str(value) for value in args])

        self.assertEqual(first, 1)
        self.assertEqual(first_stderr.getvalue().strip(),
                         "REFUSE c2_cumulative_pool_exhausted: operator_seconds: 7201 > 7200")
        entries = c.child_ledger()
        stop = next(entry for entry in reversed(entries) if entry["type"] == "stop")
        self.assertEqual(stop["code"], "c2_cumulative_pool_exhausted")
        result = next(entry for entry in entries if entry.get("type") == "result"
                      and entry.get("attempt", "").endswith(".c2"))
        self.assertTrue(result["usage"]["known"])
        session = next(entry for entry in reversed(entries) if entry["type"] == "session")
        execution = next(entry for entry in reversed(entries) if entry["type"] == "execution")
        self.assertEqual(execution["status"], "stopped")
        self.assertEqual(execution["session_seq"], session["seq"])
        self.assertEqual(execution["end_seq"], stop["seq"])
        self.assertGreater(t1.tally(entries)["operator_seconds"], t1.C2_POOLS["operator_seconds"])
        self.assertEqual(len(c.original.calls()), before_calls + 1)
        t1.Ledger(c.child, c.child_sha())

        resumed = c.run_child("--c2-decision", decision, "--max-dispatch", 1)

        self.assertNotEqual(resumed.returncode, 0)
        self.assertEqual(resumed.stderr.strip(),
                         "REFUSE c2_cumulative_pool_exhausted: operator_seconds: 7201 > 7200")
        self.assertNotIn("c2_session_completeness", resumed.stderr)
        self.assertEqual(resumed.stdout, "")
        self.assertEqual(len(c.original.calls()), before_calls + 1)

    def test_c2_fresh_codex_empty_and_whitespace_finals_are_transport_failures(self) -> None:
        """A zero-exit Codex envelope needs a non-blank final before fresh slot admission."""

        for label, final in (("empty", ""), ("whitespace", " \n\t")):
            with self.subTest(final=label):
                c = C2Continuation(self.tmp / f"fresh-codex-{label}", child_mode=f"codex-{label}-output")
                self.assertEqual(c.prepare().returncode, 0)
                before = len(c.original.calls())
                out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)
                self.assertEqual(out.returncode, 0, out.stderr)
                report = json.loads(out.stdout)
                self.assertEqual(report["slots_valid"], 1)  # imported author only
                slots = {entry["slot_key"]: entry for entry in c.child_ledger() if entry["type"] == "slot"}
                slot = slots["en-01/labeller_L1/v"]
                self.assertEqual(slot["status"], "invalid")
                self.assertEqual(slot["code"], "transport_failure")
                results = {entry["attempt"]: entry for entry in c.child_ledger() if entry["type"] == "result"}
                self.assertEqual(results["en-01.labeller_L1.v.c2"]["outcome"], "transport_failure")
                self.assertEqual(len(results), 1)  # one bounded C2 repair attempt; parent results are carried
                self.assertEqual(len(c.original.calls()) - before, 1)  # no second reroll, no valid admission
                self.assertEqual((c.child / "native" / "en-01.labeller_L1.v.c2" / "last_message.txt").read_text(), final)

    def test_c2_restored_codex_empty_and_whitespace_finals_refuse_before_decision(self) -> None:
        """Restored C2 revalidation must reject blank Codex finals despite zero exit and numeric usage."""

        key = "en-01/labeller_L1/t"
        for label, final in (("empty", ""), ("whitespace", " \n\t")):
            with self.subTest(final=label):
                c = C2Continuation(self.tmp / f"restored-codex-{label}")
                self.assertEqual(c.prepare().returncode, 0)
                _append_c2_tail(c, {key: 1})
                _set_codex_final(c, key, final)
                before_calls = len(c.original.calls())
                out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("c2_ledger_shape", out.stderr)
                self.assertIn("does not match native evidence", out.stderr)
                self.assertEqual(out.stdout, "")
                self.assertEqual(len(c.original.calls()), before_calls)
                self.assertEqual([entry for entry in c.child_ledger() if entry["type"] == "decision"], [])

    def test_c2_restored_nonempty_codex_final_is_admitted(self) -> None:
        """A supported non-blank Codex native final remains a valid restored slot."""

        c = C2Continuation(self.tmp / "restored-codex-positive")
        self.assertEqual(c.prepare().returncode, 0)
        key = "en-01/labeller_L1/t"
        _append_c2_tail(c, {key: 1})
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["slots_valid"], 2)
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual(sum(entry["type"] == "decision" for entry in c.child_ledger()), 1)

    # Claim (CRrev2 regression, c2-child-plan-integrity-bypass): the production run entry rederives the
    # complete child plan from pinned parents and refuses narrowed slots, reservations, or pools before the
    # decision is recorded or a provider is dispatched.
    def test_c2_run_rejects_child_plan_reservation_and_pool_drift_before_provider(self) -> None:
        cases = (
            ("plan", lambda manifest: manifest.update({
                "slots": [["en-01", "labeller_L1", "v"]],
                "slot_reservations": {"en-01/labeller_L1/v": manifest["slot_reservations"]["en-01/labeller_L1/v"]},
                "planned_reservation": manifest["slot_reservations"]["en-01/labeller_L1/v"],
            }), "c2_manifest_plan_drift"),
            ("reservation", lambda manifest: (
                manifest["slot_reservations"].update({"en-01/labeller_L1/v": {"input_tokens": 6499,
                                                                                "output_tokens": 1}}),
                manifest["planned_reservation"].update({"input_tokens": 455499, "output_tokens": 190001})),
             "c2_manifest_reservation_drift"),
            ("pool", lambda manifest: manifest.update({
                "pools": {"attempts": 1, "input_tokens": 1, "output_tokens": 1, "operator_seconds": 1},
            }), "c2_manifest_pool_drift"),
        )
        for name, mutate, code in cases:
            with self.subTest(name=name):
                c = C2Continuation(self.tmp / f"plan-{name}")
                self.assertEqual(c.prepare().returncode, 0)
                before = len(c.original.calls())
                c.rebind_manifest(mutate)
                out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)
                self.assertIn(code, out.stderr)
                self.assertEqual(len(c.original.calls()), before)
                self.assertEqual([entry for entry in c.child_ledger() if entry["type"] == "decision"], [])

    # Claim (CRrev2 regression, c2-child-ledger-shape-bypass): the production run entry requires the exact
    # prepared import prefix and allows only local records tied to real reserve/result evidence; omitted
    # imported author state and fabricated valid ghost slots never reach a provider or report.
    def test_c2_run_rejects_imported_ledger_shape_drift_before_provider(self) -> None:
        missing = C2Continuation(self.tmp / "ledger-missing")
        self.assertEqual(missing.prepare().returncode, 0)
        lines = missing.child_ledger()
        (missing.child / "ledger.jsonl").unlink()
        ledger = t1.Ledger(missing.child, missing.child_sha(), create=True)
        ledger.append({key: value for key, value in lines[1].items() if key not in ("seq", "prev_sha256")})
        before = len(missing.original.calls())
        out = missing.run_child("--c2-decision", missing.decide(), "--max-dispatch", 1)
        self.assertIn("c2_imported_slot_drift", out.stderr)
        self.assertEqual(len(missing.original.calls()), before)

        ghost = C2Continuation(self.tmp / "ledger-ghost")
        self.assertEqual(ghost.prepare().returncode, 0)
        manifest = json.loads((ghost.child / "manifest.json").read_text())
        lines = ghost.child_ledger()
        (ghost.child / "ledger.jsonl").unlink()
        ledger = t1.Ledger(ghost.child, ghost.child_sha(), create=True)
        for entry in lines[1:]:
            ledger.append({key: value for key, value in entry.items() if key not in ("seq", "prev_sha256")})
        imported = {entry["slot_key"] for entry in lines if entry["type"] == "slot"}
        for cell, role, slot in manifest["slots"]:
            key = f"{cell}/{role}/{slot}"
            if key not in imported:
                ledger.append({"type": "slot", "slot_key": key, "status": "valid", "code": "ghost",
                               "final": "ghost", "imported": True,
                               "label_claim": t1.LABEL_CLAIM if role in t1.VALIDATED else None})
        before = len(ghost.original.calls())
        out = ghost.run_child("--c2-decision", ghost.decide(), "--max-dispatch", 0)
        self.assertIn("c2_ledger_shape", out.stderr)
        self.assertEqual(len(ghost.original.calls()), before)

    def test_c2_run_rejects_orphan_successful_result_before_report_or_provider(self) -> None:
        """A successful local native result must have one own slot final, not only a reserve/result pair."""

        c = C2Continuation(self.tmp / "orphan-result")
        self.assertEqual(c.prepare().returncode, 0)
        manifest = json.loads((c.child / "manifest.json").read_text())
        key = "en-01/fact_inventory/v"
        attempt = key.replace("/", ".")
        route = manifest["routes"]["fact_inventory"]
        usage = _write_c2_native(c.child, attempt, route)
        lines = c.child_ledger()[:3]
        lines.extend((
            {"type": "reserve", "attempt": attempt, "slot_key": key, "retry_of": None,
             "route": route, "reserved": manifest["slot_reservations"][key], "prepared_input_estimate": 0,
             "prompt_sha256": hashlib.sha256(b"").hexdigest()},
            {"type": "result", "attempt": attempt, "outcome": "ok", "usage": usage,
             "native_visible_calls": 1, "hidden_retries": "unknown"},
        ))
        _append_synthetic_execution(lines)
        c.replace_child_ledger(lines[1:])
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_ledger_shape", out.stderr)
        self.assertIn("no unique terminal slot final", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([entry for entry in c.child_ledger() if entry["type"] == "decision"], [])

    def test_c2_public_entry_rejects_deleted_completed_session_before_report_or_provider(self) -> None:
        """Deleting a completed session cannot turn the old 1601-second total into a valid 602-second resume."""

        c = C2Continuation(self.tmp / "missing-session")
        self.assertEqual(c.prepare().returncode, 0)
        _append_c2_tail(c, {"en-01/labeller_L1/v": 1}, session_seconds=999)

        first = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(json.loads(first.stdout)["operator_seconds"], 1601)

        # This is the previously accepted old fixture mutation: preserve the
        # completed execution markers but delete every session charge. Rebase
        # their local range fields to keep the rewritten bytes structurally
        # finite; the pair gate must still refuse the missing evidence.
        c.replace_child_ledger([{key: value for key, value in entry.items() if key not in ("seq", "prev_sha256")}
                                for entry in c.child_ledger()[1:] if entry["type"] != "session"])
        rebased = c.child_ledger()
        previous_marker = 3
        for entry in rebased:
            if entry["type"] == "execution":
                entry["start_seq"] = previous_marker + 1
                entry["end_seq"] = entry["session_seq"] = entry["seq"] - 1
                previous_marker = entry["seq"]
        c.replace_child_ledger([{key: value for key, value in entry.items() if key not in ("seq", "prev_sha256")}
                                for entry in rebased[1:]])
        before = len(c.original.calls())
        second = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(second.returncode, 0, f"old-fixture understatement report={second.stdout}")
        self.assertIn("c2_session_completeness", second.stderr)
        self.assertIn("pair is incomplete", second.stderr)
        self.assertEqual(second.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual(sum(entry["type"] == "decision" for entry in c.child_ledger()), 1)

    def test_c2_run_rejects_interrupted_result_without_fail_closed_stop(self) -> None:
        """An interrupted result cannot become a reportable absence without the executor's stop disposition."""

        c = C2Continuation(self.tmp / "interrupted-without-stop")
        self.assertEqual(c.prepare().returncode, 0)
        manifest = json.loads((c.child / "manifest.json").read_text())
        key = "en-01/fact_inventory/v"
        attempt = key.replace("/", ".")
        route = manifest["routes"]["fact_inventory"]
        lines = c.child_ledger()[:3]
        lines.extend((
            {"type": "reserve", "attempt": attempt, "slot_key": key, "retry_of": None,
             "route": route, "reserved": manifest["slot_reservations"][key], "prepared_input_estimate": 0,
             "prompt_sha256": hashlib.sha256(b"").hexdigest()},
            {"type": "result", "attempt": attempt, "outcome": "interrupted",
             "usage": {"known": False, "input_tokens": None, "output_tokens": None},
             "native_visible_calls": 0, "hidden_retries": "unknown"},
        ))
        _append_synthetic_execution(lines)
        c.replace_child_ledger(lines[1:])
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_ledger_shape", out.stderr)
        self.assertIn("fail-closed stop disposition", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([entry for entry in c.child_ledger() if entry["type"] == "decision"], [])

    def test_c2_run_accepts_bounded_failed_predecessor_with_own_retry_final(self) -> None:
        """A failed first attempt remains admissible only when its one bounded retry owns the slot final."""

        c = C2Continuation(self.tmp / "bounded-retry")
        self.assertEqual(c.prepare().returncode, 0)
        _append_c2_tail(c, {"en-01/fact_inventory/v": 2})
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertEqual(out.returncode, 0, out.stderr)
        entries = c.child_ledger()
        results = {entry["attempt"]: entry for entry in entries if entry["type"] == "result"}
        self.assertEqual(results["en-01.fact_inventory.v"]["outcome"], "transport_failure")
        self.assertEqual(results["en-01.fact_inventory.v.retry"]["outcome"], "ok")
        slot = next(entry for entry in entries
                    if entry.get("type") == "slot" and entry.get("slot_key") == "en-01/fact_inventory/v")
        self.assertEqual(slot["final"], "en-01.fact_inventory.v.retry")

    # Claim: a legitimate partial C2 tail resumes from imported plus observed state, never rerolls the
    # author or the already-observed L1 slot, and keeps the same decision/manifest binding.
    def test_c2_partial_resume_preserves_imported_and_observed_slots(self) -> None:
        c = C2Continuation(self.tmp)
        self.assertEqual(c.prepare().returncode, 0)
        first = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)
        self.assertEqual(first.returncode, 0, first.stderr)
        after_first = len(c.original.calls())
        second = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 1)
        self.assertEqual(second.returncode, 0, second.stderr)
        new = c.original.calls()[after_first:]
        self.assertEqual(len(new), 1)
        self.assertNotIn(".author.", new[0]["attempt"])
        self.assertNotEqual(new[0]["attempt"], "en-01.labeller_L1.v.c2")
        slots = {entry["slot_key"]: entry for entry in c.child_ledger() if entry["type"] == "slot"}
        self.assertTrue(slots["en-01/author/author"]["imported"])
        self.assertEqual(slots["en-01/labeller_L1/v"]["status"], "valid")
        self.assertEqual(sum(entry["type"] == "decision" for entry in c.child_ledger()), 1)

    def test_c2_run_rejects_valid_slot_backed_by_failed_result_before_provider(self) -> None:
        """A transport failure is not a valid measurement, even with a native envelope."""

        c = C2Continuation(self.tmp / "failed-valid")
        self.assertEqual(c.prepare().returncode, 0)
        manifest = json.loads((c.child / "manifest.json").read_text())
        key = "en-01/fact_inventory/v"
        attempt = key.replace("/", ".")
        native = c.child / "native" / attempt
        native.mkdir(parents=True)
        prompt = b""
        (native / "prompt.txt").write_bytes(prompt)
        (native / "stdout.txt").write_text(json.dumps({
            "usage": {"input_tokens": 1, "output_tokens": 1}, "result": "{}"
        }))
        (native / "stderr.txt").write_bytes(b"")
        (native / "exit_code.txt").write_text("1\n0.0s\n")
        route = manifest["routes"]["fact_inventory"]
        usage = {"known": True, "input_tokens": 1, "output_tokens": 1,
                 "list_price_usd_telemetry": None}
        lines = c.child_ledger()[:3]
        lines.extend((
            {"type": "reserve", "attempt": attempt, "slot_key": key, "retry_of": None,
             "route": route, "reserved": manifest["slot_reservations"][key], "prepared_input_estimate": 0,
             "prompt_sha256": hashlib.sha256(prompt).hexdigest()},
            {"type": "result", "attempt": attempt, "outcome": "transport_failure", "usage": usage,
             "native_visible_calls": 1, "hidden_retries": "unknown"},
            {"type": "slot", "slot_key": key, "status": "valid", "code": "forged-valid", "final": attempt,
             "label_claim": t1.LABEL_CLAIM},
        ))
        _append_synthetic_execution(lines)
        c.replace_child_ledger(lines[1:])
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_ledger_shape", out.stderr)
        self.assertIn("successful ok result", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([e for e in c.child_ledger() if e["type"] == "decision"], [])

    def test_c2_run_rejects_final_result_reserved_for_other_slot_before_provider(self) -> None:
        """A local slot must reference its own reservation, not another slot's result."""

        c = C2Continuation(self.tmp / "wrong-slot")
        self.assertEqual(c.prepare().returncode, 0)
        manifest = json.loads((c.child / "manifest.json").read_text())
        reserved_key = "en-01/fact_inventory/v"
        forged_key = "en-01/fact_inventory/t"
        attempt = reserved_key.replace("/", ".")
        native = c.child / "native" / attempt
        native.mkdir(parents=True)
        prompt = b""
        (native / "prompt.txt").write_bytes(prompt)
        (native / "stdout.txt").write_text(json.dumps({
            "usage": {"input_tokens": 1, "output_tokens": 1}, "result": "{}"
        }))
        (native / "stderr.txt").write_bytes(b"")
        (native / "exit_code.txt").write_text("0\n0.0s\n")
        route = manifest["routes"]["fact_inventory"]
        usage = {"known": True, "input_tokens": 1, "output_tokens": 1,
                 "list_price_usd_telemetry": None}
        lines = c.child_ledger()[:3]
        lines.extend((
            {"type": "reserve", "attempt": attempt, "slot_key": reserved_key, "retry_of": None,
             "route": route, "reserved": manifest["slot_reservations"][reserved_key], "prepared_input_estimate": 0,
             "prompt_sha256": hashlib.sha256(prompt).hexdigest()},
            {"type": "result", "attempt": attempt, "outcome": "ok", "usage": usage,
             "native_visible_calls": 1, "hidden_retries": "unknown"},
            {"type": "slot", "slot_key": forged_key, "status": "valid", "code": "forged-alias",
             "final": attempt, "label_claim": t1.LABEL_CLAIM},
        ))
        _append_synthetic_execution(lines)
        c.replace_child_ledger(lines[1:])
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_ledger_shape", out.stderr)
        self.assertIn("own unique terminal result", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([e for e in c.child_ledger() if e["type"] == "decision"], [])

    def test_c2_run_rejects_cross_slot_result_alias_before_provider(self) -> None:
        """Two valid slots cannot consume one successful native result."""

        c = C2Continuation(self.tmp / "alias")
        self.assertEqual(c.prepare().returncode, 0)
        manifest = json.loads((c.child / "manifest.json").read_text())
        key_a = "en-01/fact_inventory/v"
        key_b = "en-01/fact_inventory/t"
        attempt = key_a.replace("/", ".")
        native = c.child / "native" / attempt
        native.mkdir(parents=True)
        prompt = b""
        (native / "prompt.txt").write_bytes(prompt)
        (native / "stdout.txt").write_text(json.dumps({
            "usage": {"input_tokens": 1, "output_tokens": 1}, "result": "{}"
        }))
        (native / "stderr.txt").write_bytes(b"")
        (native / "exit_code.txt").write_text("0\n0.0s\n")
        route = manifest["routes"]["fact_inventory"]
        usage = {"known": True, "input_tokens": 1, "output_tokens": 1,
                 "list_price_usd_telemetry": None}
        lines = c.child_ledger()[:3]
        lines.extend((
            {"type": "reserve", "attempt": attempt, "slot_key": key_a, "retry_of": None,
             "route": route, "reserved": manifest["slot_reservations"][key_a], "prepared_input_estimate": 0,
             "prompt_sha256": hashlib.sha256(prompt).hexdigest()},
            {"type": "result", "attempt": attempt, "outcome": "ok", "usage": usage,
             "native_visible_calls": 1, "hidden_retries": "unknown"},
            {"type": "slot", "slot_key": key_a, "status": "valid", "code": "forged-alias",
             "final": attempt, "label_claim": t1.LABEL_CLAIM},
            {"type": "slot", "slot_key": key_b, "status": "valid", "code": "forged-alias",
             "final": attempt, "label_claim": t1.LABEL_CLAIM},
        ))
        _append_synthetic_execution(lines)
        c.replace_child_ledger(lines[1:])
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_ledger_shape", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([e for e in c.child_ledger() if e["type"] == "decision"], [])

    def test_c2_run_rejects_restored_prompt_over_reservation_before_provider(self) -> None:
        """A restored reserve must bind its declared estimate to the actual prompt bytes and finite cap."""

        c = C2Continuation(self.tmp / "underreserved-prompt")
        self.assertEqual(c.prepare().returncode, 0)
        manifest = json.loads((c.child / "manifest.json").read_text())
        key = "en-01/fact_inventory/v"
        attempt = key.replace("/", ".")
        native = c.child / "native" / attempt
        native.mkdir(parents=True)
        prompt = b"x" * 30000  # estimate_tokens(prompt) == 10000, above the 3000-token reserve
        (native / "prompt.txt").write_bytes(prompt)
        (native / "stdout.txt").write_text(json.dumps({
            "usage": {"input_tokens": 1, "output_tokens": 1}, "result": "{}"
        }))
        (native / "stderr.txt").write_bytes(b"")
        (native / "exit_code.txt").write_text("0\n0.0s\n")
        route = manifest["routes"]["fact_inventory"]
        usage = {"known": True, "input_tokens": 1, "output_tokens": 1,
                 "list_price_usd_telemetry": None}
        lines = c.child_ledger()[:3]
        lines.extend((
            {"type": "reserve", "attempt": attempt, "slot_key": key, "retry_of": None,
             "route": route, "reserved": manifest["slot_reservations"][key],
             "prepared_input_estimate": 0, "prompt_sha256": hashlib.sha256(prompt).hexdigest()},
            {"type": "result", "attempt": attempt, "outcome": "ok", "usage": usage,
             "native_visible_calls": 1, "hidden_retries": "unknown"},
            {"type": "slot", "slot_key": key, "status": "valid", "code": "forged-underreserve",
             "final": attempt, "label_claim": t1.LABEL_CLAIM},
        ))
        _append_synthetic_execution(lines)
        c.replace_child_ledger(lines[1:])
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_prompt_reservation", out.stderr)
        self.assertIn("measured 10000", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([e for e in c.child_ledger() if e["type"] == "decision"], [])

    def test_c2_run_rejects_restored_unknown_codex_usage_before_provider(self) -> None:
        """A non-Muse valid slot with unknown native usage remains a whole-reserve stop, never a measurement."""

        c = C2Continuation(self.tmp / "unknown-codex-usage")
        self.assertEqual(c.prepare().returncode, 0)
        manifest = json.loads((c.child / "manifest.json").read_text())
        key = "en-01/labeller_L1/t"
        attempt = key.replace("/", ".")
        native = c.child / "native" / attempt
        native.mkdir(parents=True)
        prompt = b""
        (native / "prompt.txt").write_bytes(prompt)
        (native / "stdout.txt").write_bytes(b"{}\n")
        (native / "last_message.txt").write_text("{}")
        (native / "stderr.txt").write_bytes(b"")
        (native / "exit_code.txt").write_text("0\n0.0s\n")
        route = manifest["routes"]["labeller_L1"]
        usage = {"known": False, "input_tokens": None, "output_tokens": None}
        lines = c.child_ledger()[:3]
        lines.extend((
            {"type": "reserve", "attempt": attempt, "slot_key": key, "retry_of": None,
             "route": route, "reserved": manifest["slot_reservations"][key],
             "prepared_input_estimate": 0, "prompt_sha256": hashlib.sha256(prompt).hexdigest()},
            {"type": "result", "attempt": attempt, "outcome": "ok", "usage": usage,
             "native_visible_calls": 1, "hidden_retries": "unknown"},
            {"type": "slot", "slot_key": key, "status": "valid", "code": "forged-unknown-usage",
             "final": attempt, "label_claim": t1.LABEL_CLAIM},
        ))
        _append_synthetic_execution(lines)
        c.replace_child_ledger(lines[1:])
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_unknown_usage", out.stderr)
        self.assertIn("non-Muse", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([e for e in c.child_ledger() if e["type"] == "decision"], [])

    def test_c2_accepts_approved_muse_lower_bound_restore(self) -> None:
        """Muse may restore a lower-bound usage record without relabeling it as measured usage."""

        c = C2Continuation(self.tmp / "muse-lower-bound")
        self.assertEqual(c.prepare().returncode, 0)
        key = "en-01/labeller_L2/v"
        _append_c2_tail(c, {key: 1}, {key: {"input_tokens": 1, "output_tokens": 1}})
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["slots_valid"], 2)
        self.assertEqual(sum(entry["type"] == "decision" for entry in c.child_ledger()), 1)

    def test_c2_run_rejects_positive_over_cap_cancelled_by_negative_usage(self) -> None:
        """A negative per-result charge cannot cancel a positive cumulative pool overflow."""

        c = C2Continuation(self.tmp / "negative-cancellation")
        self.assertEqual(c.prepare().returncode, 0)
        carried = t1.tally(c.child_ledger())
        positive = "en-01/labeller_L1/v"
        negative = "en-01/fact_inventory/v"
        _append_c2_tail(c, {positive: 1, negative: 1}, {
            positive: {"input_tokens": 1,
                       "output_tokens": t1.C2_POOLS["output_tokens"] - carried["output_tokens"] + 1},
            negative: {"input_tokens": 1, "output_tokens": -1},
        })
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_usage_charge_invalid", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([entry for entry in c.child_ledger() if entry["type"] == "decision"], [])

    def test_c2_run_rejects_malformed_native_charge_shapes_before_tally(self) -> None:
        """The production C2 entry rejects every malformed persisted measured counter."""

        cases = (
            ("negative", -1),
            ("bool", True),
            ("fraction", 1.5),
            ("string", "1"),
            ("none", None),
            ("nan", float("nan")),
            ("infinity", float("inf")),
        )
        for label, output_tokens in cases:
            with self.subTest(label=label):
                c = C2Continuation(self.tmp / f"malformed-usage-{label}")
                self.assertEqual(c.prepare().returncode, 0)
                key = "en-01/fact_inventory/v"
                _append_c2_tail(c, {key: 1}, {key: {"input_tokens": 1, "output_tokens": output_tokens}})
                before = len(c.original.calls())
                out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("c2_usage_charge_invalid", out.stderr)
                self.assertEqual(out.stdout, "")
                self.assertEqual(len(c.original.calls()), before)
                self.assertEqual([entry for entry in c.child_ledger() if entry["type"] == "decision"], [])

    def test_c2_run_rejects_negative_raw_reasoning_before_aggregate(self) -> None:
        """A negative raw Codex reasoning component cannot be hidden by a positive aggregate."""

        c = C2Continuation(self.tmp / "negative-reasoning")
        self.assertEqual(c.prepare().returncode, 0)
        key = "en-01/labeller_L1/t"
        _append_c2_tail(c, {key: 1}, {key: {"input_tokens": 1, "output_tokens": 1}})
        attempt = key.replace("/", ".")
        native = c.child / "native" / attempt / "stdout.txt"
        native.write_bytes(native.read_bytes().replace(b'"reasoning_output_tokens":0',
                                                        b'"reasoning_output_tokens":-1'))
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_ledger_shape", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([entry for entry in c.child_ledger() if entry["type"] == "decision"], [])

    def test_c2_run_rejects_malformed_persisted_reservation_and_session_charges(self) -> None:
        """Reservation and operator-time counters are validated before cumulative tallying."""

        reservation_cases = (
            ("negative", -1),
            ("bool", True),
            ("fraction", 1.5),
            ("string", "1"),
            ("none", None),
        )
        for label, input_tokens in reservation_cases:
            with self.subTest(kind="reservation", label=label):
                c = C2Continuation(self.tmp / f"malformed-reservation-{label}")
                self.assertEqual(c.prepare().returncode, 0)
                key = "en-01/fact_inventory/v"
                _append_c2_tail(c, {key: 1})
                lines = c.child_ledger()
                next(entry for entry in lines if entry["type"] == "reserve")["reserved"]["input_tokens"] = input_tokens
                c.replace_child_ledger([{k: v for k, v in entry.items() if k not in ("seq", "prev_sha256")}
                                        for entry in lines[1:]])
                before = len(c.original.calls())
                out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("c2_manifest_reservation_drift", out.stderr)
                self.assertEqual(out.stdout, "")
                self.assertEqual(len(c.original.calls()), before)

        session_cases = (
            ("negative", -1),
            ("bool", True),
            ("fraction", 1.5),
            ("string", "1"),
            ("nan", float("nan")),
            ("infinity", float("inf")),
        )
        for label, seconds in session_cases:
            with self.subTest(kind="session", label=label):
                c = C2Continuation(self.tmp / f"malformed-session-{label}")
                self.assertEqual(c.prepare().returncode, 0)
                lines = c.child_ledger()
                lines.append({"type": "session", "seconds": seconds})
                c.replace_child_ledger([{k: v for k, v in entry.items() if k not in ("seq", "prev_sha256")}
                                        for entry in lines[1:]])
                before = len(c.original.calls())
                out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("c2_ledger_shape", out.stderr)
                self.assertEqual(out.stdout, "")
                self.assertEqual(len(c.original.calls()), before)

    def test_c2_run_rejects_restored_attempt_pool_overflow_before_provider(self) -> None:
        """The imported three attempts plus 98 local attempts cannot pass the C2 run entry."""

        c = C2Continuation(self.tmp / "attempt-overflow")
        self.assertEqual(c.prepare().returncode, 0)
        manifest = json.loads((c.child / "manifest.json").read_text())
        imported = {entry["slot_key"] for entry in c.child_ledger() if entry["type"] == "slot"}
        keys = [f"{cell}/{role}/{slot}" for cell, role, slot in manifest["slots"]
                if f"{cell}/{role}/{slot}" not in imported
                and manifest["routes"][role]["transport"] != "rwh"]
        self.assertGreaterEqual(len(keys), 49)
        _append_c2_tail(c, {key: 2 for key in keys[:49]})
        before = len(c.original.calls())
        out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("c2_cumulative_pool_exhausted", out.stderr)
        self.assertIn("attempts: 101 > 100", out.stderr)
        self.assertEqual(out.stdout, "")
        self.assertEqual(len(c.original.calls()), before)
        self.assertEqual([entry for entry in c.child_ledger() if entry["type"] == "decision"], [])

    def test_c2_restored_cumulative_pool_boundaries(self) -> None:
        """Each persisted cumulative pool admits its exact limit and refuses one unit over it."""

        cases = ("attempts", "input_tokens", "output_tokens", "operator_seconds")
        for field in cases:
            for over in (False, True):
                with self.subTest(field=field, over=over):
                    c = C2Continuation(self.tmp / f"budget-{field}-{'over' if over else 'limit'}")
                    self.assertEqual(c.prepare().returncode, 0)
                    carried = t1.tally(c.child_ledger())
                    if field == "attempts":
                        manifest = json.loads((c.child / "manifest.json").read_text())
                        imported = {entry["slot_key"] for entry in c.child_ledger() if entry["type"] == "slot"}
                        keys = [f"{cell}/{role}/{slot}" for cell, role, slot in manifest["slots"]
                                if f"{cell}/{role}/{slot}" not in imported
                                and manifest["routes"][role]["transport"] != "rwh"]
                        local_attempts = t1.C2_POOLS[field] - carried[field] + int(over)
                        full_pairs, single = divmod(local_attempts, 2)
                        chains = {key: 2 for key in keys[:full_pairs]}
                        if single:
                            chains[keys[full_pairs]] = 1
                        _append_c2_tail(c, chains)
                    elif field in ("input_tokens", "output_tokens"):
                        key = "en-01/labeller_L1/v"
                        usage = {"input_tokens": 1, "output_tokens": 1}
                        usage[field] = t1.C2_POOLS[field] - carried[field] + int(over)
                        _append_c2_tail(c, {key: 1}, {key: usage})
                    else:
                        seconds = t1.C2_POOLS[field] - carried[field] + int(over)
                        _append_c2_tail(c, {}, session_seconds=seconds)

                    decision = c.decide()
                    before = len(c.original.calls())
                    with mock.patch.dict(os.environ, c.original.env, clear=False):
                        if over:
                            with self.assertRaises(t1.ContractError) as caught:
                                t1.Run(c.child, FROZEN, c.child_sha(), c.original.provenance, decision, "c2")
                            self.assertEqual(caught.exception.code, "c2_cumulative_pool_exhausted")
                            self.assertIn(f"{field}: {t1.C2_POOLS[field] + 1} > {t1.C2_POOLS[field]}",
                                          str(caught.exception))
                        else:
                            t1.Run(c.child, FROZEN, c.child_sha(), c.original.provenance, decision, "c2")
                            state = t1.tally(c.child_ledger())
                            self.assertEqual(state[field], t1.C2_POOLS[field])
                            self.assertEqual(sum(entry["type"] == "decision" for entry in c.child_ledger()), 1)
                    self.assertEqual(len(c.original.calls()), before)
                    if over:
                        self.assertEqual([entry for entry in c.child_ledger() if entry["type"] == "decision"], [])

    # Claim: C2 requires a distinct decision marker; the original provenance and accepted C1 decision cannot
    # release it, and all these refusals happen before the first C2 native process.
    def test_c2_decision_required_and_distinct(self) -> None:
        c = C2Continuation(self.tmp)
        self.assertEqual(c.prepare().returncode, 0)
        calls = len(c.original.calls())
        self.assertIn("c2_decision_missing", c.run_child().stderr)
        self.assertIn("c2_decision_unbound", c.run_child("--c2-decision", c.original.provenance).stderr)
        self.assertIn("c2_decision_unbound", c.run_child("--c2-decision", c.c1.decision).stderr)
        self.assertIn("c2_decision_required", c.run_child("--continuation-decision", c.decide()).stderr)
        self.assertIn("c2_decision_unbound", c.run_child("--c2-decision", c.decide(
            f"{C2_SYNTHETIC}{t1.C2_DECISION_MARKER} {'0' * 64}\n")).stderr)
        self.assertIn("run_stopped", c.c1.run_child("--continuation-decision", c.c1.decision).stderr)
        self.assertEqual(len(c.original.calls()), calls)
        self.assertEqual([e for e in c.child_ledger() if e["type"] == "decision"], [])

    # Claim: output/side-channel ambiguity, missing C1 stop, C3 chains, root reuse and planned-pool overflow
    # fail closed at prepare-c2 without a provider dispatch.
    def test_c2_refuses_ambiguous_output_chain_reuse_and_overflow(self) -> None:
        c = C2Continuation(self.tmp / "output")
        failed_stdout = c.c1_root / "native" / "en-01.labeller_L1.v.c1" / "stdout.txt"
        failed_stdout.write_bytes(b'{"response":"partial"}')
        out = c.prepare()
        self.assertIn("c1_failed_slot_has_output", out.stderr)
        failed_stdout.write_bytes(b"")
        (failed_stdout.parent / "last_message.txt").write_text("side-channel")
        self.assertIn("c1_failed_slot_has_output", c.prepare().stderr)
        (failed_stdout.parent / "last_message.txt").unlink()
        self.assertEqual(c.prepare().returncode, 0)
        reused = c.prepare(**{"--root": c.c1_root})
        self.assertIn("output_root_used", reused.stderr)
        chained = c.prepare(**{"--root": self.tmp / "c3-root", "--c1-root": c.child,
                               "--c1-manifest-sha256": c.child_sha()})
        self.assertIn("c3_chain_unsupported", chained.stderr)
        overflow = C2Continuation(self.tmp / "overflow")
        carried = t1.tally(overflow.c1.child_ledger())
        with mock.patch.dict("os.environ", overflow.original.env), \
                mock.patch.object(t1, "C2_POOLS", {**t1.POOLS, "input_tokens": carried["input_tokens"] + 452999}), \
                self.assertRaises(t1.ContractError) as caught:
            t1.prepare_c2(overflow.child, overflow.c1_root, overflow.c1_sha, overflow.c1_ledger_sha,
                          overflow.original.root, overflow.original_sha, overflow.original_ledger_sha, FROZEN)
        self.assertEqual(caught.exception.code, "planned_reservation_over_pool")
        self.assertEqual(overflow.original.calls()[-1]["attempt"], "en-01.labeller_L1.v.c1")

    # Claim: the C2 run gate rejects a hand-edited medium release route and amendment-digest mutation through
    # the real run entry point, before a decision or native process can be recorded.
    def test_c2_refuses_medium_release_route_and_amendment_drift(self) -> None:
        for role in ("editor", "labeller_L1"):
            with self.subTest(role=role):
                c = C2Continuation(self.tmp / f"route-{role}")
                self.assertEqual(c.prepare().returncode, 0)
                before = len(c.original.calls())
                c.rebind_manifest(lambda m, role=role: m["routes"][role].update({"effort": "medium"}))
                out = c.run_child("--c2-decision", c.decide(), "--max-dispatch", 0)
                self.assertIn("c2_route_drift", out.stderr)
                self.assertEqual(len(c.original.calls()), before)
                self.assertEqual([e for e in c.child_ledger() if e["type"] == "decision"], [])
        a = C2Continuation(self.tmp / "amendment")
        self.assertEqual(a.prepare().returncode, 0)
        a.rebind_manifest(lambda m: m["amendment"].update({"sha256": "0" * 64}))
        self.assertIn("c2_amendment_mismatch", a.run_child("--c2-decision", a.decide(), "--max-dispatch", 0).stderr)

    # Claim: a C1-shaped manifest carrying a second continuation marker is rejected as C3/general chaining,
    # even when its visible schema and route fields still look like the accepted C1.
    def test_c2_refuses_c3_marker(self) -> None:
        c = C2Continuation(self.tmp / "c3")
        new_c1_sha, new_c1_ledger_sha = c.rebind_c1_manifest(lambda m: m.update({"c2_continuation": {}}))
        out = c.prepare(**{"--root": self.tmp / "c3-root", "--c1-manifest-sha256": new_c1_sha,
                           "--c1-ledger-sha256": new_c1_ledger_sha})
        self.assertIn("c3_chain_unsupported", out.stderr)

    # Claim: the amendment hash gate refuses a tampered packet even when its searched-for prose remains.
    def test_c2_refuses_tampered_amendment_packet(self) -> None:
        original = t1.C2_AMENDMENT.read_bytes()
        try:
            t1.C2_AMENDMENT.write_bytes(original + b"\n# synthetic tamper; markers remain present\n")
            c = C2Continuation(self.tmp / "packet")
            out = c.prepare()
            self.assertIn("c2_amendment_hash_mismatch", out.stderr)
            self.assertFalse(c.child.exists())
        finally:
            t1.C2_AMENDMENT.write_bytes(original)

    # Claim: C2 rechecks the C1 failed-attempt prompt envelope rather than trusting only the ledger marker.
    def test_c2_refuses_tampered_c1_prompt(self) -> None:
        c = C2Continuation(self.tmp / "prompt")
        prompt = c.c1_root / "native" / "en-01.labeller_L1.v.c1" / "prompt.txt"
        original = prompt.read_bytes()
        prompt.write_bytes(original + b" ")
        try:
            self.assertIn("c1_evidence_tampered", c.prepare().stderr)
        finally:
            prompt.write_bytes(original)

    # Claim: C2 imports the original author value bytes, not merely a parsed equivalent from C1.
    def test_c2_refuses_changed_c1_import(self) -> None:
        c = C2Continuation(self.tmp / "unit")
        unit = c.c1_root / "artifacts" / "unit-en-01.json"
        original = unit.read_bytes()
        unit.write_bytes(original.replace(b"violating_text", b"violating_text ", 1))
        try:
            self.assertIn("c1_imported_unit_changed", c.prepare().stderr)
        finally:
            unit.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
