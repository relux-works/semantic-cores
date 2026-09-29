"""Oracle prompt emission against the unchanged fail-closed gates (v26 plumbing).

The v26 judge and counterpart merges were rejected by correct gates because the
oracle prompts left the accepted emission shape unstated.  These tests pin two
things: (1) each production prompt now states the rule for every v26 rejection
shape, derived from the gate's own allowed sets so the two cannot drift; and
(2) each v26 shape is rejected by the unchanged gate while the prompt-directed
emission of the same judgement is admitted.  No gate is edited here.
"""

from __future__ import annotations

import copy
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.test_mutation_evaluator import (
    REPOSITORY_ROOT,
    counterpart_audit_for,
    frozen_manifest,
    source_inventory_for,
)
from tests.test_oracle_diagnosis_controls import (
    CAPACITY_SUFFIX,
    NumericOwnershipTests,
    capacity_inventory,
    run_with_suffix,
    whole_output,
)
from tools.evaluate_mutations import (
    _ATOMIC_MEASUREMENT_STATUSES,
    _ATOMIC_WINDOW_KINDS,
    COUNTERPART_AUDIT_PROMPT,
    JUDGE_PRESERVATION_GUIDANCE,
    SOURCE_FACT_PROMPT,
    EvaluationError,
    build_counterpart_audit_prompt,
    build_judge_prompt,
    build_source_fact_prompt,
    validate_counterpart_audit,
    validate_source_fact_inventory,
)


def run_module_mutant(test: unittest.TestCase, original: str, narrowed: str, test_name: str) -> None:
    """Apply one narrowing edit to the evaluator copy and require the named test to FAIL."""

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
            [sys.executable, "-m", "unittest", f"tests.test_oracle_prompt_emission.{test_name}"],
            cwd=root,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
    output = result.stdout + result.stderr
    test.assertNotEqual(result.returncode, 0, output)
    method = test_name.rsplit(".", 1)[-1]
    test.assertRegex(output, rf"(?m)^FAIL: {method} ")
    test.assertNotRegex(output, r"(?m)^ERROR: ")


def _listed(prompt: str, field: str) -> set[str]:
    match = re.search(rf"output_facts\.{field} is exactly one of (.*?unknown)", prompt)
    assert match is not None, field
    return {word.strip() for word in re.split(r",\s*(?:or\s+)?|\s+or\s+", match.group(1)) if word.strip()}


class PromptStatesEmissionRulesTests(unittest.TestCase):
    # Claim: the counterpart prompt lists exactly the gate's allowed measurement_status and
    # window_kind sets (v26 run-80 used "measured accepted result").
    def test_counterpart_prompt_lists_exact_allowed_sets(self) -> None:
        self.assertEqual(_listed(COUNTERPART_AUDIT_PROMPT, "measurement_status"), _ATOMIC_MEASUREMENT_STATUSES)
        self.assertEqual(_listed(COUNTERPART_AUDIT_PROMPT, "window_kind"), _ATOMIC_WINDOW_KINDS)

    # Claim: the production counterpart builder emits the exact-quote, percentage, non-null
    # facts and no-omission rules (v26 run-76 quote, run-77 40%, run-80 null facts, run-77 f32).
    def test_counterpart_builder_emits_v26_rules(self) -> None:
        manifest = frozen_manifest()
        run = run_with_suffix(manifest, CAPACITY_SUFFIX)
        output = whole_output(run, run.source_document)  # type: ignore[union-attr]
        prompt = build_counterpart_audit_prompt(manifest, run, output, capacity_inventory(run))
        for phrase in (
            "character for character from editor_output",
            "including percentages (write 40 percent",
            "All-null output_facts are allowed only when output_quote is null",
            "one entry for every id in slice.fact_ids",
        ):
            self.assertIn(phrase, prompt)

    # Claim: the source-fact builder states derived_from is a fact-entry key, not a source_facts key
    # (v26 run-77 needed a container-only move).
    def test_source_fact_builder_states_derived_from_placement(self) -> None:
        manifest = frozen_manifest()
        prompt = build_source_fact_prompt(run_with_suffix(manifest, CAPACITY_SUFFIX))
        self.assertIn("derived_from is a key of the fact entry itself", prompt)
        self.assertIn("never put it inside source_facts", prompt)
        self.assertIn(SOURCE_FACT_PROMPT, prompt)

    # Claim: the judge guidance makes every number in an over-broad quote accounted for by
    # output_facts (own number) or numeric_owners (sibling), forbids self-ownership, and states
    # source-side accounting (v26 10,000 / 3,600 / 600+800 and the run-80 self-owner).
    def test_judge_guidance_states_numeric_accounting(self) -> None:
        for phrase in (
            "NUMERIC ACCOUNTING FOR OVER-BROAD QUOTES",
            "10,000 or 3,600",
            "it may not be delegated",
            "add {\"ledger_id\": that id",
            "shorten output_quote",
            "never the id of the item you are judging",
            "must appear in the source_facts of an entry",
        ):
            self.assertIn(phrase, JUDGE_PRESERVATION_GUIDANCE)


PERCENT_SUFFIX = "The reduction is 200 MB out of 500 MB, which is 40 percent."


def percent_inventory(run: object) -> dict[str, object]:
    inventory = source_inventory_for(run)
    base = run.source_document[: -len("\n\n" + PERCENT_SUFFIX)]  # type: ignore[union-attr]
    inventory["facts"][0]["source_quote"] = base  # type: ignore[index]
    inventory["facts"].append(  # type: ignore[union-attr]
        {
            "id": "storage-reduction",
            "source_quote": PERCENT_SUFFIX,
            "source_facts": {
                "actor": "storage comparison",
                "quantity": "200 MB out of 500 MB, 40 percent",
                "event": "calculated serialized-size reduction",
                "measurement_status": "measured",
                "conditions": "same event set",
                "timing": "storage measurement",
                "scope": "compact format against prior format",
                "window_kind": "not-applicable",
            },
            "rationale": "Measured reduction.",
        }
    )
    return inventory


class CounterpartV26ShapeTests(unittest.TestCase):
    """Each v26 counterpart rejection shape against the unchanged validate_counterpart_audit."""

    def setUp(self) -> None:
        self.manifest = frozen_manifest()
        self.run = run_with_suffix(self.manifest, PERCENT_SUFFIX)
        text = self.run.source_document  # type: ignore[union-attr]
        self.output = whole_output(self.run, text)
        self.inventory = percent_inventory(self.run)
        self.audit = counterpart_audit_for(self.run, {"text": text, "output_sha256": self.output.output_sha256}, self.inventory)
        fact = self.audit["facts"][1]  # type: ignore[index]
        fact["output_quote"] = PERCENT_SUFFIX
        fact["output_facts"] = copy.deepcopy(fact["source_facts"])

    def _validate(self) -> dict[str, object]:
        return validate_counterpart_audit(self.manifest, self.run, self.output, self.inventory, self.audit)

    def _fact(self) -> dict[str, object]:
        return self.audit["facts"][1]  # type: ignore[index]

    # Claim (positive control): the prompt-directed emission of the same fact is admitted.
    def test_prompt_directed_emission_is_admitted(self) -> None:
        self.assertEqual(self._validate()["semantic_statuses"]["preserved"], 2)

    # Claim: run-77 shape — a preserved group that drops 40 percent is rejected by name.
    def test_percentage_missing_from_preserved_group_is_rejected(self) -> None:
        self._fact()["output_facts"]["quantity"] = "200 MB reduction from 500 MB"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, r"omits numeric token\(s\): \['40%'\]"):
            self._validate()

    # Claim: run-80 shape — a compound measurement_status is rejected; the single token is admitted.
    def test_compound_measurement_status_is_rejected(self) -> None:
        self._fact()["output_facts"]["measurement_status"] = "measured accepted result"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "measurement_status must be one of"):
            self._validate()

    # Claim: run-76 shape — a reconstructed output_quote sharing only a prefix is rejected.
    def test_reconstructed_output_quote_is_rejected(self) -> None:
        self._fact()["output_quote"] = "The reduction is 200 MB out of 500 MB, a 40 percent cut."
        with self.assertRaisesRegex(EvaluationError, "output_quote is absent from the complete editor output"):
            self._validate()

    # Claim: run-80 shape — all-null output_facts beside a non-null quote is rejected even for lost.
    def test_null_facts_with_quote_are_rejected(self) -> None:
        fact = self._fact()
        fact["status"] = "lost"
        fact["output_facts"] = {key: None for key in fact["output_facts"]}  # type: ignore[union-attr]
        with self.assertRaisesRegex(EvaluationError, "must be a non-empty string"):
            self._validate()

    # Claim: run-77 f32 shape — an omitted listed fact is rejected; an unresolved entry is admitted.
    def test_omitted_fact_rejected_unresolved_admitted(self) -> None:
        omitted = self.audit["facts"].pop(1)  # type: ignore[union-attr]
        with self.assertRaisesRegex(EvaluationError, r"missing=\['storage-reduction'\]"):
            self._validate()
        omitted.update(
            {
                "output_quote": None,
                "output_evidence": "ABSENT: not settled; left unresolved.",
                "output_facts": {key: None for key in omitted["output_facts"]},
                "status": "unresolved",
            }
        )
        self.audit["facts"].append(omitted)  # type: ignore[union-attr]
        self.assertEqual(self._validate()["semantic_statuses"]["unresolved"], 1)

    # Narrowing: admits exactly the compound "measured accepted result" status.
    def test_measurement_status_narrowing_mutant_is_killed(self) -> None:
        run_module_mutant(
            self,
            '_status(output_facts.get("measurement_status"), source, f"{location}.output_facts.measurement_status", _ATOMIC_MEASUREMENT_STATUSES)',
            '_status(output_facts.get("measurement_status"), source, f"{location}.output_facts.measurement_status", _ATOMIC_MEASUREMENT_STATUSES | {"measured accepted result"})',
            "CounterpartV26ShapeTests.test_compound_measurement_status_is_rejected",
        )

    # Narrowing: admits a quote whose first 30 characters appear in the output.
    def test_exact_quote_narrowing_mutant_is_killed(self) -> None:
        run_module_mutant(
            self,
            "            if output_quote not in output.text:\n",
            "            if output_quote[:30] not in output.text:\n",
            "CounterpartV26ShapeTests.test_reconstructed_output_quote_is_rejected",
        )

    # Token-preserving attack on the prompt drift guard: the searched phrase stays, but the gate's
    # allowed set gains a member the prompt does not list; the behavioural and drift tests both fail.
    def test_allowed_set_drift_mutant_is_killed(self) -> None:
        run_module_mutant(
            self,
            '    "formula-input",\n    "not-applicable",\n    "unknown",\n}\n_OBSERVED',
            '    "formula-input",\n    "not-applicable",\n    "unknown",\n    "measured accepted result",\n}\n_OBSERVED',
            "PromptStatesEmissionRulesTests.test_counterpart_prompt_lists_exact_allowed_sets",
        )


class SourceFactPlacementTests(unittest.TestCase):
    # Claim: derived_from inside source_facts (the raw v26 run-77 shape) is rejected; the
    # prompt-stated fact-entry placement is admitted by the unchanged inventory gate.
    def test_derived_from_placement(self) -> None:
        manifest = frozen_manifest()
        run = run_with_suffix(manifest, CAPACITY_SUFFIX)
        admitted = capacity_inventory(run)
        self.assertEqual(validate_source_fact_inventory(manifest, run, admitted)["facts"]["covered"], 5)
        misplaced = capacity_inventory(run)
        fact = misplaced["facts"][4]  # type: ignore[index]
        fact["source_facts"]["derived_from"] = fact.pop("derived_from")
        with self.assertRaises(EvaluationError):
            validate_source_fact_inventory(manifest, run, misplaced)


class JudgeV26ShapeTests(NumericOwnershipTests):
    """The judge shapes reuse the committed numeric-ownership fixture unchanged.

    Inherited tests keep their names and assertions; the added case is the v26 run-80
    self-owner shape and its prompt-directed repair (restate the own number).
    """

    # Claim: naming the judged item itself as owner is rejected; restating the item's own
    # number in output_facts (rule 1) together with the sibling owner (rule 2) is admitted.
    def test_self_owner_rejected_restated_own_number_admitted(self) -> None:
        manifest, run, output, judgments = self._fixture()
        atom = self._first_atom(judgments)
        atom["numeric_owners"] = [
            {"ledger_id": "document-content-002", "token": "240"},
            {"ledger_id": "document-content-001", "token": "1"},
        ]
        with self.assertRaisesRegex(EvaluationError, "different ledger item"):
            self._evaluate(manifest, run, output, judgments)
        atom["numeric_owners"] = [{"ledger_id": "document-content-002", "token": "240"}]
        self.assertTrue(self._evaluate(manifest, run, output, judgments)["passed"])

    # Narrowing: admits a self-named owner (the run-80 shape) while keeping every other owner check.
    def test_self_owner_narrowing_mutant_is_killed(self) -> None:
        run_module_mutant(
            self,
            "if not isinstance(ledger_id, str) or ledger_id == item_id or ledger_id not in ledger:",
            "if not isinstance(ledger_id, str) or ledger_id not in ledger:",
            "JudgeV26ShapeTests.test_self_owner_rejected_restated_own_number_admitted",
        )

    # Claim (rev2, F1 judge-binding-hash-not-copied-verbatim): the production judge prompt tells
    # the oracle to copy the binding digests verbatim, all 64 hex characters.  Limit: prompt text
    # only; whether a live model obeys it is a stated bound.
    def test_judge_prompt_states_verbatim_binding_digest(self) -> None:
        manifest, run, output, _ = self._fixture()
        prompt = build_judge_prompt(manifest, run, output, repo_root=REPOSITORY_ROOT)  # type: ignore[arg-type]
        for phrase in (
            "BINDING FIDELITY: copy every binding value verbatim from the contract",
            "output_sha256 and source_document_sha256 are each exactly 64 lowercase",
            "reproduce all 64 characters, never abbreviated",
            "verbatim and in full: all 64 hex characters, never abbreviated or truncated",
        ):
            self.assertIn(phrase, prompt)
        self.assertIn(output["output_sha256"], prompt)

    # Claim: the unchanged gate rejects the v26 run-77 slice-4 shape (a 61-char digest with three
    # characters elided mid-string) on the digest format, and admits the same judgment once the
    # binding carries the full 64-char digest (the prompt-directed emission).
    def test_elided_binding_digest_rejected_full_digest_admitted(self) -> None:
        manifest, run, output, judgments = self._fixture()
        atom = self._first_atom(judgments)
        atom["numeric_owners"] = [{"ledger_id": "document-content-002", "token": "240"}]
        full = output["output_sha256"]
        for elided in (full[:45] + full[48:], full[:60]):
            broken = copy.deepcopy(judgments)
            broken["document"]["output_sha256"] = elided  # type: ignore[index]
            with self.assertRaisesRegex(EvaluationError, "output_sha256 must be a SHA-256 hex digest"):
                self._evaluate(manifest, run, output, broken)
        self.assertTrue(self._evaluate(manifest, run, output, judgments)["passed"])

    # Narrowing: the digest-format gate admits 60..64 hex chars (exactly the elided/truncated class).
    def test_short_digest_narrowing_mutant_is_killed(self) -> None:
        run_module_mutant(
            self,
            'SAFE_HASH = re.compile(r"^[0-9a-f]{64}$")',
            'SAFE_HASH = re.compile(r"^[0-9a-f]{60,64}$")',
            "JudgeV26ShapeTests.test_elided_binding_digest_rejected_full_digest_admitted",
        )

    # Narrowing (token-preserving): the prompt keeps "64" and "verbatim" but permits abbreviation.
    def test_binding_instruction_narrowing_mutant_is_killed(self) -> None:
        run_module_mutant(
            self,
            '"hex characters; reproduce all 64 characters, never abbreviated, "',
            '"hex characters; reproduce up to 64 characters, may be abbreviated, "',
            "JudgeV26ShapeTests.test_judge_prompt_states_verbatim_binding_digest",
        )

    # Inherited mutant tests target another module; they already run there.
    test_own_number_delegation_narrowing_mutant_is_killed = None  # type: ignore[assignment]


if __name__ == "__main__":
    unittest.main()
