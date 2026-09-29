from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.run_counterpart_batches import LaunchPlanError, _launch, collect_jobs


def write_prompt(root: Path, name: str, text: str = "complete counterpart prompt") -> None:
    prompt_dir = root / "counterpart-prompts"
    prompt_dir.mkdir(parents=True, exist_ok=True)
    (prompt_dir / name).write_text(text, encoding="utf-8")


class CounterpartBatchLaunchGateTests(unittest.TestCase):
    def test_exact_fact_batch_plan_is_enumerated(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_prompt(root, "run-69-batch-001.txt")
            write_prompt(root, "run-69-batch-002.txt")

            jobs = collect_jobs(root, ("69",), {"69": ("001", "002")})

        self.assertEqual([job.label for job in jobs], ["run-69-batch-001", "run-69-batch-002"])

    def test_missing_or_extra_fact_batch_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_prompt(root, "run-69-batch-001.txt")
            write_prompt(root, "run-69-batch-003.txt")

            with self.assertRaisesRegex(LaunchPlanError, "must be exactly"):
                collect_jobs(root, ("69",), {"69": ("001", "002")})

    def test_launch_passes_strict_schema_to_codex(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_prompt(root, "run-69-batch-001.txt")
            job = collect_jobs(root, ("69",), {"69": ("001",)})[0]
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
            self.assertEqual(json.loads(job.output.read_text(encoding="utf-8"))["schema"], str(job.schema))


if __name__ == "__main__":
    unittest.main()
