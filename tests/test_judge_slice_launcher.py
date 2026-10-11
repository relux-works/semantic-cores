from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.run_judge_slices import LaunchPlanError, _launch, collect_jobs


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = REPOSITORY_ROOT / "tools" / "run_judge_slices.py"


def write_prompt(root: Path, name: str, text: str = "complete judge prompt") -> None:
    prompt_dir = root / "final-series" / "judge-prompts"
    prompt_dir.mkdir(parents=True, exist_ok=True)
    (prompt_dir / name).write_text(text, encoding="utf-8")


class JudgeSliceLaunchGateTests(unittest.TestCase):
    def test_builder_paths_are_enumerated_and_plan_is_complete(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_prompt(root, "instances-run-1-a.txt")
            write_prompt(root, "instances-run-1-b.txt")

            jobs = collect_jobs(root, ("run-1",), "instances")

        self.assertEqual([job.label for job in jobs], ["instances-run-1-a", "instances-run-1-b"])

    def test_missing_or_misnamed_prompt_is_refused_by_production_cli(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_prompt(root, "instances-run-1-a.txt")
            write_prompt(root, "instances-a-run-1.txt")
            result = subprocess.run(
                [
                    sys.executable,
                    str(LAUNCHER),
                    "--root",
                    str(root),
                    "--runs",
                    "run-1",
                    "--kind",
                    "instances",
                    "--plan-only",
                ],
                cwd=REPOSITORY_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("JUDGE_LAUNCH_REFUSED", result.stderr)
        self.assertIn("instances-run-1-b.txt", result.stderr)

    def test_prompt_set_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_prompt(root, "instances-run-1-a.txt")
            write_prompt(root, "instances-run-1-b.txt")
            write_prompt(root, "instances-run-1-c.txt")
            production = subprocess.run(
                [
                    sys.executable,
                    str(LAUNCHER),
                    "--root",
                    str(root),
                    "--runs",
                    "run-1",
                    "--kind",
                    "instances",
                    "--plan-only",
                ],
                cwd=REPOSITORY_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(production.returncode, 0, production.stdout + production.stderr)
            mutant = root / "run_judge_slices_mutant.py"
            source = LAUNCHER.read_text(encoding="utf-8")
            original = "if tuple(path.name for path in actual) != tuple(path.name for path in expected):"
            narrowed = "if False and tuple(path.name for path in actual) != tuple(path.name for path in expected):"
            self.assertIn(original, source)
            mutant.write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    str(mutant),
                    "--root",
                    str(root),
                    "--runs",
                    "run-1",
                    "--kind",
                    "instances",
                    "--plan-only",
                ],
                cwd=REPOSITORY_ROOT,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )

        # The narrowed mutant admits the extra class. This is the expected
        # failure mode of the production negative control, so the mutant is
        # demonstrably killed by the asserted contract above.
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_explicit_small_batch_suffix_plan_is_exactly_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            for suffix in ("001", "002", "003"):
                write_prompt(root, f"instances-run-1-{suffix}.txt")

            jobs = collect_jobs(root, ("run-1",), "instances", ("001", "002", "003"))

        self.assertEqual(
            [job.label for job in jobs],
            ["instances-run-1-001", "instances-run-1-002", "instances-run-1-003"],
        )

    def test_explicit_batch_plan_rejects_an_extra_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            for suffix in ("001", "002", "003", "004"):
                write_prompt(root, f"instances-run-1-{suffix}.txt")

            with self.assertRaisesRegex(LaunchPlanError, "must be exactly"):
                collect_jobs(root, ("run-1",), "instances", ("001", "002", "003"))

    def test_explicit_document_batch_suffix_plan_is_exactly_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_prompt(root, "document-run-1-controls.txt")
            write_prompt(root, "document-run-1-item-001.txt")
            write_prompt(root, "document-run-1-item-002.txt")

            jobs = collect_jobs(root, ("run-1",), "document", document_suffixes=("controls", "item-001", "item-002"))

        self.assertEqual(
            [job.label for job in jobs],
            ["document-run-1-controls", "document-run-1-item-001", "document-run-1-item-002"],
        )

    def test_launch_passes_strict_schema_to_codex(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_prompt(root, "document-run-1-controls.txt")
            job = collect_jobs(root, ("run-1",), "document", document_suffixes=("controls",))[0]
            fake = root / "fake-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, sys\n"
                "from pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "schema = args[args.index('--output-schema') + 1]\n"
                "assert Path(schema).is_file()\n"
                "output = args[args.index('--output-last-message') + 1]\n"
                "Path(output).write_text(json.dumps({'schema': schema}), encoding='utf-8')\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)

            result = _launch(job, executable=str(fake), model="test-model", timeout=5)

            self.assertEqual(result["exit_code"], 0)
            self.assertTrue(job.schema.is_file())
            self.assertEqual(json.loads(job.output.read_text(encoding="utf-8"))["schema"], str(job.schema))

    def test_instance_slice_materializes_exact_declared_object_keys(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_prompt(
                root,
                "instances-run-1-001.txt",
                'PRIVATE JUDGE INPUT: {"instance_ids": ["run-1-alpha", "run-1-beta"]}',
            )

            job = collect_jobs(root, ("run-1",), "instances", ("001",))[0]
            schema = json.loads(job.schema.read_text(encoding="utf-8"))

        instances = schema["properties"]["instances"]
        self.assertEqual(instances["required"], ["run-1-alpha", "run-1-beta"])
        self.assertEqual(set(instances["properties"]), {"run-1-alpha", "run-1-beta"})
        self.assertNotEqual(job.schema, Path(__file__).resolve().parents[1] / "tools" / "schemas" / "judge-instance.schema.json")


if __name__ == "__main__":
    unittest.main()
