"""Controls for the accepted oracle-dispute diagnosis (evaluator 2.3).

Each gate here is exercised through the production entry points
``validate_source_fact_inventory``, ``validate_counterpart_audit``,
``evaluate_run``, and ``aggregate_series_reports``.  Every gate also has a
narrowing mutant that keeps the gate present but admits one member of the
class it must reject; the named test must fail against that mutant.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.test_mutation_evaluator import (
    REPOSITORY_ROOT,
    all_outputs_and_judgments,
    counterpart_audit_for,
    frozen_manifest,
    run_document,
    source_inventory_for,
)
from tools.evaluate_mutations import (
    EvaluationError,
    WholeDocumentOutput,
    aggregate_series_reports,
    evaluate_run,
    parse_run_corpus,
    sha256_text,
    validate_counterpart_audit,
    validate_source_fact_inventory,
)


CAPACITY_SUFFIX = (
    "Keep the queue at 1,200 records per worker; this operating point sustains about "
    "8,000 records per second. In the Capacity check, the archive accepted 8,040 records "
    "per second for 20 minutes, and the median was 8,010 records per second."
)
QUEUE_QUOTE = "Keep the queue at 1,200 records per worker; this operating point sustains about 8,000 records per second."
CAPACITY_QUOTE = "In the Capacity check, the archive accepted 8,040 records per second for 20 minutes, and the median was 8,010 records per second."


def run_with_suffix(manifest: object, suffix: str, *, content_suffix_item: bool = False) -> object:
    value = run_document(manifest)
    base = value["source_document"]
    source_document = f"{base}\n\n{suffix}"
    source_hash = sha256_text(source_document)
    value["source_document"] = source_document
    value["source_document_sha256"] = source_hash
    for instance in value["instances"]:  # type: ignore[index]
        instance["source_text"] = source_document
        instance["source_sha256"] = source_hash
    if content_suffix_item:
        # The first document content item keeps only the original note as its
        # evidence; the suffix belongs to a separate sibling ledger item.
        value["document_content"] = [
            {"id": "document-content-001", "description": "the original operations note", "evidence": [base]},
            {"id": "document-content-002", "description": "the benchmark result", "evidence": [suffix]},
        ]
    return parse_run_corpus(value, "oracle-control.json")


def base_note(run: object) -> str:
    return "\n\n".join(run.source_document.split("\n\n")[:3])  # type: ignore[union-attr]


def scope_quotes(judgments: dict[str, object], quote: str) -> None:
    """Point every semantic and atomic output quote at one passage of the output."""

    groups = [judgments["document"]] + list(judgments["instances"].values())  # type: ignore[index, union-attr]
    for judgment in groups:
        for entries in (judgment["anchors"], judgment["useful_content"]):
            for entry in entries:
                entry["semantic_preservation"]["output_quote"] = quote
                for atom in entry["semantic_preservation"]["fact_inventory"]:
                    atom["output_quote"] = quote


def facts(quantity: str, status: str, *, event: str = "the operating point") -> dict[str, str]:
    return {
        "actor": "the archive intake",
        "quantity": quantity,
        "event": event,
        "measurement_status": status,
        "conditions": "1,200 records per worker queue in the production envelope",
        "timing": "during the Capacity check",
        "scope": "archive intake",
        "window_kind": "none",
    }


def capacity_inventory(run: object) -> dict[str, object]:
    inventory = source_inventory_for(run)
    base = inventory["facts"][0]  # type: ignore[index]
    base["source_facts"]["quantity"] = "run 1 and topic 1"
    base["source_quote"] = base_note(run)
    inventory["facts"] = [
        base,
        {
            "id": "queue-setting",
            "source_quote": QUEUE_QUOTE,
            "source_facts": facts("1,200 records per worker", "proposed", event="queue setting"),
            "rationale": "Recommended queue setting.",
        },
        {
            "id": "capacity-accepted",
            "source_quote": CAPACITY_QUOTE,
            "source_facts": facts("8,040 records per second for 20 minutes", "measured", event="accepted rate"),
            "rationale": "Measured accepted rate.",
        },
        {
            "id": "capacity-median",
            "source_quote": CAPACITY_QUOTE,
            "source_facts": facts("8,010 records per second median", "measured", event="median rate"),
            "rationale": "Measured median rate.",
        },
        {
            "id": "rounded-operating-point",
            "source_quote": QUEUE_QUOTE,
            "source_facts": facts("8,000 records per second", "derived-rounded"),
            "derived_from": ["capacity-accepted", "capacity-median"],
            "rationale": "The complete source rounds its Capacity check measurement to this operating point.",
        },
    ]
    return inventory


def whole_output(run: object, text: str) -> WholeDocumentOutput:
    return WholeDocumentOutput(
        run_id=run.run_id,  # type: ignore[union-attr]
        source_document_sha256=run.source_document_sha256,  # type: ignore[union-attr]
        text=text,
        output_sha256=sha256_text(text),
        attempt=1,
        context_kind="whole-document",
        context_sha256="0" * 64,
        core_sha256="0" * 64,
        prompt_sha256="0" * 64,
    )


def run_mutant(test: unittest.TestCase, original: str, narrowed: str, test_name: str) -> None:
    with tempfile.TemporaryDirectory() as temporary_directory:
        root = Path(temporary_directory)
        for name in ("cores", "tools", "tests"):
            shutil.copytree(REPOSITORY_ROOT / name, root / name)
        target = root / "tools" / "evaluate_mutations.py"
        source = target.read_text(encoding="utf-8")
        test.assertEqual(source.count(original), 1, original)
        target.write_text(source.replace(original, narrowed, 1), encoding="utf-8")
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        result = subprocess.run(
            [sys.executable, "-m", "unittest", f"tests.test_oracle_diagnosis_controls.{test_name}"],
            cwd=root,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
    test.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
    # An assertion failure of the named test, not an import or setup error.
    method = test_name.rsplit(".", 1)[-1]
    test.assertRegex(result.stdout + result.stderr, rf"(?m)^FAIL: {method} ")
    test.assertNotRegex(result.stdout + result.stderr, r"(?m)^ERROR: ")


class DerivedRoundedLineageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = frozen_manifest()
        self.run = run_with_suffix(self.manifest, CAPACITY_SUFFIX)

    # Claim: a rounded operating point bound to its measured Capacity check is admitted (f09 positive).
    def test_rounded_point_with_measured_basis_is_admitted(self) -> None:
        report = validate_source_fact_inventory(self.manifest, self.run, capacity_inventory(self.run))
        self.assertEqual(report["facts"], {"covered": 5, "denominator": 5})

    # Claim: derived-rounded without lineage, lineage to a proposed setting, a value that is not a
    # rounding of its basis, and lineage on a non-derived status are each rejected.
    def test_derived_rounded_requires_measured_lineage(self) -> None:
        cases = {
            "no-lineage": lambda fact: fact.pop("derived_from"),
            "planned-basis": lambda fact: fact.__setitem__("derived_from", ["queue-setting"]),
            "unknown-basis": lambda fact: fact.__setitem__("derived_from", ["capacity-missing"]),
        }
        for name, mutate in cases.items():
            with self.subTest(name):
                inventory = capacity_inventory(self.run)
                mutate(inventory["facts"][4])  # type: ignore[index]
                with self.assertRaisesRegex(EvaluationError, "SOURCE_FACT_INVENTORY_INVALID"):
                    validate_source_fact_inventory(self.manifest, self.run, inventory)
        inventory = capacity_inventory(self.run)
        inventory["facts"][4]["source_facts"]["measurement_status"] = "estimated"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "derived_from is admitted only"):
            validate_source_fact_inventory(self.manifest, self.run, inventory)

    # Claim: a value that is not a rounding of its measured basis (1,200 vs 8,040/8,010) is rejected.
    def test_derived_rounded_rejects_non_rounding_value(self) -> None:
        inventory = capacity_inventory(self.run)
        inventory["facts"][4]["source_facts"]["quantity"] = "1,200 records per second"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "is not a rounding of its measured basis"):
            validate_source_fact_inventory(self.manifest, self.run, inventory)

    def _audit(self, text: str) -> tuple[WholeDocumentOutput, dict[str, object], dict[str, object]]:
        inventory = capacity_inventory(self.run)
        output = whole_output(self.run, text)
        audit = counterpart_audit_for(self.run, {"text": text, "output_sha256": output.output_sha256}, inventory)
        return output, inventory, audit

    # Claim: the counterpart gate accepts a preserved rounded point with its measured basis preserved.
    def test_counterpart_preserves_rounded_point_with_basis(self) -> None:
        output, inventory, audit = self._audit(self.run.source_document)  # type: ignore[union-attr]
        report = validate_counterpart_audit(self.manifest, self.run, output, inventory, audit)
        self.assertEqual(report["semantic_statuses"]["preserved"], 5)

    # Claim: recasting the rounded measured point as a target while calling it preserved is rejected.
    def test_counterpart_rejects_rounded_point_recast_as_target(self) -> None:
        output, inventory, audit = self._audit(self.run.source_document)  # type: ignore[union-attr]
        audit["facts"][4]["output_facts"] = facts("8,000 records per second", "target")  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "changes observed/planned status"):
            validate_counterpart_audit(self.manifest, self.run, output, inventory, audit)

    def _assert_basis_refused(self, basis_status: str) -> None:
        text = self.run.source_document.replace(CAPACITY_QUOTE, "")  # type: ignore[union-attr]
        output, inventory, audit = self._audit(text)
        for index in (2, 3):
            fact = audit["facts"][index]  # type: ignore[index]
            fact.update(
                {
                    "output_quote": None,
                    "output_evidence": "ABSENT: the Capacity check measurement was removed.",
                    "output_facts": {},
                    "status": basis_status,
                }
            )
        with self.assertRaisesRegex(EvaluationError, f"measured basis 'capacity-accepted' is {basis_status}"):
            validate_counterpart_audit(self.manifest, self.run, output, inventory, audit)

    # Claim: when the Capacity check is lost, the derived point cannot be counted as preserved.
    def test_counterpart_rejects_rounded_point_without_capacity_check(self) -> None:
        self._assert_basis_refused("lost")

    # Claim: when the Capacity check is unresolved, the derived point cannot be counted as preserved.
    def test_counterpart_rejects_rounded_point_with_unresolved_capacity_check(self) -> None:
        self._assert_basis_refused("unresolved")

    def test_rounding_tolerance_narrowing_mutant_is_killed(self) -> None:
        run_mutant(
            self,
            "_ROUNDING_TOLERANCE = 0.05",
            "_ROUNDING_TOLERANCE = 10.0",
            "DerivedRoundedLineageTests.test_derived_rounded_rejects_non_rounding_value",
        )

    def test_derived_provenance_drift_narrowing_mutant_is_killed(self) -> None:
        run_mutant(
            self,
            '_PROVENANCE_BEARING_STATUSES = _OBSERVED_MEASUREMENT_STATUSES | {"derived-rounded"}',
            "_PROVENANCE_BEARING_STATUSES = _OBSERVED_MEASUREMENT_STATUSES",
            "DerivedRoundedLineageTests.test_counterpart_rejects_rounded_point_recast_as_target",
        )

    # Status domain {preserved, lost, unresolved}: each non-preserved member has its own narrowing kill.
    def test_lineage_basis_narrowing_mutant_is_killed(self) -> None:
        run_mutant(
            self,
            'if parent is not None and parent[0] != "preserved":',
            'if parent is not None and parent[0] not in ("preserved", "lost"):',
            "DerivedRoundedLineageTests.test_counterpart_rejects_rounded_point_without_capacity_check",
        )

    def test_lineage_unresolved_basis_narrowing_mutant_is_killed(self) -> None:
        run_mutant(
            self,
            'if parent is not None and parent[0] != "preserved":',
            'if parent is not None and parent[0] not in ("preserved", "unresolved"):',
            "DerivedRoundedLineageTests.test_counterpart_rejects_rounded_point_with_unresolved_capacity_check",
        )


SIBLING_SUFFIX = "The benchmark measured 240 records per second."


class NumericOwnershipTests(unittest.TestCase):
    """An over-broad output quote may cross a sibling number only by explicit ownership."""

    def _fixture(self) -> tuple[object, object, dict[str, object], dict[str, object]]:
        manifest = frozen_manifest()
        run = run_with_suffix(manifest, SIBLING_SUFFIX, content_suffix_item=True)
        output, judgments = all_outputs_and_judgments(manifest, run)
        scope_quotes(judgments, base_note(run))
        sibling = judgments["document"]["useful_content"][1]["semantic_preservation"]  # type: ignore[index]
        sibling["output_quote"] = SIBLING_SUFFIX
        for side in ("source_facts", "output_facts"):
            sibling["fact_inventory"][0][side]["quantity"] = "240 records per second"
        sibling["fact_inventory"][0]["output_quote"] = SIBLING_SUFFIX
        # The first content item quotes an over-broad passage that crosses the sibling's number.
        first = judgments["document"]["useful_content"][0]["semantic_preservation"]  # type: ignore[index]
        first["output_quote"] = run.source_document  # type: ignore[union-attr]
        first["fact_inventory"][0]["output_quote"] = run.source_document  # type: ignore[union-attr]
        return manifest, run, output, judgments

    def _first_atom(self, judgments: dict[str, object]) -> dict[str, object]:
        entry = judgments["document"]["useful_content"][0]  # type: ignore[index]
        self.assertEqual(entry["id"], "document-content-001")
        return entry["semantic_preservation"]["fact_inventory"][0]

    def _evaluate(self, manifest: object, run: object, output: dict[str, object], judgments: dict[str, object]) -> dict[str, object]:
        inventory = source_inventory_for(run)
        inventory["facts"][0]["source_facts"]["quantity"] = "run 1, topic 1 and 240 records per second"  # type: ignore[index]
        return evaluate_run(  # type: ignore[arg-type]
            manifest,
            run,
            output,
            judgments,
            source_inventory=inventory,
            counterpart_audit=counterpart_audit_for(run, output, inventory),
        )

    # Claim: without ownership, a quote crossing the sibling's 240 fails the numeric gate (v10 red class).
    def test_sibling_number_without_ownership_is_rejected(self) -> None:
        manifest, run, output, judgments = self._fixture()
        with self.assertRaisesRegex(EvaluationError, r"omits numeric token\(s\): \['240'\]"):
            self._evaluate(manifest, run, output, judgments)

    # Claim: declaring the sibling ledger item as owner of its own evidenced number is admitted.
    def test_sibling_number_with_explicit_ownership_is_admitted(self) -> None:
        manifest, run, output, judgments = self._fixture()
        self._first_atom(judgments)["numeric_owners"] = [{"ledger_id": "document-content-002", "token": "240"}]
        self.assertTrue(self._evaluate(manifest, run, output, judgments)["passed"])

    # Claim: ownership cannot delegate the item's own number, name itself, name an unknown item,
    # or claim a number that the sibling's evidence does not contain.
    def test_invalid_ownership_is_rejected(self) -> None:
        cases = {
            "own-number": ({"ledger_id": "document-content-002", "token": "1"}, "cannot be delegated"),
            "self-owner": ({"ledger_id": "document-content-001", "token": "240"}, "different ledger item"),
            "unknown-owner": ({"ledger_id": "document-content-999", "token": "240"}, "different ledger item"),
            "not-in-sibling": ({"ledger_id": "document-anchor-002", "token": "240"}, "absent from sibling"),
            "changed-value": ({"ledger_id": "document-content-002", "token": "241"}, "not in this output_quote"),
        }
        for name, (owner, message) in cases.items():
            with self.subTest(name):
                manifest, run, output, judgments = self._fixture()
                self._first_atom(judgments)["numeric_owners"] = [owner]
                with self.assertRaisesRegex(EvaluationError, message):
                    self._evaluate(manifest, run, output, judgments)

    # Claim: a formula constant tagged formula-input is accounted for without being a measured fact.
    def test_formula_constant_tagged_as_formula_input_is_admitted(self) -> None:
        manifest, run, output, judgments = self._fixture()
        atom = self._first_atom(judgments)
        atom["numeric_owners"] = [{"ledger_id": "document-content-002", "token": "240"}]
        formula = json.loads(json.dumps(atom))
        formula.pop("numeric_owners")
        formula["id"] = "formula-multiplier"
        formula["source_quote"] = base_note(run)
        for side in ("source_facts", "output_facts"):
            formula[side]["quantity"] = "multiplier 1 in the percentage formula"
            formula[side]["measurement_status"] = "formula-input"
        judgments["document"]["useful_content"][0]["semantic_preservation"]["fact_inventory"].append(formula)  # type: ignore[index]
        self.assertTrue(self._evaluate(manifest, run, output, judgments)["passed"])

    # Narrowing: admits delegation of an own number only when the item owns a single number.
    def test_own_number_delegation_narrowing_mutant_is_killed(self) -> None:
        run_mutant(
            self,
            "        if canonical in own_numbers:",
            "        if canonical in own_numbers and len(own_numbers) > 1:",
            "NumericOwnershipTests.test_invalid_ownership_is_rejected",
        )


class AtomicStatusCoverageTests(unittest.TestCase):
    # Claim (regression): an earlier lost atomic fact cannot hide behind a later preserved one.
    def test_every_atomic_status_counts_toward_preserved_meaning(self) -> None:
        manifest = frozen_manifest()
        run = run_with_suffix(manifest, "")
        output, judgments = all_outputs_and_judgments(manifest, run)
        inventory = judgments["document"]["useful_content"][0]["semantic_preservation"]["fact_inventory"]  # type: ignore[index]
        lost = json.loads(json.dumps(inventory[0]))
        lost.update(
            {
                "id": "lost-condition",
                "output_quote": None,
                "output_evidence": "ABSENT: the condition was removed.",
                "output_facts": {},
                "status": "lost",
            }
        )
        inventory.insert(0, lost)
        with self.assertRaisesRegex(EvaluationError, "atomic fact is lost or unresolved"):
            evaluate_run(manifest, run, output, judgments)  # type: ignore[arg-type]

    def test_last_status_only_narrowing_mutant_is_killed(self) -> None:
        run_mutant(
            self,
            "        statuses.append(item_status)\n    for required_numbers",
            "    statuses.append(item_status)\n    for required_numbers",
            "AtomicStatusCoverageTests.test_every_atomic_status_counts_toward_preserved_meaning",
        )


DAILY_SUMMARY_SUFFIX = "The ingest queue sustains 240 records per second while keeping each daily summary current."
DAILY_SUMMARY_OUTPUT = "The ingest queue sustained 240 accepted records per second in a replay benchmark."


class ContentPreservationVerdictTests(unittest.TestCase):
    """The counterpart audit is part of the run verdict; a matching number is not preservation."""

    def _fixture(self, output_suffix: str) -> tuple[object, object, dict[str, object], dict[str, object], dict[str, object], dict[str, object]]:
        manifest = frozen_manifest()
        run = run_with_suffix(manifest, DAILY_SUMMARY_SUFFIX)
        output, judgments = all_outputs_and_judgments(manifest, run)
        text = output["text"].replace(DAILY_SUMMARY_SUFFIX, output_suffix)  # type: ignore[union-attr]
        output_hash = sha256_text(text)
        output["text"] = text
        output["output_sha256"] = output_hash
        judgments["document"]["output_sha256"] = output_hash  # type: ignore[index]
        for judgment in judgments["instances"].values():  # type: ignore[index]
            judgment["output_sha256"] = output_hash
        scope_quotes(judgments, base_note(run))
        inventory = source_inventory_for(run)
        base = inventory["facts"][0]  # type: ignore[index]
        base["source_facts"]["quantity"] = "run 1 and topic 1"
        base["source_quote"] = base_note(run)
        summary_facts = {
            "actor": "the ingest queue",
            "quantity": "240 records per second",
            "event": "sustained rate while each daily summary stays current",
            "measurement_status": "observed",
            "conditions": "while keeping each daily summary current",
            "timing": "sustained",
            "scope": "every station daily summary",
            "window_kind": "none",
        }
        inventory["facts"].append(  # type: ignore[union-attr]
            {
                "id": "daily-summary-current",
                "source_quote": DAILY_SUMMARY_SUFFIX,
                "source_facts": summary_facts,
                "rationale": "The rate claim is conditioned on keeping daily summaries current.",
            }
        )
        audit = counterpart_audit_for(run, output, inventory)
        audit["facts"][0]["output_quote"] = base_note(run)  # type: ignore[index]
        audit["facts"][1]["output_quote"] = output_suffix  # type: ignore[index]
        return manifest, run, output, judgments, inventory, audit

    # Claim: when the condition is retained the run passes with content_preservation evaluated.
    def test_retained_condition_passes(self) -> None:
        manifest, run, output, judgments, inventory, audit = self._fixture(
            "The ingest queue sustained 240 records per second while keeping each daily summary current."
        )
        report = evaluate_run(manifest, run, output, judgments, source_inventory=inventory, counterpart_audit=audit)  # type: ignore[arg-type]
        self.assertTrue(report["passed"])
        self.assertEqual(report["content_preservation"]["semantic_statuses"]["preserved"], 2)

    # Claim: a lost non-numeric condition fails the run although every number (240) is still present.
    def test_lost_condition_fails_run_despite_matching_number(self) -> None:
        manifest, run, output, judgments, inventory, audit = self._fixture(DAILY_SUMMARY_OUTPUT)
        fact = audit["facts"][1]  # type: ignore[index]
        fact["status"] = "lost"
        fact["output_facts"] = {**fact["output_facts"], "conditions": "replay benchmark only"}
        report = evaluate_run(manifest, run, output, judgments, source_inventory=inventory, counterpart_audit=audit)  # type: ignore[arg-type]
        self.assertFalse(report["content_preservation"]["passed"])
        self.assertFalse(report["passed"])

    # Claim: missing preservation evidence is not-evaluated and cannot pass; half the evidence is refused.
    def test_missing_preservation_evidence_cannot_pass(self) -> None:
        manifest, run, output, judgments, inventory, _ = self._fixture(DAILY_SUMMARY_SUFFIX)
        report = evaluate_run(manifest, run, output, judgments)  # type: ignore[arg-type]
        self.assertEqual(report["content_preservation"]["status"], "not-evaluated")
        self.assertFalse(report["passed"])
        with self.assertRaisesRegex(EvaluationError, "CONTENT_PRESERVATION_INCOMPLETE"):
            evaluate_run(manifest, run, output, judgments, source_inventory=inventory)  # type: ignore[arg-type]

    # Claim: a series rejects a forged report that says passed without evaluated content preservation.
    def test_series_rejects_forged_pass_without_content_preservation(self) -> None:
        manifest, run, output, judgments, inventory, audit = self._fixture(
            "The ingest queue sustained 240 records per second while keeping each daily summary current."
        )
        good = evaluate_run(manifest, run, output, judgments, source_inventory=inventory, counterpart_audit=audit)  # type: ignore[arg-type]
        reports = []
        for index in range(manifest.runs_required):  # type: ignore[union-attr]
            report = json.loads(json.dumps(good))
            report["run_id"] = f"run-{index + 1}"
            reports.append(report)
        self.assertTrue(aggregate_series_reports(manifest, reports)["passed"])  # type: ignore[arg-type]
        reports[-1]["content_preservation"] = {"status": "not-evaluated", "passed": False}
        self.assertFalse(aggregate_series_reports(manifest, reports)["passed"])  # type: ignore[arg-type]

    def test_lost_fact_gate_narrowing_mutant_is_killed(self) -> None:
        run_mutant(
            self,
            'statuses.get("lost", 0) == 0\n                and ',
            "",
            "ContentPreservationVerdictTests.test_lost_condition_fails_run_despite_matching_number",
        )

    def test_series_content_gate_narrowing_mutant_is_killed(self) -> None:
        run_mutant(
            self,
            'report.get("passed") is True and report.get("content_preservation", {}).get("passed") is True',
            'report.get("passed") is True',
            "ContentPreservationVerdictTests.test_series_rejects_forged_pass_without_content_preservation",
        )


if __name__ == "__main__":
    unittest.main()
