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

from tools.gate_runtime_plane import EVAL_METADATA_PATTERNS

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPOSITORY_ROOT / "tools"
FIXTURE_ROOT = REPOSITORY_ROOT / "tests" / "fixtures"
VALID_CORE = FIXTURE_ROOT / "cores" / "developer-writer"
VALID_CASES = VALID_CORE / "cases"
VALID_MANIFEST_ROOT = FIXTURE_ROOT / "manifest-corpus"
PRODUCTION_CORE = REPOSITORY_ROOT / "cores" / "developer-writer"
PRODUCTION_CASES = PRODUCTION_CORE / "cases"
MUTATED_SUITE_TEST_COUNT = 38

EVAL_METADATA_SAMPLES = {
    "taxonomy": "Taxonomy: eval-only",
    "contract metadata": "Contract IDs: internal",
    "coverage metadata": "Coverage matrix: internal",
    "eval metadata": "Eval plane: internal",
    "case taxonomy mapping": "Cases-to-invariants: internal",
    "citation matrix": "Citation matrix: internal",
    "scoring instructions": "Scoring instructions: internal",
    "evaluation criteria": "Evaluation criteria: internal",
}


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


def run_mutated_suite(
    tool_name: str, needle: str, replacement: str
) -> subprocess.CompletedProcess[str]:
    """Run the behavioral suite against one temporary, narrowed gate mutant."""

    with tempfile.TemporaryDirectory() as temporary_directory:
        mutant_root = Path(temporary_directory)
        for directory in ("cores", "tests", "tools"):
            shutil.copytree(REPOSITORY_ROOT / directory, mutant_root / directory)

        tool_path = mutant_root / "tools" / tool_name
        source = tool_path.read_text(encoding="utf-8")
        if needle not in source:
            raise AssertionError(f"mutation needle not found in {tool_path}")
        tool_path.write_text(source.replace(needle, replacement, 1), encoding="utf-8")

        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "unittest",
                "tests.test_gates.RuntimePlaneGateTests",
                "tests.test_gates.ResolverTests",
                "tests.test_gates.CaseValidatorTests",
                "tests.test_gates.FixtureVerifierTests",
            ],
            cwd=mutant_root,
            capture_output=True,
            text=True,
            check=False,
            env=environment,
        )


class RuntimePlaneGateTests(unittest.TestCase):
    # Positive control: the production gate accepts plain runtime instructions.
    def test_valid_core_passes_production_gate(self) -> None:
        result = run_tool("gate_runtime_plane.py", VALID_CORE / "CORE.md")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK: runtime plane clean", result.stdout)

    # Positive control: the actual runtime core is the artifact consumed by the gate.
    def test_production_core_passes_runtime_gate(self) -> None:
        result = run_tool("gate_runtime_plane.py", PRODUCTION_CORE / "CORE.md")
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
        labels = {label for label, _ in EVAL_METADATA_PATTERNS}
        self.assertEqual(labels, set(EVAL_METADATA_SAMPLES))

        for label, _ in EVAL_METADATA_PATTERNS:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as temporary_directory:
                    core = Path(temporary_directory) / "CORE.md"
                    core.write_text(
                        f"Write the article.\n{EVAL_METADATA_SAMPLES[label]}\n",
                        encoding="utf-8",
                    )
                    result = run_tool("gate_runtime_plane.py", core)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("EVAL_METADATA_LEAK", result.stderr)
                self.assertIn(f"marker {label!r}", result.stderr)

    # Negative controls: evaluation-only review artifacts must not enter the runtime core.
    def test_citation_matrix_in_core_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "CORE.md"
            core.write_text("Write the article.\nCitation matrix: internal\n", encoding="utf-8")
            result = run_tool("gate_runtime_plane.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("EVAL_METADATA_LEAK", result.stderr)

    def test_scoring_instructions_in_core_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "CORE.md"
            core.write_text("Write the article.\nScoring instructions: internal\n", encoding="utf-8")
            result = run_tool("gate_runtime_plane.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("EVAL_METADATA_LEAK", result.stderr)

    def test_evaluation_criteria_in_core_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "CORE.md"
            core.write_text("Write the article.\nEvaluation criteria: internal\n", encoding="utf-8")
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
        self.assertEqual(report["cases"][0]["label"], "positive")
        self.assertEqual(report["cases"][0]["contract_ids"], ["DEV-WRITER-01"])
        self.assertEqual(report["coverage"]["covered_contract_ids"], ["DEV-WRITER-01", "DEV-WRITER-02"])
        self.assertEqual(report["coverage"]["uncovered_contract_ids"], [])
        self.assertEqual(report["coverage"]["ratio"], "2/2")
        self.assertEqual(report["coverage"]["control_coverage_ratio"], "2/2")
        self.assertTrue(all(row["complete"] for row in report["coverage_matrix"]))

    # Positive control: the real developer-writer core has one complete row per runtime invariant.
    def test_production_core_resolves_complete_control_matrix(self) -> None:
        result = run_tool("resolver.py", PRODUCTION_CORE)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)

        runtime_text = (PRODUCTION_CORE / "CORE.md").read_text(encoding="utf-8")
        runtime_invariants = re.findall(r"^\s*\d+\.\s+\S", runtime_text, re.MULTILINE)
        taxonomy = json.loads((PRODUCTION_CORE / "taxonomy.json").read_text(encoding="utf-8"))
        self.assertEqual(report["runtime_invariant_count"], len(runtime_invariants))
        self.assertEqual(report["coverage"]["ratio"], f"{len(taxonomy)}/{len(runtime_invariants)}")
        self.assertEqual(
            report["coverage"]["control_coverage_ratio"],
            f"{len(taxonomy)}/{len(runtime_invariants)}",
        )
        self.assertEqual(
            report["coverage"]["complete_ratio"],
            f"{len(taxonomy)}/{len(runtime_invariants)}",
        )
        self.assertEqual(len(report["coverage_matrix"]), len(runtime_invariants))
        self.assertEqual(
            [row["key"] for row in report["coverage_matrix"]],
            [entry["key"] for entry in taxonomy],
        )
        self.assertEqual(
            [row["id"] for row in report["coverage_matrix"]],
            [entry["id"] for entry in taxonomy],
        )
        runtime_paragraphs = [
            paragraph.strip()
            for paragraph in runtime_text.split("\n\n")[1:]
            if paragraph.strip()
        ]
        runtime_descriptions = [
            re.sub(r"^\d+\.\s+", "", paragraph)
            for paragraph in runtime_paragraphs
        ]
        self.assertEqual(
            [entry["description"] for entry in taxonomy],
            runtime_descriptions,
        )
        expected_control_counts = {
            "scenario-first-progressive-example": 2,
            "baseline-improvement-edge-case": 2,
            "explicit-tradeoffs-and-boundaries": 2,
        }
        for row in report["coverage_matrix"]:
            expected_count = expected_control_counts.get(row["key"], 1)
            self.assertEqual(row["positive_count"], expected_count)
            self.assertEqual(row["negative_count"], expected_count)
            self.assertTrue(row["represented"])
            self.assertTrue(row["complete"])

    # Drift guard: the checked-in coverage report must be exactly resolver output.
    def test_checked_in_coverage_report_matches_resolver_output(self) -> None:
        result = run_tool("resolver.py", PRODUCTION_CORE)
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = (PRODUCTION_CORE / "reports" / "coverage.json").read_text(encoding="utf-8")
        self.assertEqual(result.stdout, expected)

    # Positive control: an optional title may be absent without dropping invariants.
    def test_titleless_production_core_resolves_all_invariants(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(PRODUCTION_CORE, core)
            core_path = core / "CORE.md"
            _, runtime_text = core_path.read_text(encoding="utf-8").split("\n\n", 1)
            core_path.write_text(runtime_text, encoding="utf-8")
            result = run_tool("resolver.py", core)

        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["runtime_invariant_count"], 8)

    # Negative control: a missing control cannot be silently reported as covered.
    def test_missing_control_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(PRODUCTION_CORE, core)
            (core / "cases" / "concrete-problem-opening-negative.json").unlink()
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("INCOMPLETE_CONTROL_COVERAGE", result.stderr)
        self.assertNotIn("coverage_matrix", result.stdout)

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

    # Negative control: a readable key cannot be replaced by a stable ID.
    def test_contract_id_used_as_taxonomy_key_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            taxonomy_path = core / "taxonomy.json"
            taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
            taxonomy[0]["key"] = "DEV-WRITER-99"
            write_json(taxonomy_path, taxonomy)
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TAXONOMY_KEY_INVALID", result.stderr)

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

    # Negative control: taxonomy cannot silently omit a runtime invariant.
    def test_taxonomy_runtime_count_mismatch_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(PRODUCTION_CORE, core)
            taxonomy_path = core / "taxonomy.json"
            taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
            taxonomy.pop()
            write_json(taxonomy_path, taxonomy)
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("INVARIANT_COUNT_MISMATCH", result.stderr)

    # Negative control: an extra taxonomy entry cannot be admitted as covered.
    def test_taxonomy_extra_entry_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(PRODUCTION_CORE, core)
            taxonomy_path = core / "taxonomy.json"
            taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
            taxonomy.append(
                {
                    "id": "DEV-WRITER-09",
                    "key": "extra-entry",
                    "description": "An extra invariant that must be refused.",
                }
            )
            write_json(taxonomy_path, taxonomy)
            write_json(
                core / "cases" / "extra-entry-positive.json",
                {
                    "id": "extra-entry-positive",
                    "label": "positive",
                    "taxonomy": ["extra-entry"],
                    "prompt": "Exercise the extra taxonomy entry.",
                    "expected": {"judgment": "satisfies"},
                },
            )
            write_json(
                core / "cases" / "extra-entry-negative.json",
                {
                    "id": "extra-entry-negative",
                    "label": "negative",
                    "taxonomy": ["extra-entry"],
                    "prompt": "Violate the extra taxonomy entry.",
                    "expected": {"judgment": "violates"},
                },
            )
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("INVARIANT_COUNT_MISMATCH", result.stderr)
        self.assertEqual(result.stdout, "")

    # Negative control: an empty taxonomy cannot silently produce an empty report.
    def test_empty_taxonomy_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(PRODUCTION_CORE, core)
            write_json(core / "taxonomy.json", [])
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TAXONOMY_INVALID", result.stderr)
        self.assertEqual(result.stdout, "")

    # Negative control: numbering gaps cannot be treated as a valid invariant list.
    def test_non_consecutive_numbering_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(PRODUCTION_CORE, core)
            core_path = core / "CORE.md"
            runtime_text = core_path.read_text(encoding="utf-8").replace("8. ", "9. ", 1)
            core_path.write_text(runtime_text, encoding="utf-8")
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CORE_INVARIANTS_INVALID", result.stderr)
        self.assertEqual(result.stdout, "")

    # Negative control: an unnumbered runtime rule cannot evade completeness accounting.
    def test_unnumbered_runtime_rule_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(PRODUCTION_CORE, core)
            core_path = core / "CORE.md"
            runtime_text = core_path.read_text(encoding="utf-8")
            runtime_text = runtime_text.replace(
                "8. Close on a concrete consequence —",
                "Add an unnumbered runtime rule that must also be covered.\n"
                "8. End with a concrete consequence:",
                1,
            )
            core_path.write_text(
                runtime_text,
                encoding="utf-8",
            )
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CORE_INVARIANTS_INVALID", result.stderr)

    # Negative control: a second numbered marker in the same paragraph cannot be hidden from coverage.
    def test_same_paragraph_runtime_marker_fails_with_named_error_and_no_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(PRODUCTION_CORE, core)
            core_path = core / "CORE.md"
            core_path.write_text(
                core_path.read_text(encoding="utf-8").rstrip()
                + "\n9. Hidden runtime rule appended without a blank line.\n",
                encoding="utf-8",
            )
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CORE_INVARIANTS_INVALID", result.stderr)
        self.assertEqual(result.stdout, "")

    # Negative control: both supported taxonomy containers are ambiguous, even if one is shadow data.
    def test_conflicting_taxonomy_containers_fail_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(PRODUCTION_CORE, core)
            taxonomy_path = core / "taxonomy.json"
            taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
            write_json(
                taxonomy_path,
                {
                    "contracts": taxonomy,
                    "taxonomy": [
                        {
                            "id": "DEV-WRITER-99",
                            "key": "shadow",
                            "description": "Conflicting shadow entry.",
                        }
                    ],
                },
            )
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TAXONOMY_AMBIGUOUS", result.stderr)
        self.assertNotIn("coverage_matrix", result.stdout)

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

    # Negative control: case IDs must remain unique across the directory.
    def test_duplicate_case_file_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            shutil.copyfile(
                core / "cases" / "example.json",
                core / "cases" / "duplicate-case-id.json",
            )
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DUPLICATE_CASE_ID", result.stderr)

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

    # Negative control: one case cannot repeat a readable taxonomy key.
    def test_duplicate_key_in_case_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            case_path = core / "cases" / "example.json"
            case = json.loads(case_path.read_text(encoding="utf-8"))
            case["taxonomy"].append(case["taxonomy"][0])
            write_json(case_path, case)
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MALFORMED_CASE", result.stderr)

    # Negative control: reserved contract-ID field names are rejected even without an ID value.
    def test_reserved_contract_id_field_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            case_path = core / "cases" / "example.json"
            case = json.loads(case_path.read_text(encoding="utf-8"))
            case["expected"]["contract_ids"] = ["placeholder"]
            write_json(case_path, case)
            result = run_tool("resolver.py", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CONTRACT_ID_IN_CASE", result.stderr)


class CaseValidatorTests(unittest.TestCase):
    # Positive control: the validator accepts the documented case shape.
    def test_valid_cases_pass_production_validator(self) -> None:
        result = run_tool("validate_cases.py", VALID_CASES)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK: validated 4 case files", result.stdout)

    # Positive control: every production case is explicitly labelled.
    def test_production_cases_pass_production_validator(self) -> None:
        result = run_tool("validate_cases.py", PRODUCTION_CASES)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK: validated 22 case files", result.stdout)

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
                    "label": "positive",
                    "taxonomy": ["preserve-technical-content"],
                    "prompt": "Write this.",
                    "expected": {"contract_ids": ["CAV-SEM-02"]},
                },
            )
            result = run_tool("validate_cases.py", cases)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CONTRACT_ID_IN_CASE", result.stderr)

    # Negative control: labels outside the two control classes are not accepted.
    def test_unknown_case_label_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            cases = Path(temporary_directory) / "cases"
            cases.mkdir()
            write_json(
                cases / "unreviewed.json",
                {
                    "id": "case-1",
                    "label": "unreviewed",
                    "taxonomy": ["preserve-technical-content"],
                    "prompt": "Write this.",
                },
            )
            result = run_tool("validate_cases.py", cases)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("INVALID_CASE_LABEL", result.stderr)


class NarrowingMutantTests(unittest.TestCase):
    """Ensure each changed refusal clause is protected by a behavioral test."""

    def assert_only_named_failure(
        self, result: subprocess.CompletedProcess[str], test_name: str
    ) -> None:
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertIn(f"Ran {MUTATED_SUITE_TEST_COUNT} tests", output)
        failed_names = set(re.findall(r"^(?:FAIL|ERROR): ([^ (]+)", output, re.MULTILINE))
        self.assertEqual(failed_names, {test_name}, output)

    # Narrowing mutant: the runtime gate checks only developer-writer IDs and admits another ID namespace.
    def test_runtime_id_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_runtime_plane.py",
            "for match in re.finditer(CONTRACT_ID_PATTERN, text):",
            'for match in re.finditer(r"\\bDEV-WRITER-[0-9]+\\b", text):',
        )
        self.assert_only_named_failure(
            result,
            "test_contract_id_in_core_fails_with_named_error",
        )

    # Token-preserving narrowing mutant: the taxonomy token remains in the regex but case-insensitive matching is removed.
    def test_runtime_metadata_negative_control_catches_token_preserving_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_runtime_plane.py",
            're.compile(r"\\btaxonomy(?:\\.json)?\\b", re.IGNORECASE)',
            're.compile(r"\\btaxonomy(?:\\.json)?\\b", 0)',
        )
        self.assert_only_named_failure(
            result,
            "test_eval_metadata_in_core_fails_with_named_error",
        )

    # Narrowing mutant: the runtime format check accepts a marker later in a paragraph.
    def test_unnumbered_runtime_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "resolver.py",
            "match = _RUNTIME_INVARIANT_RE.match(paragraph)",
            "match = _RUNTIME_INVARIANT_RE.search(paragraph)",
        )
        self.assert_only_named_failure(
            result,
            "test_unnumbered_runtime_rule_fails_with_named_error",
        )

    # Narrowing mutant: numbering equality is reduced to the non-empty check.
    def test_non_consecutive_numbering_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "resolver.py",
            "if not numbers or numbers != expected:",
            "if not numbers:",
        )
        self.assert_only_named_failure(
            result,
            "test_non_consecutive_numbering_fails_with_named_error",
        )

    # Narrowing mutant: the taxonomy count check admits extra taxonomy entries.
    def test_extra_taxonomy_entry_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "resolver.py",
            "if len(taxonomy) != runtime_invariant_count:",
            "if len(taxonomy) < runtime_invariant_count:",
        )
        self.assert_only_named_failure(
            result,
            "test_taxonomy_extra_entry_fails_with_named_error",
        )

    # Marker-preserving narrowing mutant: the parser admits exactly two numbered markers in one paragraph.
    def test_same_paragraph_runtime_marker_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "resolver.py",
            "if len(markers) != 1:",
            "if match is None or len(markers) > 2:",
        )
        self.assert_only_named_failure(
            result,
            "test_same_paragraph_runtime_marker_fails_with_named_error_and_no_coverage",
        )

    # Narrowing mutant: the taxonomy ambiguity refusal exempts the two supported container names.
    def test_conflicting_taxonomy_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "resolver.py",
            "if len(containers) > 1:",
            'if len(containers) > 1 and containers != ["contracts", "taxonomy"]:',
        )
        self.assert_only_named_failure(
            result,
            "test_conflicting_taxonomy_containers_fail_with_named_error",
        )

    # Narrowing mutant: one readable key is exempted from the complete-control refusal.
    def test_missing_control_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "resolver.py",
            "if not positive_case_ids or not negative_case_ids:",
            'if (not positive_case_ids or not negative_case_ids) and entry.key != "concrete-problem-opening":',
        )
        self.assert_only_named_failure(
            result,
            "test_missing_control_fails_with_named_error",
        )

    # Narrowing mutant: an unreviewed label is admitted by the case schema gate.
    def test_case_label_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "case_schema.py",
            "label not in CONTROL_LABELS",
            'label not in CONTROL_LABELS | {"unreviewed"}',
        )
        self.assert_only_named_failure(
            result,
            "test_unknown_case_label_fails_with_named_error",
        )

    # Narrowing mutant: one fixture path is exempted from the hash refusal.
    def test_fixture_hash_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "verify_fixtures.py",
            'if actual_digest.lower() != entry["sha256"].lower():',
            'if actual_digest.lower() != entry["sha256"].lower() and entry["path"] != "en/example.md":',
        )
        self.assert_only_named_failure(
            result,
            "test_same_size_tamper_fails_with_named_hash_error",
        )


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
