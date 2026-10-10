"""Focused tests for the minimal real T1 executor (tools/pilot_t1.py).

Every native process here is the intercepted fake transport in tests/fixtures; no model is called.
A pass proves route freezing, ledger ordering, accounting stops and validator binding on synthetic
responses; it proves nothing about real model output, real usage figures or provider limits.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOL = REPOSITORY_ROOT / "tools" / "pilot_t1.py"
FAKE = REPOSITORY_ROOT / "tests" / "fixtures" / "pilot_t1_fake_transport.py"
FAKE_GEMINI_SETTINGS = REPOSITORY_ROOT / "tests" / "fixtures" / "pilot_t1_fake_gemini_settings.mjs"
INSTALLED_GEMINI = shutil.which("gemini")
sys.path.insert(0, str(REPOSITORY_ROOT))

from tests.test_corpus_contract import frozen_dir
from tools import pilot_prompts as pp
from tools import pilot_t1 as t1
from tools.corpus_contract import ContractError

FROZEN = frozen_dir()
BINS = ("claude", "codex", "gemini", "rwh")


class Harness:
    def __init__(self, tmp: Path, mode: str = "") -> None:
        self.tmp, self.bin, self.root = tmp, tmp / "bin", tmp / "t1-root"
        self.bin.mkdir(parents=True)
        self.home = tmp / "home"
        rwh = self.home.joinpath(*t1.ACCEPTED_RWH)
        rwh.parent.mkdir(parents=True)
        for target in [self.bin / name for name in BINS if name not in ("rwh", "gemini")] + [rwh]:
            shutil.copy(FAKE, target)
            target.chmod(0o755)
        (self.bin / "gemini").symlink_to(self.gemini_package("gemini-pkg"))
        # A PATH rwh that is not the accepted build must never be dispatched.
        (self.bin / "rwh").write_text("#!/bin/sh\nexit 99\n")
        (self.bin / "rwh").chmod(0o755)
        self.provenance = tmp / "owner.md"
        self.provenance.write_text(f'Owner replied: "{t1.OWNER_QUOTE}, сколько можно уже)".\n', "utf-8")
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", HOME=str(self.home),
                        FAKE_ROOT=str(self.root), FAKE_MODE=mode)

    def gemini_package(self, name: str) -> Path:
        """A fake installed Gemini package: <pkg>/dist/index.js plus its settings loader, like the real layout."""

        dist = self.tmp / name / "dist"
        (dist / "src" / "config").mkdir(parents=True)
        shutil.copy(FAKE, dist / "index.js")
        (dist / "index.js").chmod(0o755)
        shutil.copy(FAKE_GEMINI_SETTINGS, dist / "src" / "config" / "settings.js")
        return dist / "index.js"

    def cli(self, *args: object) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True,
                              env=self.env, cwd=REPOSITORY_ROOT, check=False, timeout=300)

    def freeze(self) -> str:
        out = self.cli("freeze", "--root", self.root, "--frozen", FROZEN, "--owner-provenance", self.provenance)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)["manifest_sha256"]

    def run(self, sha: str, *extra: object) -> subprocess.CompletedProcess[str]:
        return self.cli("run", "--root", self.root, "--frozen", FROZEN, "--owner-provenance", self.provenance,
                        "--manifest-sha256", sha, *extra)

    def ledger(self) -> list[dict]:
        return [json.loads(line) for line in (self.root / "ledger.jsonl").read_text().splitlines()]

    def calls(self) -> list[dict]:
        log = self.tmp / "fake-calls.log"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


class T1Test(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # Claim: a full run through the production CLI freezes exact routes and per-slot reservations, reserves
    # before every native dispatch of all 73 planned slots (12 audits and 4 fixed controls included),
    # persists native output before each result, evaluates the preservation gate apart from agreement and
    # never claims qualification. Limit: fake responses; real model output and usage are not exercised.
    def test_full_run_routes_reservations_and_claims(self) -> None:
        h = Harness(self.tmp)
        sha = h.freeze()
        manifest = json.loads((h.root / "manifest.json").read_text())
        self.assertEqual(len(manifest["slots"]), 73)
        self.assertEqual(manifest["routes"]["labeller_L2"]["model_id"], "muse-spark-1.3")
        self.assertTrue(manifest["routes"]["labeller_L2"]["binary"].endswith(".local/share/rwh/bin/rwh"))
        self.assertEqual(manifest["routes"]["editor"]["model_id"], "gpt-6-luna")
        self.assertEqual(manifest["routes"]["oracle"]["model_id"], "claude-opus-5-5")
        self.assertEqual(manifest["planned_reservation"], {"input_tokens": 455_500, "output_tokens": 192_000})
        out = h.run(sha)
        self.assertEqual(out.returncode, 0, out.stderr)
        rep = json.loads(out.stdout)
        self.assertEqual(rep["slots_recorded"], 73)
        self.assertEqual(rep["slots_not_dispatched"], 0)
        self.assertEqual(rep["slots_valid"], 73)
        self.assertEqual(rep["attempts"], 73)
        self.assertEqual(rep["muse_requests"], 6)
        self.assertEqual(rep["muse_step_bound"], 36)
        self.assertEqual(rep["hidden_retries"], "unknown")
        self.assertFalse(rep["eligible_for_qualification"])
        self.assertIn("not human-reference accuracy", rep["label_claim"])
        gate = rep["preservation_gate"]
        self.assertEqual(gate["controls"], dict.fromkeys(t1.CONTROLS, "detected"))
        self.assertTrue(gate["passed"])
        self.assertEqual(gate["unit_audits_valid"], "12/12")
        self.assertEqual(len(h.calls()), 73)  # the fake exits 97 if no open reservation exists
        ledger = h.ledger()
        reserved = [e["slot_key"] for e in ledger if e["type"] == "reserve"]
        self.assertEqual(reserved, ["/".join(s) for s in manifest["slots"]])  # every planned slot, in order
        for entry in ledger:
            if entry["type"] == "result":
                self.assertTrue((h.root / "native" / entry["attempt"] / "stdout.txt").exists())
        slots = {e["slot_key"]: e for e in ledger if e["type"] == "slot"}
        self.assertEqual(slots["en-01/fact_inventory/v"]["status"], "valid")
        self.assertEqual(slots["en-01/oracle/src-v"]["status"], "valid")
        self.assertEqual(slots["en-01/labeller_L2/v"]["status"], "valid")
        for control, (language, kind) in t1.CONTROLS.items():
            spec = json.loads((h.root / "artifacts" / f"control-{control}.json").read_text())
            self.assertEqual((spec["kind"], spec["source_cell"][:2]), (kind, language))
            self.assertNotEqual(spec["output"], spec["source"])  # known damage, persisted before dispatch
            self.assertNotIn(spec["damaged_quote"], spec["output"])
            self.assertTrue(spec["damaged_fact_ids"])
        codex = next(c for c in h.calls() if c["bin"] == "codex")
        self.assertIn('model_reasoning_effort="medium"', codex["argv"])
        rwh = next(c for c in h.calls() if c["bin"] == "rwh")
        self.assertIn("--bash-network=false", rwh["argv"])
        # A completed root resumes to nothing new and dispatches nothing.
        again = h.run(sha)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertEqual(len(h.calls()), 73)

    # Claim: the control gate classifies a bound audit that calls damaged facts preserved as "missed" (a
    # detector failure, gate not passed) and refuses audits whose quotes are not in the output.
    def test_control_missed_and_unbound_audit(self) -> None:
        h = Harness(self.tmp / "miss", "audit-miss")
        out = h.run(h.freeze())
        self.assertEqual(out.returncode, 0, out.stderr)
        gate = json.loads(out.stdout)["preservation_gate"]
        self.assertEqual(gate["controls"], dict.fromkeys(t1.CONTROLS, "missed"))
        self.assertFalse(gate["passed"])
        u = Harness(self.tmp / "unbound", "audit-unbound")
        out = u.run(u.freeze())
        self.assertEqual(out.returncode, 0, out.stderr)
        rep = json.loads(out.stdout)
        self.assertEqual(rep["preservation_gate"]["controls"], dict.fromkeys(t1.CONTROLS, "invalid"))
        self.assertEqual(rep["preservation_gate"]["unit_audits_valid"], "0/12")
        slots = {e["slot_key"]: e for e in u.ledger() if e["type"] == "slot"}
        self.assertEqual(slots["en-01/preservation_auditor/out-v-on"]["code"], "COUNTERPART_AUDIT_INVALID")

    # Claim: an unbound fact inventory is never fed to the auditor: dependent audits are not dispatched
    # (no reservation, no call) and controls are recorded unbuildable, never "detected".
    def test_unbound_inventory_blocks_audits_and_controls(self) -> None:
        h = Harness(self.tmp, "facts-unbound")
        out = h.run(h.freeze())
        self.assertEqual(out.returncode, 0, out.stderr)
        rep = json.loads(out.stdout)
        self.assertEqual(rep["slots_not_dispatched"], 16)
        self.assertEqual(rep["preservation_gate"]["controls"], dict.fromkeys(t1.CONTROLS, "unbuildable"))
        self.assertFalse(rep["preservation_gate"]["passed"])
        reserved = {e["slot_key"] for e in h.ledger() if e["type"] == "reserve"}
        self.assertFalse(any("preservation_auditor" in key for key in reserved))
        slots = {e["slot_key"]: e for e in h.ledger() if e["type"] == "slot"}
        self.assertEqual(slots["ru-05/preservation_auditor/out-t-off"]["reason"],
                         "dependency_failed:fact_inventory/t")

    # Claim: a representative in-contract RU core-on editor prompt and RU audit prompt fit their frozen
    # reservations, one estimated token more is refused before dispatch, and a plan over the pool refuses.
    # Limit: the estimate is the bytes/3 heuristic, not a tokenizer count.
    def test_ru_reservations_admit_and_refuse(self) -> None:
        h = Harness(self.tmp)
        sha = h.freeze()
        words = ["кэширование", "задержка", "регион", "сервис", "пользователи", "миграция", "нагрузка"]
        sentences = [" ".join(words[(i + j) % len(words)] for j in range(14)) + f" {i + 2}." for i in range(60)]
        text = " ".join(sentences).encode()[:pp.DOC_BYTES[1]].decode("utf-8", "ignore").rsplit(".", 1)[0] + "."
        unit = {"cell": "ru-05", "language": "ru", "violating_text": text, "compliant_text": text + " Итог.",
                "violation_note": "Размыто, заметка."}
        with mock.patch.dict(os.environ, h.env):
            run = t1.Run(h.root, FROZEN, sha, h.provenance)
            editor = pp.build_prompt(run.frame, run.evaluator, unit, "editor", "v-on", "pilot")
            self.assertGreater(t1.estimate_tokens(editor), 4000)  # the rev1 reservation would have stopped here
            facts = []
            for index, quote in enumerate(s.strip() for s in text.split(". ")):
                quote = quote if quote.endswith(".") else quote + "."
                values = dict.fromkeys(run.evaluator._ATOMIC_FACT_FIELDS, "not-applicable")
                values.update(quantity=" ".join(re.findall(r"\d+", quote)), event=quote,
                              measurement_status="observed", window_kind="point-in-time")
                facts.append({"id": f"f{index}", "source_quote": quote, "source_facts": values, "rationale": "r"})
            manifest, frame = run.audit_frame(text)
            inventory = {"run_id": frame.run_id, "source_document_sha256": frame.source_document_sha256,
                         "facts": facts, "rationale": "r"}
            audit = run.evaluator.build_counterpart_audit_prompt(
                manifest, frame, run.audit_output(frame, text, "x"), inventory)
            route = run.manifest["routes"]["editor"]
            run.reserve(route, editor, "a1", "ru-05/editor/v-on", None)  # admitted
            run.reserve(run.manifest["routes"]["preservation_auditor"], audit, "a2",
                        "ru-05/preservation_auditor/out-v-on", None)  # admitted
            limit = run.manifest["slot_reservations"]["ru-05/editor/v-on"]["input_tokens"]
            with self.assertRaises(ContractError) as caught:
                run.reserve(route, "ж" * (limit * 3 // 2 + 2), "a3", "ru-05/editor/v-off", None)
            self.assertEqual(caught.exception.code, "prepared_input_over_reservation")
        reservations = dict(json.loads((h.root / "manifest.json").read_text())["slot_reservations"])
        reservations["ru-05/editor/v-on"] = {"input_tokens": 7000 + 500_000 - 455_500 + 1, "output_tokens": 3000}
        with self.assertRaises(ContractError) as caught:
            t1.planned_reservation(reservations)
        self.assertEqual(caught.exception.code, "planned_reservation_over_pool")

    # Claim: the L2 route is the smoke-accepted rwh build; a build whose `run` lacks the frozen flags is
    # refused offline at freeze, and the PATH rwh (exits 99 here) is never dispatched.
    def test_rwh_route_capability_refused(self) -> None:
        h = Harness(self.tmp, "rwh-no-run")
        out = h.cli("freeze", "--root", h.root, "--frozen", FROZEN, "--owner-provenance", h.provenance)
        self.assertEqual(out.returncode, 1)
        self.assertIn("REFUSE transport_route_unsupported", out.stderr)
        self.assertFalse(h.root.exists())

    # Claim: a used output root is refused; a budget never restarts by re-freezing.
    def test_used_root_refused(self) -> None:
        h = Harness(self.tmp)
        h.freeze()
        out = h.cli("freeze", "--root", h.root, "--frozen", FROZEN, "--owner-provenance", h.provenance)
        self.assertIn("output_root_used", out.stderr)

    # Claim: provenance without the owner's message, or swapped after freezing, is refused.
    def test_owner_provenance_bound(self) -> None:
        h = Harness(self.tmp)
        good = h.provenance.read_text()
        h.provenance.write_text("TOY-NOT-AN-OWNER-SIGNATURE\n")
        out = h.cli("freeze", "--root", h.root, "--frozen", FROZEN, "--owner-provenance", h.provenance)
        self.assertIn("owner_provenance_mismatch", out.stderr)
        h.provenance.write_text(good)
        sha = h.freeze()
        h.provenance.write_text(good + "edited\n")
        self.assertIn("owner_provenance_mismatch", h.run(sha).stderr)
        self.assertEqual(h.calls(), [])

    # Claim: missing, corrupt or re-chained ledgers and a wrong manifest digest refuse before any call.
    def test_ledger_integrity_refusals(self) -> None:
        h = Harness(self.tmp)
        sha = h.freeze()
        self.assertIn("manifest_hash_mismatch", h.run("0" * 64).stderr)
        ledger = h.root / "ledger.jsonl"
        good = ledger.read_bytes()
        ledger.write_bytes(good.replace(b'"genesis"', b'"genesiS"'))
        self.assertIn("ledger_manifest_mismatch", h.run(sha).stderr)
        ledger.write_bytes(good + b'{"seq":2,"prev_sha256":"' + b"0" * 64 + b'","type":"session","seconds":0}\n')
        self.assertIn("ledger_corrupt", h.run(sha).stderr)
        ledger.write_bytes(good[:-1])
        self.assertIn("ledger_corrupt", h.run(sha).stderr)
        ledger.unlink()
        self.assertIn("ledger_missing", h.run(sha).stderr)
        self.assertEqual(h.calls(), [])

    # Claim: an open reservation on resume is an interruption: whole reservation charged, spend stops,
    # and a later run refuses instead of silently resuming.
    def test_interrupted_attempt_stops(self) -> None:
        h = Harness(self.tmp)
        sha = h.freeze()
        led = t1.Ledger(h.root, sha)
        led.append({"type": "reserve", "attempt": "en-01.author.author", "slot_key": "en-01/author/author",
                    "retry_of": None, "route": {"transport": "claude"},
                    "reserved": {"input_tokens": 2500, "output_tokens": 6000}})
        self.assertIn("interrupted_attempt", h.run(sha).stderr)
        self.assertIn("run_stopped", h.run(sha).stderr)
        state = t1.tally(h.ledger())
        self.assertEqual((state["input_tokens"], state["output_tokens"]), (2500, 6000))
        self.assertEqual(h.calls(), [])

    # Claim: unknown usage from a metered-accounting route consumes the reservation and stops spend.
    def test_unknown_usage_stops(self) -> None:
        h = Harness(self.tmp, "claude-no-usage")
        sha = h.freeze()
        self.assertIn("unknown_usage", h.run(sha).stderr)
        self.assertEqual(len(h.calls()), 1)
        self.assertEqual(t1.tally(h.ledger())["output_tokens"], 6000)

    # Claim: Muse missing telemetry is recorded unknown (not zero) under the soft exception, the
    # reservation stays charged, and the run continues; other routes keep their hard stop.
    def test_muse_soft_accounting(self) -> None:
        h = Harness(self.tmp, "muse-no-telemetry")
        sha = h.freeze()
        out = h.run(sha, "--max-dispatch", 5)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = [e for e in h.ledger() if e["type"] == "result" and "labeller_L2" in e["attempt"]]
        self.assertEqual(len(result), 2)
        self.assertIsNone(result[0]["usage"]["output_tokens"])
        self.assertEqual(result[0]["usage"]["hidden_retries"], "unknown")

    # Claim: a semantic refusal is never re-asked (one attempt), while a transport failure gets
    # exactly one retry that counts against the attempt cap.
    def test_no_semantic_reask_one_transport_retry(self) -> None:
        h = Harness(self.tmp, "bad-quote")
        sha = h.freeze()
        h.run(sha, "--max-dispatch", 8)
        slots = {e["slot_key"]: e for e in h.ledger() if e["type"] == "slot"}
        self.assertEqual(slots["en-01/oracle/src-v"]["code"], "quote_not_in_document")
        self.assertEqual(sum("en-01.oracle.src-v" in c["attempt"] for c in h.calls()), 1)
        g = Harness(self.tmp / "g", "codex-fail")
        sha = g.freeze()
        g.run(sha, "--max-dispatch", 10)
        editor = [c for c in g.calls() if c["bin"] == "codex"]
        self.assertEqual([c["attempt"] for c in editor], ["en-01.editor.v-off", "en-01.editor.v-off.retry"])
        slots = {e["slot_key"]: e for e in g.ledger() if e["type"] == "slot"}
        self.assertEqual(slots["en-01/editor/v-off"]["status"], "invalid")

    # Claim: an invalid author output fails its unit's dependants without rerolling the author.
    def test_author_failure_not_rerolled(self) -> None:
        h = Harness(self.tmp, "author-bad")
        sha = h.freeze()
        h.run(sha, "--max-dispatch", 3)
        slots = {e["slot_key"]: e for e in h.ledger() if e["type"] == "slot"}
        self.assertEqual(slots["en-01/author/author"]["code"], "author_shape")
        self.assertEqual(slots["en-01/labeller_L1/v"]["reason"], "dependency_failed:author")
        self.assertEqual(len(h.calls()), 1)

    # Claim: a held lock and a swapped transport binary refuse before any dispatch.
    def test_lock_and_binary_swap(self) -> None:
        h = Harness(self.tmp)
        sha = h.freeze()
        (h.root / "run.lock").write_text("other")
        self.assertIn("run_locked", h.run(sha).stderr)
        (h.root / "run.lock").unlink()
        (h.bin / "gemini").unlink()
        (h.bin / "gemini").symlink_to(h.gemini_package("gemini-pkg-swapped"))
        self.assertIn("transport_binary_changed", h.run(sha).stderr)
        self.assertEqual(h.calls(), [])

    # Claim: route drift from the accepted selection refuses at freeze (narrowing: one effort changed).
    def test_route_drift_refused(self) -> None:
        h = Harness(self.tmp)
        drift = dict(t1.ROUTES, oracle=("claude-opus-5-5", "high", "claude", "claude-cli-login:~/.claude"))
        with mock.patch.dict(os.environ, {"PATH": h.env["PATH"], "HOME": h.env["HOME"]}), mock.patch.object(t1, "ROUTES", drift), \
                self.assertRaises(ContractError) as caught:
            t1.load_routes()
        self.assertEqual(caught.exception.code, "route_drift")

    # Claim: reservations are checked against the pools before dispatch; one token short refuses.
    def test_pool_and_prepared_input_refusals(self) -> None:
        h = Harness(self.tmp)
        sha = h.freeze()
        with mock.patch.dict(os.environ, h.env):
            run = t1.Run(h.root, FROZEN, sha, h.provenance)
            pools = dict(t1.POOLS, output_tokens=5999)  # author reserves 6000
            with mock.patch.object(t1, "POOLS", pools), self.assertRaises(ContractError) as caught:
                run.execute(None)
            self.assertEqual(caught.exception.code, "token_pool_exhausted")
        self.assertEqual(h.calls(), [])
        g = Harness(self.tmp / "g")
        sha = g.freeze()
        with mock.patch.dict(os.environ, g.env):
            run = t1.Run(g.root, FROZEN, sha, g.provenance)
            run.manifest["slot_reservations"]["en-01/author/author"]["input_tokens"] = 10
            with self.assertRaises(ContractError) as caught:
                run.execute(None)
            self.assertEqual(caught.exception.code, "prepared_input_over_reservation")
        self.assertEqual(g.calls(), [])

    # Claim (regression, real defect 1): the reviewed route's plan-mode prerequisite is caught at freeze, before
    # any reservation or dispatch. Narrowing mutant: the per-invocation settings keep the key but leave plan off
    # (GEMINI_SYSTEM_SETTINGS plan=False) -> freeze refuses and nothing is dispatched. Positive control: the
    # unmutated route freezes and every Gemini dispatch carries a task-owned settings file with plan on.
    # Limit: the fake loader stands in for the installed one here; test_installed_gemini_plan_route covers that.
    def test_gemini_plan_prerequisite_refused_before_dispatch(self) -> None:
        h = Harness(self.tmp)
        env = {"PATH": h.env["PATH"], "HOME": h.env["HOME"]}
        mutant = {"experimental": {"plan": False}}
        with mock.patch.dict(os.environ, env), mock.patch.object(t1, "GEMINI_SYSTEM_SETTINGS", mutant), \
                self.assertRaises(ContractError) as caught:
            t1.load_routes()
        self.assertEqual(caught.exception.code, "transport_route_unsupported")
        # Hostile user setting: experimental.plan=false in ~/.gemini cannot switch the task-owned flag off.
        (h.home / ".gemini").mkdir()
        (h.home / ".gemini" / "settings.json").write_text(json.dumps({"experimental": {"plan": False}}))
        sha = h.freeze()
        out = h.run(sha)
        self.assertEqual(out.returncode, 0, out.stderr)
        gemini = [c for c in h.calls() if c["bin"] == "gemini"]
        self.assertTrue(gemini)
        for call in gemini:
            self.assertEqual(call["argv"][call["argv"].index("--approval-mode") + 1], "plan")  # no-write mode kept
            self.assertNotIn("--yolo", call["argv"])
            settings = Path(call["env"]["GEMINI_CLI_SYSTEM_SETTINGS_PATH"])
            self.assertEqual(json.loads(settings.read_text()), {"experimental": {"plan": True}})
            self.assertTrue(settings.resolve().is_relative_to((h.root / "native").resolve()))  # task-owned, never the user's account
            self.assertFalse(Path(call["cwd"]).resolve().is_relative_to(REPOSITORY_ROOT))
        self.assertEqual(json.loads((h.home / ".gemini" / "settings.json").read_text()),
                         {"experimental": {"plan": False}})  # user settings untouched

    # Claim (regression, real defect 1, installed code): the installed Gemini CLI's own settings loader, run
    # offline with no model call, refuses the original route (no task-owned settings, exactly the T1 failure) and
    # accepts the corrected one, also against a hostile user setting. The installed config parser still guards
    # plan on experimental.plan, so this probe tests the flag that failed. Limit: skipped without a gemini binary;
    # it proves settings acceptance only, not a live model response.
    @unittest.skipUnless(INSTALLED_GEMINI, "installed gemini CLI not present")
    def test_installed_gemini_plan_route(self) -> None:
        binary = os.path.realpath(INSTALLED_GEMINI)
        config_js = Path(binary).parent / "src" / "config" / "config.js"
        self.assertIn("experimental?.plan", config_js.read_text("utf-8"))
        work = self.tmp / "work"
        work.mkdir()
        t1.gemini_preflight(binary, work)  # corrected route: admitted
        with self.assertRaises(ContractError) as caught:
            t1.gemini_preflight(binary, work, {"GEMINI_CLI_SYSTEM_SETTINGS_PATH": str(work / "absent.json")})
        self.assertEqual(caught.exception.code, "transport_route_unsupported")  # original route: refused
        home = self.tmp / "hostile-home"
        (home / ".gemini").mkdir(parents=True)
        (home / ".gemini" / "settings.json").write_text(json.dumps({"experimental": {"plan": False}}))
        t1.gemini_preflight(binary, work, {**t1.gemini_isolation(work), "HOME": str(home),
                                           "GEMINI_CLI_HOME": str(home)})
        with self.assertRaises(ContractError):
            t1.gemini_preflight(binary, work, {"GEMINI_CLI_SYSTEM_SETTINGS_PATH": str(work / "absent.json"),
                                               "HOME": str(home), "GEMINI_CLI_HOME": str(home)})

    # Claim (regression, real defect 2): every Claude dispatch replaces the default coding system prompt, loads
    # no setting sources, CLAUDE.md, auto-memory or skills, runs tools-off in an empty cwd outside the repo, and
    # still sends the exact slot prompt on stdin with the frozen model/effort. Narrowing mutants: each one drops a
    # single isolation element while the rest stays (the argv flag, the env switch, or the cwd) and this test
    # fails. Limit: proves local invocation assembly only; the actual token reduction is unmeasured.
    def test_claude_inference_context_isolated(self) -> None:
        h = Harness(self.tmp)
        out = h.run(h.freeze())
        self.assertEqual(out.returncode, 0, out.stderr)
        self.check_claude_isolation(h)
        argv, _ = t1.command({"transport": "claude", "binary": "claude", "model_id": "claude-opus-5-5",
                              "effort": "medium"}, self.write_prompt("exact prompt"), self.tmp)
        mutants = {
            "system prompt kept": [a for a in argv if a not in ("--system-prompt", t1.CLAUDE_SYSTEM_PROMPT)],
            "settings loaded": [a for i, a in enumerate(argv) if a != "--setting-sources"
                                and not (i and argv[i - 1] == "--setting-sources")],
            "skills loaded": [a for a in argv if a != "--disable-slash-commands"],
        }
        for label, mutant in mutants.items():
            with self.subTest(label), self.assertRaises((AssertionError, ValueError)):
                self.check_claude_argv(mutant)
        with mock.patch.object(t1, "CLAUDE_ENV", {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}):
            env, cwd = t1.isolation({"transport": "claude"}, self.tmp / "a1", self.tmp)
        self.assertNotIn("CLAUDE_CODE_DISABLE_CLAUDE_MDS", env)  # the env mutant is observable to the check
        self.assertFalse(cwd.is_relative_to(REPOSITORY_ROOT))

    def write_prompt(self, text: str) -> Path:
        path = self.tmp / "prompt.txt"
        path.write_text(text, "utf-8")
        return path

    def check_claude_argv(self, argv: list[str]) -> None:
        self.assertEqual(argv[argv.index("--system-prompt") + 1], t1.CLAUDE_SYSTEM_PROMPT)
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "")
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertIn("--disable-slash-commands", argv)
        self.assertIn("--strict-mcp-config", argv)
        self.assertNotIn("--append-system-prompt", argv)

    def check_claude_isolation(self, h: Harness) -> None:
        ledger = {e["attempt"]: e for e in h.ledger() if e["type"] == "reserve"}
        claude = [c for c in h.calls() if c["bin"] == "claude"]
        self.assertTrue(claude)
        for call in claude:
            self.check_claude_argv(call["argv"])
            self.assertEqual(call["env"]["CLAUDE_CODE_DISABLE_CLAUDE_MDS"], "1")
            self.assertEqual(call["env"]["CLAUDE_CODE_DISABLE_AUTO_MEMORY"], "1")
            cwd = Path(call["cwd"]).resolve()
            self.assertFalse(cwd.is_relative_to(REPOSITORY_ROOT) or cwd.is_relative_to(h.root.resolve()))
            self.assertEqual(os.listdir(cwd), [])  # a fresh empty dir per dispatch, no project files
            route = ledger[call["attempt"]]["route"]
            self.assertEqual(call["argv"][call["argv"].index("--model") + 1], route["model_id"])
            self.assertEqual(call["argv"][call["argv"].index("--effort") + 1], route["effort"])
            prompt = (h.root / "native" / call["attempt"] / "prompt.txt").read_bytes()
            self.assertEqual(t1.sha256_bytes(prompt), ledger[call["attempt"]]["prompt_sha256"])  # verbatim

    # Claim: the installed Claude CLI offers every isolation option used (offline --help and the binary's own
    # env switch names); a missing option would make the route unverifiable. Limit: skipped without claude.
    @unittest.skipUnless(shutil.which("claude"), "installed claude CLI not present")
    def test_installed_claude_isolation_options(self) -> None:
        usage = subprocess.run(["claude", "--help"], capture_output=True, text=True, timeout=60, check=False)
        for flag in ("--system-prompt", "--setting-sources", "--disable-slash-commands", "--tools",
                     "--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(flag, usage.stdout)
        data = Path(os.path.realpath(shutil.which("claude"))).read_bytes()
        for key in t1.CLAUDE_ENV:
            self.assertIn(key.encode(), data)

if __name__ == "__main__":
    unittest.main()
