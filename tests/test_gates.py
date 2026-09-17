from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPOSITORY_ROOT / "tools"
FIXTURE_ROOT = REPOSITORY_ROOT / "tests" / "fixtures"
VALID_CORE = FIXTURE_ROOT / "cores" / "developer-writer"
VALID_CASES = VALID_CORE / "cases"
VALID_MANIFEST_ROOT = FIXTURE_ROOT / "manifest-corpus"


def run_tool(tool: str, *arguments: object) -> subprocess.CompletedProcess[str]:
    """Drive a tool through its production CLI entry point."""

    return subprocess.run(
        [sys.executable, str(TOOLS_DIR / tool), *(str(argument) for argument in arguments)],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class RuntimePlaneGateTests(unittest.TestCase):
    # Positive control: the production gate accepts plain runtime instructions.
    def test_valid_core_passes_production_gate(self) -> None:
        result = run_tool("gate_runtime_plane.py", VALID_CORE / "CORE.md")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK: runtime plane clean", result.stdout)

    # Negative control: a stable ID must not cross the runtime/eval boundary.
    def test_contract_id_in_core_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "CORE.md"
            core.write_text(
                (VALID_CORE / "CORE.md").read_text(encoding="utf-8") + "\nCAV-SEM-02\n",
                encoding="utf-8",
            )
            result = run_tool("gate_runtime_plane.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CONTRACT_ID_LEAK", result.stderr)
        self.assertIn("CAV-SEM-02", result.stderr)

    # Negative control: eval metadata is forbidden even when no ID is present.
    def test_eval_metadata_in_core_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "CORE.md"
            core.write_text("Write the article.\nTaxonomy: eval-only\n", encoding="utf-8")
            result = run_tool("gate_runtime_plane.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("EVAL_METADATA_LEAK", result.stderr)


class ResolverTests(unittest.TestCase):
    # Positive control: IDs are added only to the generated report.
    def test_valid_core_resolves_and_reports_coverage(self) -> None:
        result = run_tool("resolver.py", VALID_CORE)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["cases"][0]["taxonomy"], ["preserve-technical-content"])
        self.assertEqual(report["cases"][0]["contract_ids"], ["DEV-WRITER-01"])
        self.assertEqual(report["coverage"]["covered_contract_ids"], ["DEV-WRITER-01"])
        self.assertEqual(report["coverage"]["uncovered_contract_ids"], ["DEV-WRITER-02"])
        self.assertEqual(report["coverage"]["ratio"], "1/2")

    # Negative control: an unknown readable key cannot produce partial coverage.
    def test_unknown_key_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            case_path = core / "cases" / "example.json"
            case = json.loads(case_path.read_text(encoding="utf-8"))
            case["taxonomy"] = ["does-not-exist"]
            write_json(case_path, case)
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("UNKNOWN_KEY", result.stderr)
        self.assertNotIn("covered_contract_ids", result.stdout)

    # Negative control: duplicate readable keys make the join ambiguous.
    def test_duplicate_taxonomy_key_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            taxonomy_path = core / "taxonomy.json"
            taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
            taxonomy.append(
                {
                    "id": "DEV-WRITER-03",
                    "key": taxonomy[0]["key"],
                    "description": "An intentionally duplicated key.",
                }
            )
            write_json(taxonomy_path, taxonomy)
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DUPLICATE_TAXONOMY_KEY", result.stderr)

    # Negative control: duplicate stable IDs make report identity ambiguous.
    def test_duplicate_contract_id_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            taxonomy_path = core / "taxonomy.json"
            taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
            taxonomy.append(
                {
                    "id": taxonomy[0]["id"],
                    "key": "new-readable-key",
                    "description": "An intentionally duplicated ID.",
                }
            )
            write_json(taxonomy_path, taxonomy)
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DUPLICATE_CONTRACT_ID", result.stderr)

    # Negative control: malformed cases stop resolution before coverage output.
    def test_malformed_case_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            case_path = core / "cases" / "example.json"
            case = json.loads(case_path.read_text(encoding="utf-8"))
            del case["prompt"]
            write_json(case_path, case)
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MALFORMED_CASE", result.stderr)

    # Negative control: source cases cannot smuggle a stable ID in another field.
    def test_contract_id_in_case_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            case_path = core / "cases" / "example.json"
            case = json.loads(case_path.read_text(encoding="utf-8"))
            case["expected"]["note"] = "CAV-SEM-02"
            write_json(case_path, case)
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CONTRACT_ID_IN_CASE", result.stderr)


class CaseValidatorTests(unittest.TestCase):
    # Positive control: the validator accepts the documented case shape.
    def test_valid_cases_pass_production_validator(self) -> None:
        result = run_tool("validate_cases.py", VALID_CASES)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK: validated 1 case files", result.stdout)

    # Negative control: required fields cannot be omitted.
    def test_missing_required_field_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            cases = Path(temporary_directory) / "cases"
            cases.mkdir()
            write_json(
                cases / "missing-prompt.json",
                {"id": "case-1", "taxonomy": ["preserve-technical-content"]},
            )
            result = run_tool("validate_cases.py", cases)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MALFORMED_CASE", result.stderr)

    # Negative control: even a nested value cannot carry a contract ID.
    def test_contract_id_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            cases = Path(temporary_directory) / "cases"
            cases.mkdir()
            write_json(
                cases / "leak.json",
                {
                    "id": "case-1",
                    "taxonomy": ["preserve-technical-content"],
                    "prompt": "Write this.",
                    "expected": {"contract_ids": ["CAV-SEM-02"]},
                },
            )
            result = run_tool("validate_cases.py", cases)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CONTRACT_ID_IN_CASE", result.stderr)


class FixtureVerifierTests(unittest.TestCase):
    # Positive control: the synthetic manifest and all declared bytes verify offline.
    def test_valid_manifest_passes_production_verifier(self) -> None:
        result = run_tool("verify_fixtures.py", VALID_MANIFEST_ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK: verified 2 fixtures", result.stdout)
        self.assertIn("pinned commit", result.stdout)

    # Negative control: a same-size content change must hit the hash refusal.
    def test_same_size_tamper_fails_with_named_hash_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            fixture_root = Path(temporary_directory) / "manifest-corpus"
            shutil.copytree(VALID_MANIFEST_ROOT, fixture_root)
            target = fixture_root / "en" / "example.md"
            data = bytearray(target.read_bytes())
            data[0] ^= 1
            target.write_bytes(data)
            result = run_tool("verify_fixtures.py", fixture_root)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA256_MISMATCH", result.stderr)

    # Negative control: inventory completeness is fail-closed.
    def test_unmanifested_file_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            fixture_root = Path(temporary_directory) / "manifest-corpus"
            shutil.copytree(VALID_MANIFEST_ROOT, fixture_root)
            (fixture_root / "en" / "extra.md").write_text("not declared\n", encoding="utf-8")
            result = run_tool("verify_fixtures.py", fixture_root)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("UNMANIFESTED_FILE", result.stderr)

    # Negative control: the offline verifier still attests to a real pinned commit shape.
    def test_invalid_pinned_commit_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            fixture_root = Path(temporary_directory) / "manifest-corpus"
            shutil.copytree(VALID_MANIFEST_ROOT, fixture_root)
            manifest_path = fixture_root / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["pinned_commit"] = "not-a-commit"
            write_json(manifest_path, manifest)
            result = run_tool("verify_fixtures.py", fixture_root)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PINNED_COMMIT_INVALID", result.stderr)

    # Negative control: malformed top-level JSON must not leak a traceback.
    def test_manifest_shape_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            fixture_root = Path(temporary_directory) / "manifest-corpus"
            shutil.copytree(VALID_MANIFEST_ROOT, fixture_root)
            (fixture_root / "manifest.json").write_text("[]\n", encoding="utf-8")
            result = run_tool("verify_fixtures.py", fixture_root)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MANIFEST_INVALID", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
