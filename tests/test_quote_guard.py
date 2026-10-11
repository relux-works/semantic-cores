from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import run_counterpart_batches, run_judge_slices
from tools.quote_guard import MAX_QUOTE_REASKS, attempt_path, guard_record_path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SOURCE = "The replay processed 3,600 frames in 800 milliseconds."
OUTPUT = "Replay handled 3,600 frames within \u201c800 ms\u201d."
FAKE_CODEX = (
    "#!/usr/bin/env python3\n"
    "import json, sys\n"
    "from pathlib import Path\n"
    "here = Path(sys.argv[0]).resolve().parent\n"
    "args = sys.argv[1:]\n"
    "output = Path(args[args.index('--output-last-message') + 1])\n"
    "calls = here / 'calls.txt'\n"
    "n = len(calls.read_text().splitlines()) if calls.exists() else 0\n"
    "calls.write_text((calls.read_text() if calls.exists() else '') + output.name + '\\n')\n"
    "(here / f'prompt-{n + 1}.txt').write_text(sys.stdin.read(), encoding='utf-8')\n"
    "responses = json.loads((here / 'responses.json').read_text(encoding='utf-8'))\n"
    "output.write_text(json.dumps(responses[min(n, len(responses) - 1)]), encoding='utf-8')\n"
)


def judgment(output_quote: str, status: str = "preserved", source_quote: str = SOURCE) -> dict[str, object]:
    return {
        "document": None,
        "instances": {
            "run-1-alpha": {
                "anchors": [
                    {
                        "id": "throughput-evidence",
                        "status": status,
                        "source_quote": source_quote,
                        "output_quote": output_quote,
                        "output_evidence": "quoted",
                        "rationale": "same meaning",
                    }
                ]
            }
        },
    }


class Harness:
    def __init__(self, root: Path, responses: list[object], marker: str = "PRIVATE JUDGE INPUT:\n") -> None:
        self.root = root
        self.fake = root / "fake-codex"
        self.fake.write_text(FAKE_CODEX, encoding="utf-8")
        self.fake.chmod(0o755)
        (root / "responses.json").write_text(json.dumps(responses), encoding="utf-8")
        self.prompt_text = "judge this\n\n" + marker + json.dumps(
            {"source_document": SOURCE, "editor_output": OUTPUT}, ensure_ascii=False, indent=2
        )

    def judge_job(self) -> run_judge_slices.JudgeJob:
        prompt_dir = self.root / "final-series" / "judge-prompts"
        prompt_dir.mkdir(parents=True, exist_ok=True)
        (prompt_dir / "document-run-1-item-001.txt").write_text(self.prompt_text, encoding="utf-8")
        return run_judge_slices.collect_jobs(self.root, ("run-1",), "document", document_suffixes=("item-001",))[0]

    def counterpart_job(self) -> run_counterpart_batches.CounterpartJob:
        prompt_dir = self.root / "counterpart-prompts"
        prompt_dir.mkdir(parents=True, exist_ok=True)
        (prompt_dir / "run-run-1-batch-001.txt").write_text(self.prompt_text, encoding="utf-8")
        return run_counterpart_batches.collect_jobs(self.root, ("run-1",), {"run-1": ("001",)})[0]

    def calls(self) -> int:
        path = self.root / "calls.txt"
        return len(path.read_text().splitlines()) if path.exists() else 0

    def prompt(self, number: int) -> str:
        return (self.root / f"prompt-{number}.txt").read_text(encoding="utf-8")


def launch_judge(harness: Harness, **kwargs: object) -> tuple[run_judge_slices.JudgeJob, dict[str, object]]:
    job = harness.judge_job()
    return job, run_judge_slices._launch(job, executable=str(harness.fake), model="m", timeout=10, **kwargs)


class QuoteGuardControlTests(unittest.TestCase):
    # Claim: a quote that is a literal substring of editor_output (typographic
    # quotes included) is accepted on the first call with no re-ask.
    def test_valid_quote_is_not_reasked(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            harness = Harness(Path(directory), [judgment("3,600 frames within \u201c800 ms\u201d")])
            job, result = launch_judge(harness)
            self.assertEqual(harness.calls(), 1)
            self.assertEqual(result["quote_guard"], {"status": "clean", "reasks": 0, "promoted_attempt": 1})
            self.assertEqual(job.output.read_bytes(), attempt_path(job.output, 1).read_bytes())

    # Claim: a planted fabricated output_quote (reconstructed from the source
    # wording) is detected, the same slice is re-asked for the same judgment,
    # attempt 1 is preserved, and the clean re-ask is promoted.
    def test_planted_fabricated_quote_is_caught_and_reasked(self) -> None:
        fabricated = "The replay processed 3,600 frames in 800 ms."
        with tempfile.TemporaryDirectory() as directory:
            harness = Harness(Path(directory), [judgment(fabricated), judgment("Replay handled 3,600 frames")])
            job, result = launch_judge(harness)
            self.assertEqual(harness.calls(), 2)
            self.assertEqual(result["quote_guard"]["status"], "clean-after-reask")
            self.assertEqual(result["quote_guard"]["promoted_attempt"], 2)
            reask = harness.prompt(2)
            self.assertTrue(reask.startswith(harness.prompt_text))
            self.assertIn("Return the SAME judgment", reask)
            self.assertIn(json.dumps(fabricated), reask)
            self.assertIn(fabricated, attempt_path(job.output, 1).read_text(encoding="utf-8"))
            self.assertEqual(job.output.read_bytes(), attempt_path(job.output, 2).read_bytes())
            record = json.loads(guard_record_path(job.output).read_text(encoding="utf-8"))
            self.assertEqual(record["attempts"][0]["quote_mismatches"][0]["path"], "$.instances.run-1-alpha.anchors[0].output_quote")

    # Claim: straight quotes in place of the editor's typographic quotes are a
    # mismatch; the guard does not normalize punctuation.
    def test_typographic_quote_substitution_is_a_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            harness = Harness(Path(directory), [judgment('within "800 ms"')], )
            _, result = launch_judge(harness, max_reasks=0)
            self.assertEqual(result["quote_guard"]["status"], "exhausted")

    # Claim: a fabricated source_quote is checked against source_document, on
    # the counterpart launcher as well as the judge launcher.
    def test_fabricated_source_quote_is_caught_by_counterpart_launcher(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            bad = judgment("Replay handled 3,600 frames", source_quote="The replay handled 3,600 frames.")
            harness = Harness(Path(directory), [bad, judgment("Replay handled 3,600 frames")], marker="PRIVATE COUNTERPART INPUT:\n")
            job = harness.counterpart_job()
            result = run_counterpart_batches._launch(job, executable=str(harness.fake), model="m", timeout=10)
            self.assertEqual(harness.calls(), 2)
            self.assertEqual(result["quote_guard"]["status"], "clean-after-reask")

    # Claim: a mismatch surviving MAX_QUOTE_REASKS re-asks stops at exactly
    # 1 + MAX_QUOTE_REASKS calls and leaves attempt 1, byte for byte, as the
    # merge input, so the merge validators refuse it exactly as without the guard.
    def test_mismatch_surviving_bound_fails_closed_unrewritten(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            harness = Harness(Path(directory), [judgment("invented quote")])
            job, result = launch_judge(harness)
            self.assertEqual(harness.calls(), 1 + MAX_QUOTE_REASKS)
            self.assertEqual(result["quote_guard"]["status"], "exhausted")
            self.assertEqual(result["quote_guard"]["promoted_attempt"], 1)
            self.assertEqual(job.output.read_bytes(), attempt_path(job.output, 1).read_bytes())
            self.assertIn("invented quote", job.output.read_text(encoding="utf-8"))
            for number in range(1, MAX_QUOTE_REASKS + 2):
                self.assertTrue(attempt_path(job.output, number).is_file())

    # Claim: a re-ask that fixes the quote but moves the verdict is a
    # divergence: flagged, both attempts kept, and the passing attempt is NOT promoted.
    def test_verdict_moving_on_reask_is_divergent_not_promoted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            harness = Harness(Path(directory), [judgment("invented quote"), judgment("Replay handled 3,600 frames", status="lost")])
            job, result = launch_judge(harness)
            self.assertEqual(result["quote_guard"]["status"], "divergent")
            self.assertEqual(result["quote_guard"]["promoted_attempt"], 1)
            self.assertIn("invented quote", job.output.read_text(encoding="utf-8"))
            record = json.loads(guard_record_path(job.output).read_text(encoding="utf-8"))
            self.assertTrue(record["attempts"][1]["divergent_from_attempt_1"])

    # Claim (rev-1 regression, repeat class "masking hides presence"): a re-ask
    # that replaces the fabricated quote with null and ABSENT: evidence changes
    # the finding from present to absent; it is divergent and attempt 1 stays promoted.
    def test_null_quote_flip_on_reask_is_divergent_not_promoted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            second = judgment("invented quote")
            anchor = second["instances"]["run-1-alpha"]["anchors"][0]  # type: ignore[index]
            anchor["output_quote"] = None
            anchor["output_evidence"] = "ABSENT: no counterpart"
            harness = Harness(Path(directory), [judgment("invented quote"), second])
            job, result = launch_judge(harness)
            self.assertEqual(result["quote_guard"]["status"], "divergent")
            self.assertEqual(result["quote_guard"]["promoted_attempt"], 1)
            self.assertEqual(job.output.read_bytes(), attempt_path(job.output, 1).read_bytes())

    # Claim: other routes that drop or weaken the finding without touching
    # status are divergent too: evidence turned into an ABSENT: record with a
    # valid quote kept, an empty-string quote (a substring of every text), a
    # quote key removed, and the anchor entry removed.  Limit: a change of
    # meaning inside substantive prose wording is not detected (stated bound).
    def test_other_finding_drops_on_reask_are_divergent(self) -> None:
        valid = "Replay handled 3,600 frames"

        def absent_evidence(anchor: dict) -> None:
            anchor["output_quote"] = valid
            anchor["output_evidence"] = "ABSENT: not found"

        def empty_quote(anchor: dict) -> None:
            anchor["output_quote"] = ""

        def removed_key(anchor: dict) -> None:
            del anchor["output_quote"]

        routes = {"absent-evidence": absent_evidence, "empty-quote": empty_quote, "removed-key": removed_key}
        for name, mutate in routes.items():
            with self.subTest(route=name), tempfile.TemporaryDirectory() as directory:
                second = judgment("invented quote")
                mutate(second["instances"]["run-1-alpha"]["anchors"][0])  # type: ignore[index]
                harness = Harness(Path(directory), [judgment("invented quote"), second])
                _, result = launch_judge(harness)
                self.assertEqual(result["quote_guard"]["status"], "divergent", name)
                self.assertEqual(result["quote_guard"]["promoted_attempt"], 1, name)
        with tempfile.TemporaryDirectory() as directory:
            second = judgment(valid)
            second["instances"]["run-1-alpha"]["anchors"] = []  # type: ignore[index]
            harness = Harness(Path(directory), [judgment("invented quote"), second])
            _, result = launch_judge(harness)
            self.assertEqual(result["quote_guard"]["status"], "divergent")

    # Claim (positive control for the masking rule): a re-ask that changes only
    # quote, evidence and rationale WORDING while the finding stands is not
    # divergent and is promoted.
    def test_wording_only_reask_is_promoted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            second = judgment("Replay handled 3,600 frames")
            anchor = second["instances"]["run-1-alpha"]["anchors"][0]  # type: ignore[index]
            anchor["output_evidence"] = "copied verbatim from the output"
            anchor["rationale"] = "meaning kept"
            harness = Harness(Path(directory), [judgment("invented quote"), second])
            job, result = launch_judge(harness)
            self.assertEqual(result["quote_guard"]["status"], "clean-after-reask")
            self.assertEqual(result["quote_guard"]["promoted_attempt"], 2)
            self.assertEqual(job.output.read_bytes(), attempt_path(job.output, 2).read_bytes())

    # Claim: the production CLI exits non-zero for exhausted and divergent
    # slices even though every model call itself exited 0.
    def test_cli_fails_closed_on_exhausted_guard(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            harness = Harness(Path(directory), [judgment("invented quote")])
            harness.judge_job()
            result = subprocess.run(
                [sys.executable, str(REPOSITORY_ROOT / "tools" / "run_judge_slices.py"), "--root", directory,
                 "--runs", "run-1", "--kind", "document", "--document-suffix", "item-001",
                 "--executable", str(harness.fake)],
                cwd=REPOSITORY_ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)[0]["quote_guard"]["status"], "exhausted")

    # Claim: the CLI refuses a re-ask bound above MAX_QUOTE_REASKS.
    def test_cli_refuses_reask_bound_above_maximum(self) -> None:
        result = subprocess.run(
            [sys.executable, str(REPOSITORY_ROOT / "tools" / "run_counterpart_batches.py"), "--root", ".",
             "--runs", "r", "--batch-plan", "r=001", "--max-quote-reasks", str(MAX_QUOTE_REASKS + 1), "--plan-only"],
            cwd=REPOSITORY_ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 2)

    # Claim: a prompt without parsable private input is reported unchecked
    # after one call, never as clean.
    def test_prompt_without_private_input_is_unchecked_not_clean(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            harness = Harness(Path(directory), [judgment("invented quote")])
            harness.prompt_text = "complete judge prompt"
            _, result = launch_judge(harness)
            self.assertEqual(harness.calls(), 1)
            self.assertEqual(result["quote_guard"]["status"], "unchecked")

    # Claim: prior attempts are never overwritten by a relaunch.
    def test_existing_attempt_is_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            harness = Harness(Path(directory), [judgment("invented quote")])
            job = harness.judge_job()
            attempt_path(job.output, 2).parent.mkdir(parents=True, exist_ok=True)
            attempt_path(job.output, 2).write_text("kept", encoding="utf-8")
            with self.assertRaises(run_judge_slices.LaunchPlanError):
                run_judge_slices._launch(job, executable=str(harness.fake), model="m", timeout=10)
            self.assertEqual(harness.calls(), 0)


class LedgerIdClauseTests(unittest.TestCase):
    # Claim: the judge guidance forbids fact_inventory entry ids as
    # numeric_owners.ledger_id and names anchor/useful_content ids as the only targets.
    def test_judge_guidance_names_valid_ledger_id_targets(self) -> None:
        from tools.evaluate_mutations import JUDGE_PRESERVATION_GUIDANCE

        self.assertIn("numeric_owners.ledger_id is never a fact_inventory entry id", JUDGE_PRESERVATION_GUIDANCE)
        self.assertIn("exactly an anchor id or useful_content id", JUDGE_PRESERVATION_GUIDANCE)


# Narrowing mutants: each keeps the guard present but admits exactly one member
# of the class it must reject; the named behavioral test must fail.
MUTANTS = (
    ("source-quote-unchecked", 'QUOTE_TARGETS = {"output_quote": "editor_output", "source_quote": "source_document"}',
     'QUOTE_TARGETS = {"output_quote": "editor_output"}', "test_fabricated_source_quote_is_caught_by_counterpart_launcher"),
    ("status-masked-in-projection", '"output_evidence", "rationale"})', '"output_evidence", "rationale", "status"})',
     "test_verdict_moving_on_reask_is_divergent_not_promoted"),
    ("exhaustion-check-widened", "if number == max_reasks + 1:", "if number == max_reasks + 2:",
     "test_mismatch_surviving_bound_fails_closed_unrewritten"),
    # Preserves the searched-for "in texts[target]" token but normalizes quotes.
    ("typographic-normalized", "child not in texts[target]",
     'child.replace(\'"\', "\\u201c") not in texts[target].replace("\\u201d", "\\u201c")',
     "test_typographic_quote_substitution_is_a_mismatch"),
    ("promote-last-on-exhaustion", '            status = "exhausted"\n', '            status = "exhausted"\n            promoted = number\n',
     "test_mismatch_surviving_bound_fails_closed_unrewritten"),
    ("reask-always-accepted", '            status = "divergent"\n            break\n', '            status = "divergent"\n',
     "test_verdict_moving_on_reask_is_divergent_not_promoted"),
    # Re-masks presence only: every quote-bearing value collapses to one token.
    ("presence-remasked", '    if value is None:\n        return "null"\n', '    return "masked"\n',
     "test_null_quote_flip_on_reask_is_divergent_not_promoted"),
    ("absence-record-not-distinguished", '            return "absent-record"\n', '            return "text"\n',
     "test_other_finding_drops_on_reask_are_divergent"),
    ("empty-quote-not-distinguished", '            return "empty"\n', '            return "text"\n',
     "test_other_finding_drops_on_reask_are_divergent"),
    ("wording-compared", '        return "text"\n', '        return value\n',
     "test_wording_only_reask_is_promoted"),
    ("valid-quote-reasked", "        if not mismatches:\n", "        if not mismatches and number > 1:\n",
     "test_valid_quote_is_not_reasked"),
)


class QuoteGuardMutantTests(unittest.TestCase):
    # Claim: every narrowing mutant above is killed by its named test when the
    # behavioral suite runs against the mutated production module.
    def test_narrowing_mutants_are_killed(self) -> None:
        original = (REPOSITORY_ROOT / "tools" / "quote_guard.py").read_text(encoding="utf-8")
        for name, before, after, killer in MUTANTS:
            with self.subTest(mutant=name), tempfile.TemporaryDirectory() as directory:
                self.assertEqual(original.count(before), 1, name)
                copy = Path(directory) / "repo"
                shutil.copytree(REPOSITORY_ROOT / "tools", copy / "tools", ignore=shutil.ignore_patterns("__pycache__"))
                shutil.copytree(REPOSITORY_ROOT / "tests", copy / "tests", ignore=shutil.ignore_patterns("__pycache__"))
                (copy / "tools" / "quote_guard.py").write_text(original.replace(before, after), encoding="utf-8")
                environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
                result = subprocess.run(
                    [sys.executable, "-m", "unittest", "-v", "tests.test_quote_guard.QuoteGuardControlTests"],
                    cwd=copy, capture_output=True, text=True, check=False, env=environment,
                )
                self.assertNotEqual(result.returncode, 0, f"{name} survived")
                failed = [line for line in result.stderr.splitlines() if line.startswith(("FAIL:", "ERROR:"))]
                self.assertTrue(any(killer in line for line in failed), f"{name}: {failed}")


if __name__ == "__main__":
    unittest.main()
