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
WORD_CHOICE_FIXTURES = FIXTURE_ROOT / "word-choice"
RU_CANONICAL_TEXT = WORD_CHOICE_FIXTURES / "ru-canonical.md"
RU_GRATUITOUS_TEXT = WORD_CHOICE_FIXTURES / "ru-gratuitous.md"
MUTATED_SUITE_TEST_COUNT = 66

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
                "tests.test_gates.WordChoiceGateTests",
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
            "scenario-first-progressive-example": (2, 2),
            "baseline-improvement-edge-case": (2, 2),
            "explicit-tradeoffs-and-boundaries": (2, 2),
            "meaningful-domain-references": (3, 2),
        }
        for row in report["coverage_matrix"]:
            expected_positive, expected_negative = expected_control_counts.get(row["key"], (1, 1))
            self.assertEqual(row["positive_count"], expected_positive)
            self.assertEqual(row["negative_count"], expected_negative)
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
        self.assertEqual(report["runtime_invariant_count"], 10)

    # Positive and negative controls: the production resolver exposes every
    # requested reference shape under the new readable key without moving IDs
    # or case labels into the runtime core.
    def test_meaningful_reference_controls_cover_requested_shapes(self) -> None:
        result = run_tool("resolver.py", PRODUCTION_CORE)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        controls = [
            case for case in report["cases"] if "meaningful-domain-references" in case["taxonomy"]
        ]
        self.assertEqual(
            [(case["id"], case["label"]) for case in controls],
            [
                ("meaningful-domain-references-cosmetic-label-expansion-negative", "negative"),
                ("meaningful-domain-references-domain-example-positive", "positive"),
                ("meaningful-domain-references-explained-matrix-positive", "positive"),
                ("meaningful-domain-references-opaque-negative", "negative"),
                ("meaningful-domain-references-protocol-identifiers-positive", "positive"),
            ],
        )
        self.assertEqual(
            [case["contract_ids"] for case in controls],
            [["DEV-WRITER-10"]] * 5,
        )
        expected_judgments = {
            "meaningful-domain-references-cosmetic-label-expansion-negative": "violates",
            "meaningful-domain-references-domain-example-positive": "satisfies",
            "meaningful-domain-references-explained-matrix-positive": "satisfies",
            "meaningful-domain-references-opaque-negative": "violates",
            "meaningful-domain-references-protocol-identifiers-positive": "satisfies",
        }
        for case_id, judgment in expected_judgments.items():
            case = json.loads(
                (PRODUCTION_CASES / f"{case_id}.json").read_text(encoding="utf-8")
            )
            self.assertEqual(case["expected"]["judgment"], judgment)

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

    # Positive boundary control: a single-prefix domain identifier is valid
    # case content and must not be mistaken for an eval contract ID.
    def test_domain_identifier_in_case_prompt_passes_resolver(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "developer-writer"
            shutil.copytree(VALID_CORE, core)
            case_path = core / "cases" / "example.json"
            case = json.loads(case_path.read_text(encoding="utf-8"))
            case["prompt"] = "Explain what task T-209 represents before citing it."
            write_json(case_path, case)
            result = run_tool("resolver.py", core)

        self.assertEqual(result.returncode, 0, result.stderr)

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
                    "id": "DEV-WRITER-11",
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
        self.assertIn("OK: validated 29 case files", result.stdout)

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


def write_word_choice_text(directory: Path, body: str) -> Path:
    """Write one Russian test text and return its path."""

    path = directory / "text.md"
    path.write_text(body, encoding="utf-8")
    return path


def run_word_choice(text: Path, language: str = "ru", core: Path = PRODUCTION_CORE, *extra: str):
    return run_tool("gate_word_choice.py", text, "--language", language, "--core", core, *extra)


class WordChoiceGateTests(unittest.TestCase):
    # Positive control: approved canonical terms, a listed name, identifiers by shape,
    # code, links, front matter and a blockquoted quotation all pass with measured counts.
    def test_canonical_terms_pass_production_gate(self) -> None:
        result = run_word_choice(RU_CANONICAL_TEXT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK: word choice clean", result.stdout)
        self.assertIn(
            "foreign words 6: canonical 3, names 1, identifiers 2, violations 0", result.stdout
        )

    # Positive control: the JSON report carries the same measured ratio as the text summary.
    def test_json_report_carries_measured_counts(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "Мы открыли pull request, обновили API и описали версию v2 на GitHub.\n",
            )
            result = run_word_choice(text, "ru", PRODUCTION_CORE, "--format", "json")

        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["language"], "ru")
        self.assertEqual(report["foreign_words"], 4)
        self.assertEqual(report["canonical"], 2)
        self.assertEqual(report["names"], 1)
        self.assertEqual(report["identifiers"], 1)
        self.assertEqual(report["violation_count"], 0)
        self.assertGreater(report["target_letters"] * 2, report["total_letters"])

    # Negative control: known gratuitous English words in Russian prose fail with a
    # named violation per word and a located position, and a hyphenated compound
    # does not hide its foreign half.
    def test_gratuitous_english_fails_with_named_violation(self) -> None:
        result = run_word_choice(RU_GRATUITOUS_TEXT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FOREIGN_WORD_NOT_CANONICAL", result.stderr)
        self.assertRegex(result.stderr, r"ru-gratuitous\.md:4:12: 'rewrite'")
        self.assertRegex(result.stderr, r"ru-gratuitous\.md:4:41: 'evidence'")
        self.assertRegex(result.stderr, r"ru-gratuitous\.md:5:4: 'review'")
        self.assertRegex(result.stderr, r"ru-gratuitous\.md:6:11: 'runtime'")
        self.assertRegex(result.stderr, r"ru-gratuitous\.md:8:70: 'evidence'")
        self.assertIn("canonical 1, names 0, identifiers 0, violations 5", result.stderr)
        self.assertNotIn("OK:", result.stdout)

    # Negative control: a masked canonical entry admits only the whole entry; one
    # word of the phrase (`pull`) or one piece of the term (`wi` of `Wi-Fi`)
    # alone is still a violation.
    def test_partial_canonical_phrase_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            core = root / "core"
            core.mkdir()
            policy = json.loads((PRODUCTION_CORE / "word-choice.json").read_text(encoding="utf-8"))
            policy["languages"]["ru"]["canonical"].append("Wi-Fi")
            write_json(core / "word-choice.json", policy)
            text = write_word_choice_text(
                root,
                "Мы открыли pull request утром, а вечером сделали ещё один pull и wi.\n",
            )
            result = run_word_choice(text, "ru", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r"text\.md:1:59: 'pull'")
        self.assertRegex(result.stderr, r"text\.md:1:66: 'wi'")
        self.assertIn("foreign words 3: canonical 1, names 0, identifiers 0, violations 2", result.stderr)

    # Negative control: capitalization is not a proper-name claim; an unlisted
    # capitalized word fails while a listed name passes in the same text.
    def test_unlisted_capitalized_word_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "Мы собрали Evidence из логов и открыли задачу в GitHub.\n",
            )
            result = run_word_choice(text)

        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r"text\.md:1:12: 'Evidence'")
        self.assertIn("foreign words 2: canonical 0, names 1, identifiers 0, violations 1", result.stderr)

    # Negative control: an unlisted all-caps word is not an identifier by shape; only
    # a listed acronym passes in the same sentence.
    def test_unlisted_acronym_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "Сделаем это ASAP, как договорились в PR.\n",
            )
            result = run_word_choice(text)

        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r"text\.md:1:13: 'ASAP'")
        self.assertIn("foreign words 2: canonical 1, names 0, identifiers 0, violations 1", result.stderr)

    # Negative control: inline quotation marks are not a quotation exemption; only a
    # blockquote is, so the same word passes blockquoted and fails inline.
    def test_inline_quotes_do_not_exempt_foreign_words(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            inline = write_word_choice_text(
                directory, "Дежурный написал «we rolled back» и закрыл инцидент.\n"
            )
            inline_result = run_word_choice(inline)
            blockquoted = write_word_choice_text(
                directory,
                "Дежурный написал запись и закрыл инцидент:\n\n> we rolled back\n",
            )
            blockquoted_result = run_word_choice(blockquoted)

        self.assertNotEqual(inline_result.returncode, 0)
        self.assertRegex(inline_result.stderr, r"'we'")
        self.assertRegex(inline_result.stderr, r"'rolled'")
        self.assertRegex(inline_result.stderr, r"'back'")
        self.assertEqual(blockquoted_result.returncode, 0, blockquoted_result.stderr)
        self.assertIn("foreign words 0", blockquoted_result.stdout)

    # Positive and negative control in one pair: a word inside a code span is not
    # prose, the same word outside it is a violation.
    def test_code_span_is_not_prose_but_the_same_word_outside_is(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            in_code = write_word_choice_text(
                directory, "Команда `deploy` выкатывает сборку на сервер.\n"
            )
            in_code_result = run_word_choice(in_code)
            in_prose = write_word_choice_text(
                directory, "Команда deploy выкатывает сборку на сервер.\n"
            )
            in_prose_result = run_word_choice(in_prose)

        self.assertEqual(in_code_result.returncode, 0, in_code_result.stderr)
        self.assertIn("foreign words 0", in_code_result.stdout)
        self.assertNotEqual(in_prose_result.returncode, 0)
        self.assertRegex(in_prose_result.stderr, r"text\.md:1:9: 'deploy'")

    # Negative control: a text that is not written in the requested language is
    # refused instead of reported clean; "nothing this checker sees" is not "clean".
    def test_wrong_language_is_refused_not_reported_clean(self) -> None:
        result = run_word_choice(RU_GRATUITOUS_TEXT, "en")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TARGET_SCRIPT_NOT_DOMINANT", result.stderr)
        self.assertRegex(result.stderr, r"only \d+/\d+ prose letters are LATIN")
        self.assertNotIn("OK:", result.stdout)

    # Negative control: a text with no prose letters cannot be reported clean.
    def test_empty_prose_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory), "```\ndeploy now\n```\n\n> only a quote\n"
            )
            result = run_word_choice(text)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PROSE_EMPTY", result.stderr)

    # Negative control: an unsupported language and a language without a policy
    # section are both named refusals, never an empty allowlist.
    def test_unsupported_or_unlisted_language_is_refused(self) -> None:
        unsupported = run_word_choice(RU_CANONICAL_TEXT, "xx")
        self.assertNotEqual(unsupported.returncode, 0)
        self.assertIn("LANGUAGE_UNSUPPORTED", unsupported.stderr)

        unlisted = run_word_choice(RU_CANONICAL_TEXT, "hy")
        self.assertNotEqual(unlisted.returncode, 0)
        self.assertIn("LANGUAGE_NOT_IN_POLICY", unlisted.stderr)

    # Negative control: a missing policy file is a read failure, not an absence of rules.
    def test_missing_policy_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "core"
            core.mkdir()
            result = run_word_choice(RU_CANONICAL_TEXT, "ru", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("POLICY_MISSING", result.stderr)

    # Negative control: a canonical entry written in the target script would exempt
    # native words, so the policy is refused before any text is judged.
    def test_target_script_canonical_entry_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "core"
            core.mkdir()
            policy = json.loads((PRODUCTION_CORE / "word-choice.json").read_text(encoding="utf-8"))
            policy["languages"]["ru"]["canonical"].append("релиз")
            write_json(core / "word-choice.json", policy)
            result = run_word_choice(RU_CANONICAL_TEXT, "ru", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("POLICY_INVALID", result.stderr)
        self.assertIn("'релиз'", result.stderr)

    # Negative control: a duplicate exemption differing only by case is refused.
    def test_duplicate_policy_entry_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "core"
            core.mkdir()
            policy = json.loads((PRODUCTION_CORE / "word-choice.json").read_text(encoding="utf-8"))
            policy["names"].append("github")
            write_json(core / "word-choice.json", policy)
            result = run_word_choice(RU_CANONICAL_TEXT, "ru", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("POLICY_INVALID", result.stderr)
        self.assertIn("duplicates", result.stderr)

    # Negative control: a fence that is never closed would blank the rest of the
    # file, so it is a named refusal naming the opening line, never "clean"; the
    # same text with the fence closed passes.
    def test_unclosed_fence_is_refused_not_reported_clean(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            unclosed = write_word_choice_text(
                directory,
                "Мы сделали откат после сбоя и восстановили сервис.\n\n```\nlog line\n\n"
                "и дальше evidence review rewrite без закрытия\n",
            )
            unclosed_result = run_word_choice(unclosed)
            closed = write_word_choice_text(
                directory,
                "Мы сделали откат после сбоя и восстановили сервис.\n\n```\nlog line\n```\n\n"
                "и дальше без закрытия\n",
            )
            closed_result = run_word_choice(closed)

        self.assertNotEqual(unclosed_result.returncode, 0)
        self.assertIn("FENCE_UNCLOSED", unclosed_result.stderr)
        self.assertIn("opened on line 3", unclosed_result.stderr)
        self.assertNotIn("OK:", unclosed_result.stdout)
        self.assertEqual(closed_result.returncode, 0, closed_result.stderr)
        self.assertIn("foreign words 0", closed_result.stdout)

    # Class-level regression (CR rev1 F2, rev2 F6/F7, rev3 F10c/F10d/F10e): prose
    # punctuation around or between plain foreign words is never an identifier
    # claim.  One text carries every shape the gate has admitted so far — "/", "+"
    # and "." joiners; "_x_", "__x__" and "___x___" emphasis, emphasis around a
    # joined token and emphasis inside a hyphen compound; each joiner followed by
    # a hyphenated target-script suffix; a "."-joined target-script "extension"
    # (evidence.логи); an inner "_" next to a target-script part (evidence_логи,
    # _evidence_логи); and a target-script capital inside a foreign word
    # (evidenceЛоги, judged by its foreign run) — with the expected located
    # violation per word, while a file name, two paths, an inner-underscore
    # identifier and the inflected canonical APIом in the same text stay admitted.
    def test_prose_punctuation_is_not_an_identifier_claim(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "После выкладки новой версии сервис перестал отвечать на запросы старых клиентов, "
                "и мы долго разбирались в причинах сбоя.\n"
                "Мы описали в документации файл SKILL.md, каталог cores/developer-writer, "
                "сценарий tools/gate_word_choice.py и счётчик n_prompts, а потом\n"
                "сделанный review/rewrite обработчика и собранный evidence+review из логов "
                "отложили до review.rewrite,\n"
                "собрали _evidence_ из логов, отправили на __review__ после ___rewrite___, "
                "сделали _review/rewrite_ и evidence-_review_,\n"
                "а review/rewrite-обработчика, evidence+review-логи и review.rewrite-план "
                "оставили на потом,\n"
                "собрали evidence.логи и review.код, отправили evidence_логи и _evidence_логи, "
                "а evidenceЛоги и APIом описали.\n",
            )
            result = run_word_choice(text)

        self.assertNotEqual(result.returncode, 0)
        expected = [
            (3, 11, "review"), (3, 18, "rewrite"),
            (3, 50, "evidence"), (3, 59, "review"),
            (3, 87, "review"), (3, 94, "rewrite"),
            (4, 10, "evidence"), (4, 45, "review"), (4, 63, "rewrite"),
            (4, 84, "review"), (4, 91, "rewrite"),
            (4, 102, "evidence"), (4, 112, "review"),
            (5, 3, "review"), (5, 10, "rewrite"),
            (5, 31, "evidence"), (5, 40, "review"),
            (5, 54, "review"), (5, 61, "rewrite"),
            (6, 9, "evidence"), (6, 25, "review"),
            (6, 47, "evidence"), (6, 64, "evidence"),
            (6, 81, "evidence"),
        ]
        located = re.findall(r"text\.md:(\d+):(\d+): '(\w+)'", result.stderr)
        self.assertEqual([(int(line), int(column), word) for line, column, word in located], expected)
        self.assertIn("foreign words 29: canonical 1, names 0, identifiers 4, violations 24", result.stderr)

    # Positive control: paths with an underscore or hyphen, a file name with an
    # extension, and a dotted abbreviation are identifiers by shape and pass.
    def test_paths_and_dotted_abbreviations_pass(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "Мы описали в документации файл SKILL.md, каталог cores/developer-writer и\n"
                "сценарий tools/gate_word_choice.py, e.g. так, чтобы всем было понятно.\n",
            )
            result = run_word_choice(text)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("foreign words 4: canonical 0, names 0, identifiers 4, violations 0", result.stdout)

    # Negative control: a listed name is matched exactly as listed, so lowercase
    # homographs of names (go, swift, git) are violations while the listed
    # capitalized name in the same text passes.
    def test_lowercase_name_homographs_fail_while_listed_name_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "Давай go в прод: там swift откат, а git тоже работает, как и задача в GitHub.\n",
            )
            result = run_word_choice(text)

        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r"text\.md:1:7: 'go'")
        self.assertRegex(result.stderr, r"text\.md:1:22: 'swift'")
        self.assertRegex(result.stderr, r"text\.md:1:37: 'git'")
        self.assertIn("foreign words 4: canonical 0, names 1, identifiers 0, violations 3", result.stderr)

    # Positive and negative control in one pair: an HTML comment is not prose, the
    # same words outside the comment are violations.
    def test_html_comment_is_not_prose_but_the_same_words_outside_are(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            in_comment = write_word_choice_text(
                directory, "Мы сделали откат после сбоя и восстановили сервис. <!-- evidence review -->\n"
            )
            in_comment_result = run_word_choice(in_comment)
            in_prose = write_word_choice_text(
                directory, "Мы сделали откат после сбоя и восстановили сервис. evidence review\n"
            )
            in_prose_result = run_word_choice(in_prose)

        self.assertEqual(in_comment_result.returncode, 0, in_comment_result.stderr)
        self.assertIn("foreign words 0", in_comment_result.stdout)
        self.assertNotEqual(in_prose_result.returncode, 0)
        self.assertRegex(in_prose_result.stderr, r"text\.md:1:52: 'evidence'")
        self.assertRegex(in_prose_result.stderr, r"text\.md:1:61: 'review'")

    # Negative control: an HTML comment that is never closed does not blank the
    # rest of the file; the prose after it is still judged and its violations located.
    def test_unclosed_html_comment_does_not_hide_later_prose(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "Мы сделали откат после сбоя и восстановили сервис.\n<!-- незакрытый комментарий\n"
                "и дальше evidence review без закрытия\n",
            )
            result = run_word_choice(text)

        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r"text\.md:3:10: 'evidence'")
        self.assertRegex(result.stderr, r"text\.md:3:19: 'review'")
        self.assertIn("violations 2", result.stderr)

    # Negative and positive control in one pair: a leading "---" followed by prose
    # is a thematic break, so the prose up to the next "---" is judged, while a
    # leading "---" block that opens with a "key:" line is front matter and is not
    # judged whatever its values hold.
    def test_leading_thematic_break_is_not_front_matter(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            thematic = write_word_choice_text(
                directory,
                "---\n\nМы собрали evidence из логов и отправили изменения на review.\n\n---\n\n"
                "После выкладки сервис снова отвечал стабильно.\n",
            )
            thematic_result = run_word_choice(thematic)
            front_matter = write_word_choice_text(
                directory,
                "---\ntitle: \"evidence review\"\ntags:\n  - rewrite\n---\n\n"
                "После выкладки сервис снова отвечал стабильно.\n",
            )
            front_matter_result = run_word_choice(front_matter)

        self.assertNotEqual(thematic_result.returncode, 0)
        self.assertRegex(thematic_result.stderr, r"text\.md:3:12: 'evidence'")
        self.assertRegex(thematic_result.stderr, r"text\.md:3:55: 'review'")
        self.assertIn("violations 2", thematic_result.stderr)
        self.assertEqual(front_matter_result.returncode, 0, front_matter_result.stderr)
        self.assertIn("foreign words 0", front_matter_result.stdout)

    # Negative control: "](...)" with whitespace inside is not a link destination
    # and its words are prose, while a real destination with a quoted title in
    # the same text is not judged.
    def test_link_destination_with_spaces_is_prose(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "Мы собрали [логи](evidence review rewrite) вчера и описали их\n"
                "в [документации](https://example.com/docs \"evidence title\") для коллег.\n",
            )
            result = run_word_choice(text)

        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r"text\.md:1:19: 'evidence'")
        self.assertRegex(result.stderr, r"text\.md:1:28: 'review'")
        self.assertRegex(result.stderr, r"text\.md:1:35: 'rewrite'")
        self.assertIn("foreign words 3: canonical 0, names 0, identifiers 0, violations 3", result.stderr)

    # Negative control: every apostrophe part of a token is a word of its own, so a
    # canonical term or a listed name does not carry the word glued after it; a
    # single-letter clitic ("'s") in the same text is not judged.
    def test_apostrophe_parts_are_judged_as_words(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "Мы собрали API'evidence из логов, отправили на GitHub'review и учли API's ограничения.\n",
            )
            result = run_word_choice(text)

        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r"text\.md:1:16: 'evidence'")
        self.assertRegex(result.stderr, r"text\.md:1:55: 'review'")
        self.assertIn("foreign words 5: canonical 2, names 1, identifiers 0, violations 2", result.stderr)

    # Negative control: a "<...>" run that is not tag syntax (prose after the tag
    # name) is judged as prose, while a real tag with an attribute in the same text
    # is not.
    def test_angle_run_with_prose_is_not_a_tag(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            text = write_word_choice_text(
                Path(temporary_directory),
                "Мы собрали <span class=\"evidence\">данные</span> и "
                "<evidence review rewrite — вот такие данные> из логов.\n",
            )
            result = run_word_choice(text)

        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r"text\.md:1:52: 'evidence'")
        self.assertRegex(result.stderr, r"text\.md:1:61: 'review'")
        self.assertRegex(result.stderr, r"text\.md:1:68: 'rewrite'")
        self.assertIn("foreign words 3: canonical 0, names 0, identifiers 0, violations 3", result.stderr)

    # Positive control and negative control in one pair: a listed term or name
    # that is not letters only (Wi-Fi, C#, C++, .NET, e-mail, front-end,
    # Objective-C, Rolls-Royce, Visual Studio) is matched whole before
    # tokenisation and counted as canonical or name; in the sibling text the
    # name case variant `visual studio` is two located violations, while
    # `wi-fi` (canonical, case-insensitive) and `Wi-Fi-роутер` (whole term
    # before a target-script suffix) are admitted.  The piece `wi` alone is
    # the substring control in test_partial_canonical_phrase_fails.
    def test_listed_terms_with_punctuation_match_whole_and_not_by_substring(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            core = root / "core"
            core.mkdir()
            policy = json.loads((PRODUCTION_CORE / "word-choice.json").read_text(encoding="utf-8"))
            policy["languages"]["ru"]["canonical"] += ["Wi-Fi", "C#", "C++", ".NET", "e-mail", "front-end"]
            policy["names"] += ["Objective-C", "Rolls-Royce", "Visual Studio"]
            write_json(core / "word-choice.json", policy)
            listed = write_word_choice_text(
                root,
                "После выкладки новой версии сервис перестал отвечать на запросы старых клиентов, "
                "и мы долго разбирались в причинах сбоя.\n"
                "Мы подключились по Wi-Fi, переписали сервис на C# и C++, собрали .NET, "
                "отправили e-mail и обновили front-end, а Objective-C, Rolls-Royce и Visual Studio "
                "упомянули.\n",
            )
            listed_result = run_word_choice(listed, "ru", core)
            variants = write_word_choice_text(
                root,
                "После выкладки новой версии сервис перестал отвечать на запросы старых клиентов, "
                "и мы долго разбирались в причинах сбоя.\n"
                "Мы подключились по wi-fi, открыли visual studio, и Wi-Fi-роутер работал.\n",
            )
            variants_result = run_word_choice(variants, "ru", core)

        self.assertEqual(listed_result.returncode, 0, listed_result.stderr)
        self.assertIn(
            "foreign words 9: canonical 6, names 3, identifiers 0, violations 0", listed_result.stdout
        )
        self.assertNotEqual(variants_result.returncode, 0)
        expected = [(2, 35, "visual"), (2, 42, "studio")]
        located = re.findall(r"text\.md:(\d+):(\d+): '(\w+)'", variants_result.stderr)
        self.assertEqual([(int(line), int(column), word) for line, column, word in located], expected)
        self.assertIn(
            "foreign words 4: canonical 2, names 0, identifiers 0, violations 2", variants_result.stderr
        )

    # Negative control: a policy entry holding a character no prose token can
    # hold (a backtick) can never be matched, so it is refused at load by name
    # instead of becoming a silent absence.
    def test_policy_entry_with_unmatchable_characters_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            core = Path(temporary_directory) / "core"
            core.mkdir()
            policy = json.loads((PRODUCTION_CORE / "word-choice.json").read_text(encoding="utf-8"))
            policy["names"].append("Rolls`Royce")
            write_json(core / "word-choice.json", policy)
            result = run_word_choice(RU_CANONICAL_TEXT, "ru", core)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("POLICY_INVALID", result.stderr)
        self.assertIn("'Rolls`Royce'", result.stderr)
        self.assertIn("cannot match", result.stderr)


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

    # Narrowing mutant: a canonical word admits any word it contains, so 'pull' passes on 'pull request'.
    def test_partial_phrase_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if folded in policy.canonical_words:",
            "if any(folded in entry for entry, kind in policy.masks if kind == 'canonical') or folded in policy.canonical_words:",
        )
        self.assert_only_named_failure(result, "test_partial_canonical_phrase_fails")

    # Narrowing mutant: a title-case word is treated as a proper name without being listed.
    def test_capitalized_word_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "elif _is_camel_case(part):",
            "elif _is_camel_case(part) or (part[:1].isupper() and part[1:].islower()):",
        )
        self.assert_only_named_failure(result, "test_unlisted_capitalized_word_fails")

    # Narrowing mutant: the identifier-shape check admits any word with an uppercase letter after the first, so all-caps words pass.
    def test_acronym_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "return any(character.islower() for character in part) and any(",
            "return any(",
        )
        self.assert_only_named_failure(result, "test_unlisted_acronym_fails")

    # Narrowing mutant: inline guillemets become a quotation exemption alongside blockquotes.
    def test_inline_quote_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "    text = _HTML_TAG_RE.sub(_blank, text)\n    return text",
            "    text = _HTML_TAG_RE.sub(_blank, text)\n"
            "    text = re.sub(r\"«[^»\\n]*»\", _blank, text)\n    return text",
        )
        self.assert_only_named_failure(result, "test_inline_quotes_do_not_exempt_foreign_words")

    # Narrowing mutant: the target-script dominance refusal admits any non-empty target share.
    def test_wrong_language_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if target_letters * 2 <= total_letters:",
            "if target_letters == 0:",
        )
        self.assert_only_named_failure(result, "test_wrong_language_is_refused_not_reported_clean")

    # Narrowing mutant: a hyphen counts as an identifier marker, so a foreign-only
    # compound (evidence-_review_) is admitted whole; a compound with a target-script
    # half is split before the marker check and stays covered either way.
    def test_hyphenated_compound_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            '_IDENTIFIER_MARKERS = frozenset("_#@")',
            '_IDENTIFIER_MARKERS = frozenset("_#@-")',
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    # Narrowing mutant: a line that carries a URL is dropped whole, hiding the prose around the link.
    def test_url_line_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "text = _URL_RE.sub(_blank, text)",
            'text = re.sub(r"(?m)^.*(?:https?://|www\\.).*$", _blank, text)',
        )
        self.assert_only_named_failure(result, "test_gratuitous_english_fails_with_named_violation")

    # Narrowing mutant: a canonical entry in the target script is admitted by the policy loader.
    def test_target_script_policy_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if target_script in scripts:",
            "if target_script in scripts and len(scripts) > 1:",
        )
        self.assert_only_named_failure(result, "test_target_script_canonical_entry_is_refused")

    # Narrowing mutant: the unclosed-fence refusal fires only when the fence opens on line 1,
    # so a stray fence later in the file silently blanks the rest again.
    def test_unclosed_fence_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if in_fence is not None:\n        raise WordChoiceError(",
            "if in_fence is not None and fence_line == 1:\n        raise WordChoiceError(",
        )
        self.assert_only_named_failure(result, "test_unclosed_fence_is_refused_not_reported_clean")

    # Narrowing mutants, one per prose-punctuation shape (CR rev1 F2, rev2 F6/F7):
    # each reopens exactly one shape the class-level regression test carries, and
    # each must kill only that test.
    def test_joined_words_negative_control_catches_narrowing_mutant(self) -> None:
        # Every "/", "+" or "." token is an identifier again (the rev1 hole as a whole).
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if not all(part.isalpha() for part in parts):",
            "if parts:",
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    def test_slash_joined_words_negative_control_catches_narrowing_mutant(self) -> None:
        # Shape review/rewrite: a "/"-joined token is an identifier again.
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if not all(part.isalpha() for part in parts):",
            'if "/" in word or not all(part.isalpha() for part in parts):',
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    def test_plus_joined_words_negative_control_catches_narrowing_mutant(self) -> None:
        # Shape evidence+review: a "+"-joined token is an identifier again.
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if not all(part.isalpha() for part in parts):",
            'if "+" in word or not all(part.isalpha() for part in parts):',
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    def test_dot_joined_words_negative_control_catches_narrowing_mutant(self) -> None:
        # Shape review.rewrite: a "."-joined token is an identifier again.
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if not all(part.isalpha() for part in parts):",
            'if "." in word or not all(part.isalpha() for part in parts):',
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    def test_underscore_emphasis_negative_control_catches_narrowing_mutant(self) -> None:
        # Shape _x_ (and every other emphasis shape): every "_" is inner again, so it
        # stays in the token and is an identifier marker.
        result = run_mutated_suite(
            "gate_word_choice.py",
            "    return left >= 0 and right < len(word) and word[left].isalnum() and word[right].isalnum()",
            "    return True",
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    def test_double_underscore_emphasis_negative_control_catches_narrowing_mutant(self) -> None:
        # Shape __x__: a run of two or more "_" is inner again, so strong emphasis
        # keeps its marker while single emphasis is still stripped.
        result = run_mutated_suite(
            "gate_word_choice.py",
            "    return left >= 0 and right < len(word) and word[left].isalnum() and word[right].isalnum()",
            "    if right - left > 2:\n        return True\n"
            "    return left >= 0 and right < len(word) and word[left].isalnum() and word[right].isalnum()",
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    def test_hyphen_adjacent_underscore_negative_control_catches_narrowing_mutant(self) -> None:
        # Shape x-_y_: a "_" next to a hyphen is inner again, so emphasis inside a
        # compound makes the compound an identifier.
        result = run_mutated_suite(
            "gate_word_choice.py",
            "    return left >= 0 and right < len(word) and word[left].isalnum() and word[right].isalnum()",
            "    return left >= 0 and right < len(word) and (word[left] == '-' or word[left].isalnum()) and word[right].isalnum()",
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    def test_slash_hyphen_suffix_negative_control_catches_narrowing_mutant(self) -> None:
        # Shape x/y-суффикс: the hyphen split skips tokens with a "/" joiner.
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if len(compound_parts) > 1 and any(",
            'if len(compound_parts) > 1 and "/" not in word and any(',
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    def test_plus_hyphen_suffix_negative_control_catches_narrowing_mutant(self) -> None:
        # Shape x+y-суффикс: the hyphen split skips tokens with a "+" joiner.
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if len(compound_parts) > 1 and any(",
            'if len(compound_parts) > 1 and "+" not in word and any(',
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    def test_dot_hyphen_suffix_negative_control_catches_narrowing_mutant(self) -> None:
        # Shape x.y-суффикс: the hyphen split skips tokens with a "." joiner.
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if len(compound_parts) > 1 and any(",
            'if len(compound_parts) > 1 and "." not in word and any(',
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    # Narrowing mutant: any leading "---" block is front matter again, whatever it holds.
    def test_front_matter_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            'r"\\A---[ \\t]*\\n(?=[A-Za-z_][\\w.-]*:(?:[ \\t]|$)).*?\\n---[ \\t]*\\n"',
            'r"\\A---[ \\t]*\\n.*?\\n---[ \\t]*\\n"',
        )
        self.assert_only_named_failure(result, "test_leading_thematic_break_is_not_front_matter")

    # Narrowing mutant: "](" blanks everything to the next ")" again, whitespace included.
    def test_link_destination_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            r"|[^\s()]*)",
            r"|[^)\n]*)",
        )
        self.assert_only_named_failure(result, "test_link_destination_with_spaces_is_prose")

    # Narrowing mutant: only the first apostrophe part of a token is judged again.
    def test_apostrophe_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "if index == 0 or len(piece) > 1:",
            "if index == 0:",
        )
        self.assert_only_named_failure(result, "test_apostrophe_parts_are_judged_as_words")

    # Narrowing mutant: any "<word ...>" run is blanked as a tag again, whatever follows the name.
    def test_html_tag_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            'r"(?:\\s+[A-Za-z_:][\\w.:-]*(?:\\s*=\\s*(?:\\"[^\\"\\n]*\\"|\'[^\'\\n]*\'|[^\\s\\"\'=<>`]+))?)*"',
            'r"[^<>\\n]*"',
        )
        self.assert_only_named_failure(result, "test_angle_run_with_prose_is_not_a_tag")

    # Narrowing mutant: names are matched case-insensitively again, admitting lowercase homographs.
    def test_name_case_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "elif part in policy.names:",
            "elif part.casefold() in {name.casefold() for name in policy.names}:",
        )
        self.assert_only_named_failure(
            result, "test_lowercase_name_homographs_fail_while_listed_name_passes"
        )

    # Narrowing mutant: an HTML comment opener blanks everything to the end of the file,
    # so an unclosed comment hides the prose after it.
    def test_unclosed_comment_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            '_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)',
            '_HTML_COMMENT_RE = re.compile(r"<!--.*", re.DOTALL)',
        )
        self.assert_only_named_failure(result, "test_unclosed_html_comment_does_not_hide_later_prose")

    # Narrowing mutant (F9 class): only a space-containing entry is masked before
    # tokenisation, so a listed Wi-Fi, C# or Objective-C falls back to the
    # piece lookup that can never match it.
    def test_masked_policy_entry_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "    return not entry.isalpha()",
            '    return " " in entry',
        )
        self.assert_only_named_failure(
            result, "test_listed_terms_with_punctuation_match_whole_and_not_by_substring"
        )

    # Narrowing mutant: the policy loader admits one more character (a backtick)
    # that no prose token can hold, so such an entry loads and silently never matches.
    def test_policy_entry_characters_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "_POLICY_ENTRY_RE = re.compile(r\"[\\w'’.\\-/#@+]+(?: [\\w'’.\\-/#@+]+)*\")",
            "_POLICY_ENTRY_RE = re.compile(r\"[\\w'’.\\-/#@+`]+(?: [\\w'’.\\-/#@+`]+)*\")",
        )
        self.assert_only_named_failure(result, "test_policy_entry_with_unmatchable_characters_is_refused")

    # Narrowing mutant (F10c): a short lowercase target-script last part counts as
    # a file extension again, so evidence.логи is an identifier.
    def test_target_script_extension_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "and last.islower() and last.isascii():",
            "and last.islower():",
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    # Narrowing mutant (F10d): only a hyphen splits a compound with a target-script
    # part, so evidence_логи keeps its inner "_" as an identifier marker.
    def test_underscore_compound_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            '_COMPOUND_SPLIT_RE = re.compile(r"[-_]")',
            '_COMPOUND_SPLIT_RE = re.compile(r"[-]")',
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")

    # Narrowing mutant (F10e): a letter run spans scripts, so a mixed-script piece
    # is judged whole and evidenceЛоги is a camel-case identifier again.
    def test_mixed_script_run_negative_control_catches_narrowing_mutant(self) -> None:
        result = run_mutated_suite(
            "gate_word_choice.py",
            "while end < len(piece) and _script_of(piece[end]) == script:",
            "while end < len(piece) and _script_of(piece[end]) is not None:",
        )
        self.assert_only_named_failure(result, "test_prose_punctuation_is_not_an_identifier_claim")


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
