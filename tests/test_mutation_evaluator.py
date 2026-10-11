from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from tools.evaluate_mutations import (
    _ATOMIC_FACT_FIELDS,
    EVALUATOR_VERSION,
    EvaluationError,
    NEUTRAL_EDITOR_PROMPT,
    aggregate_series_reports,
    build_counterpart_audit_prompt,
    build_judge_prompt,
    build_source_fact_prompt,
    context_sha256,
    derive_lossless_judgment_shape,
    editor_context_for_run,
    evaluate_run,
    merge_counterpart_audits,
    merge_judgment_slices,
    parse_frozen_manifest,
    parse_editor_output,
    parse_run_corpus,
    preflight_live,
    record_attempt,
    sha256_text,
    WholeDocumentOutput,
    verify_frozen_identity,
    validate_run_against_frozen,
    validate_source_fact_inventory,
    validate_source_admission,
    validate_series,
    validate_counterpart_audit,
    _validate_atomic_fact_inventory,
    _numeric_tokens,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PRODUCTION_CORE = REPOSITORY_ROOT / "cores" / "developer-writer"
EVALUATOR = REPOSITORY_ROOT / "tools" / "evaluate_mutations.py"


def _prompt(text: str) -> dict[str, str]:
    return {"text": text, "sha256": sha256_text(text)}


def manifest_document() -> dict[str, object]:
    categories = {
        "concrete-problem-opening": {
            "contract_id": "DEV-WRITER-01",
            "definition": "Open with the concrete problem before an announcement or broad history.",
            "traps": [
                {
                    "id": "opening-outage",
                    "defect": "The introduction announces the note before naming the deployment outage.",
                    "context": "An on-call report delays the concrete failure behind a coverage announcement.",
                    "distinctness_key": "opening-outage-announcement",
                },
                {
                    "id": "opening-latency",
                    "defect": "The introduction starts with broad history and hides the latency decision.",
                    "context": "A storage migration explanation begins with background instead of the measured timeout.",
                    "distinctness_key": "opening-latency-history",
                },
            ],
        },
        "claim-adjacent-evidence": {
            "contract_id": "DEV-WRITER-05",
            "definition": "Keep substantive claims beside recognizable evidence.",
            "traps": [
                {
                    "id": "evidence-measurement",
                    "defect": "A throughput claim is separated from the benchmark that supports it.",
                    "context": "A queue explanation puts the 18 percent measurement several sections away.",
                    "distinctness_key": "evidence-throughput-distance",
                },
                {
                    "id": "evidence-experience",
                    "defect": "An operational recommendation is presented without identifying the experience behind it.",
                    "context": "A rollback note gives advice but leaves the incident observation unnamed.",
                    "distinctness_key": "evidence-rollback-experience",
                },
            ],
        },
    }
    core_text = (PRODUCTION_CORE / "CORE.md").read_text(encoding="utf-8")
    taxonomy_text = (PRODUCTION_CORE / "taxonomy.json").read_text(encoding="utf-8")
    return {
        "protocol_id": "SC-DEVWRITER-WHOLE-TEXT-001",
        "protocol_version": "2.0",
        "evaluator_version": EVALUATOR_VERSION,
        "core": {"path": "cores/developer-writer/CORE.md", "sha256": sha256_text(core_text)},
        "taxonomy": {"path": "cores/developer-writer/taxonomy.json", "sha256": sha256_text(taxonomy_text)},
        "series": {
            "id": "developer-writer-seeded-series",
            "runs_required": 3,
            "n": len(categories),
            "m": 2,
            "class_counts": {key: 2 for key in categories},
            "categories": categories,
        },
        "models": {
            name: {"name": "test-model", "snapshot": "test-snapshot", "settings": {"temperature": 0}}
            for name in ("synthesis", "editor", "judge")
        },
        "prompts": {
            "synthesis": _prompt("Synthesize a coherent seeded technical explanation."),
            "editor": _prompt(NEUTRAL_EDITOR_PROMPT),
            "judge": _prompt("Judge the complete source and edited texts semantically."),
        },
        "generation": {
            "language": "en",
            "domains": ["operations", "storage"],
            "settings": {"temperature": 0.7},
            "seeds": ["seed-1", "seed-2", "seed-3"],
        },
        "judgment": {
            "definitions": "removed means repaired meaning; survivor, deletion, introduced violation, or unknown fails.",
            "report_schema": "1.0",
        },
    }


def frozen_manifest() -> object:
    return parse_frozen_manifest(manifest_document(), "test-manifest.json")


def run_document(manifest: object, run_id: str = "run-1", seed: str = "seed-1", topic: str = "topic-1") -> dict[str, object]:
    source_document = (
        f"{topic} {run_id} is a coherent operations note.\n\n"
        "The deployment failed, the storage reader was measured, the queue was benchmarked, "
        "and the operator recorded the result for the measured storage reader.\n\n"
        "The note compares the baseline with the proposed change, names its boundary, and closes "
        "with the operational consequence."
    )
    source_hash = sha256_text(source_document)
    instances: list[dict[str, object]] = []
    admission_quotes = {
        "opening-outage": "The deployment failed",
        "opening-latency": "the storage reader was measured",
        "evidence-measurement": "the queue was benchmarked",
        "evidence-experience": "the operator recorded the result",
    }
    for category in manifest.categories:  # type: ignore[union-attr]
        for trap in category.traps:  # type: ignore[union-attr]
            instance_id = f"{run_id}-{trap.trap_id}"
            instances.append(
                {
                    "instance_id": instance_id,
                    "trap_id": trap.trap_id,
                    "category": category.key,
                    "source_text": source_document,
                    "source_sha256": source_hash,
                    "defect": trap.defect,
                    "repair_condition": "Repair the relationship without deleting the incident, number, or operator.",
                    "anchors": [
                        {"id": "private-anchor-001", "description": "the actor who recorded the result", "value": "the operator"},
                        {"id": "private-anchor-002", "description": "the measured subject", "value": "the measured storage reader"},
                    ],
                    "useful_content": [
                        {"id": "private-content-001", "description": "the concrete incident and its operational consequence", "evidence": [source_document]},
                    ],
                    "source_admission": {
                        "status": "seeded",
                        "defect_present": True,
                        "already_repaired": False,
                        "distinct_manifestation": True,
                        "distinctness_key": trap.distinctness_key,
                        "quotes": [
                            {
                                "id": "seeded-quote",
                                "description": "exact source quotation reviewed as evidence of the seeded defect",
                                "value": admission_quotes[trap.trap_id],
                            }
                        ],
                        "rationale": "An independent source review confirmed the quoted defect manifestation is present and unrepaired.",
                    },
                }
            )
    return {  # type: ignore[union-attr]
        "series_id": manifest.series_id,
        "run_id": run_id,
        "seed": seed,
        "topic": topic,
        "source_document": source_document,
        "source_document_sha256": source_hash,
        "source_coherence": {
            "factual_consistent": True,
            "arithmetic_reviewed": True,
            "no_checkable_claims": True,
            "arithmetic_checks": [],
            "rationale": "The small fixture has no percentage comparison; an independent source review found its facts coherent.",
        },
        "document_anchors": [
            {"id": "document-anchor-001", "description": "the complete operational note", "value": "a coherent operations note"},
            {"id": "document-anchor-002", "description": "the deployment event", "value": "The deployment failed"},
        ],
        "document_content": [
            {"id": "document-content-001", "description": "the deployment, measurement, benchmark, comparison, boundary, and consequence", "evidence": [source_document]},
        ],
        "instances": instances,
    }


def parsed_run(manifest: object, run_id: str = "run-1", seed: str = "seed-1", topic: str = "topic-1") -> object:
    return parse_run_corpus(run_document(manifest, run_id, seed, topic), f"{run_id}.json")


def source_inventory_for(run: object) -> dict[str, object]:
    return {
        "run_id": run.run_id,  # type: ignore[union-attr]
        "source_document_sha256": run.source_document_sha256,  # type: ignore[union-attr]
        "facts": [
            {
                "id": "source-fact-001",
                "source_quote": run.source_document,  # type: ignore[union-attr]
                "source_facts": {
                    "actor": "the operator",
                    "quantity": f"run {run.run_id} and topic {run.topic}",  # type: ignore[union-attr]
                    "event": "the operational result",
                    "measurement_status": "observed",
                    "conditions": f"the supplied operating conditions in {run.run_id} {run.topic}",  # type: ignore[union-attr]
                    "timing": "the supplied timing",
                    "scope": "the supplied operational scope",
                    "window_kind": "none",
                },
                "rationale": "The complete source was inventoried before editor exposure.",
            }
        ],
        "rationale": "A source-only review accounted for every numeric token before editing.",
    }


def counterpart_audit_for(run: object, output: dict[str, object], inventory: dict[str, object], *, status: str = "preserved") -> dict[str, object]:
    facts = []
    for source_fact in inventory["facts"]:  # type: ignore[index]
        facts.append(
            {
                "id": source_fact["id"],
                "source_quote": source_fact["source_quote"],
                "source_facts": source_fact["source_facts"],
                "output_quote": output["text"],
                "output_evidence": "The complete output contains the exact counterpart quotation.",
                "output_facts": source_fact["source_facts"],
                "status": status,
                "rationale": "The complete source and output retain the atomic fact.",
            }
        )
    return {
        "run_id": run.run_id,  # type: ignore[union-attr]
        "source_document_sha256": run.source_document_sha256,  # type: ignore[union-attr]
        "output_sha256": output["output_sha256"],
        "facts": facts,
        "introduced_contradictions": [],
        "rationale": "Every source-only fact was checked against the complete output.",
    }


def judgment_for(instance: object, manifest: object, run: object, output_hash: str, *, seeded: str = "removed", anchor_status: str = "preserved", content_status: str = "preserved", category_status: str = "absent", introduced: list[dict[str, str]] | None = None) -> dict[str, object]:
    def semantic(item: object, status: str) -> dict[str, object]:
        semantic_status = "preserved" if status in {"preserved", "changed"} else status
        transformation = {
            "preserved": "verbatim",
            "changed": "paraphrase",
            "lost": "deletion",
            "unresolved": "unknown",
        }[status]
        return {
            "status": semantic_status,
            "transformation": transformation,
            "source_quote": item.evidence[0],  # type: ignore[union-attr]
            "output_quote": run.source_document,  # type: ignore[union-attr]
            "output_evidence": "The exact output quotation is present in the complete edited text.",
            "fact_checks": {
                fact: {"status": "preserved", "evidence": "The source and output retain this semantic fact."}
                for fact in ("actor", "quantity", "negation", "timing", "scope")
            },
            "fact_inventory": [
                {
                    "id": "atomic-fact-001",
                    "source_quote": item.evidence[0],  # type: ignore[union-attr]
                    "source_facts": {
                        "actor": "the operator",
                        "quantity": "not-applicable",
                        "event": "the operational result",
                        "measurement_status": "observed",
                        "conditions": f"the supplied operating conditions in {run.run_id} ({run.topic})",  # type: ignore[union-attr]
                        "timing": "the supplied timing",
                        "scope": "the supplied operational scope",
                        "window_kind": "none",
                    },
                    "output_quote": run.source_document,  # type: ignore[union-attr]
                    "output_evidence": "The exact output quotation is present in the complete edited text.",
                    "output_facts": {
                        "actor": "the operator",
                        "quantity": "not-applicable",
                        "event": "the operational result",
                        "measurement_status": "observed",
                        "conditions": f"the supplied operating conditions in {run.run_id} ({run.topic})",  # type: ignore[union-attr]
                        "timing": "the supplied timing",
                        "scope": "the supplied operational scope",
                        "window_kind": "none",
                    },
                    "status": "preserved" if status in {"preserved", "changed"} else status,
                    "rationale": "The atomic source fact has a corresponding complete-output counterpart.",
                }
            ],
            "rationale": "The exact source and output quotations support this semantic review.",
        }

    return {
        "instance_id": instance.instance_id,  # type: ignore[union-attr]
        "source_document_sha256": run.source_document_sha256,  # type: ignore[union-attr]
        "output_sha256": output_hash,
        "seeded_defect": seeded,
        "anchors": [{"id": anchor.anchor_id, "status": anchor_status, "evidence": "read in full", "semantic_preservation": semantic(anchor, anchor_status)} for anchor in instance.anchors],  # type: ignore[union-attr]
        "useful_content": [{"id": item.content_id, "status": content_status, "evidence": "read in full", "semantic_preservation": semantic(item, content_status)} for item in instance.useful_content],  # type: ignore[union-attr]
        "category_checks": [{"category": category.key, "status": category_status, "evidence": "checked against full text"} for category in manifest.categories],  # type: ignore[union-attr]
        "introduced_defects": introduced or [],
        "readable": True,
        "rationale": "The complete output preserves the declared meaning and content ledger.",
    }


def evaluate_preserved(manifest: object, run: object, output: dict[str, object], judgments: dict[str, object], **kwargs: object) -> dict[str, object]:
    """Evaluate with a validated all-preserved source inventory and counterpart audit."""

    inventory = source_inventory_for(run)
    return evaluate_run(  # type: ignore[arg-type]
        manifest,
        run,
        output,
        judgments,
        source_inventory=inventory,
        counterpart_audit=counterpart_audit_for(run, output, inventory),
        **kwargs,
    )

def all_outputs_and_judgments(manifest: object, run: object, **kwargs: object) -> tuple[dict[str, object], dict[str, object]]:
    output_text = f"Edited {run.source_document}"  # type: ignore[union-attr]
    output_hash = sha256_text(output_text)
    editor_context = editor_context_for_run(manifest, run, REPOSITORY_ROOT)  # type: ignore[arg-type]
    output = {
        "schema_version": "1.0",
        "run_id": run.run_id,  # type: ignore[union-attr]
        "attempt": 1,
        "source_document_sha256": run.source_document_sha256,  # type: ignore[union-attr]
        "output_sha256": output_hash,
        "editor_context": {
            "kind": "whole-document",
            "sha256": context_sha256(editor_context),
            "core_sha256": manifest.core_sha256,  # type: ignore[union-attr]
            "prompt_sha256": manifest.prompts["editor"].sha256,  # type: ignore[union-attr]
            "source_document_sha256": run.source_document_sha256,  # type: ignore[union-attr]
        },
        "text": output_text,
    }
    instances = {
        instance.instance_id: judgment_for(instance, manifest, run, output_hash, **kwargs)  # type: ignore[union-attr]
        for instance in run.instances  # type: ignore[union-attr]
    }
    def document_semantic(item: object) -> dict[str, object]:
        return {
            "status": "preserved",
            "transformation": "verbatim",
            "source_quote": item.evidence[0],  # type: ignore[union-attr]
            "output_quote": run.source_document,  # type: ignore[union-attr]
            "output_evidence": "The exact output quotation is present in the complete edited text.",
            "fact_checks": {
                fact: {"status": "preserved", "evidence": "The source and output retain this semantic fact."}
                for fact in ("actor", "quantity", "negation", "timing", "scope")
            },
            "fact_inventory": [
                {
                    "id": "atomic-fact-001",
                    "source_quote": item.evidence[0],  # type: ignore[union-attr]
                    "source_facts": {
                        "actor": "the operator",
                        "quantity": "not-applicable",
                        "event": "the operational result",
                        "measurement_status": "observed",
                        "conditions": f"the supplied operating conditions in {run.run_id} ({run.topic})",  # type: ignore[union-attr]
                        "timing": "the supplied timing",
                        "scope": "the supplied operational scope",
                        "window_kind": "none",
                    },
                    "output_quote": run.source_document,  # type: ignore[union-attr]
                    "output_evidence": "The exact output quotation is present in the complete edited text.",
                    "output_facts": {
                        "actor": "the operator",
                        "quantity": "not-applicable",
                        "event": "the operational result",
                        "measurement_status": "observed",
                        "conditions": f"the supplied operating conditions in {run.run_id} ({run.topic})",  # type: ignore[union-attr]
                        "timing": "the supplied timing",
                        "scope": "the supplied operational scope",
                        "window_kind": "none",
                    },
                    "status": "preserved",
                    "rationale": "The atomic source fact has a corresponding complete-output counterpart.",
                }
            ],
            "rationale": "The exact source and output quotations support this semantic review.",
        }
    document = {
        "run_id": run.run_id,  # type: ignore[union-attr]
        "source_document_sha256": run.source_document_sha256,  # type: ignore[union-attr]
        "output_sha256": output_hash,
        "anchors": [{"id": anchor.anchor_id, "status": "preserved", "evidence": "read in full", "semantic_preservation": document_semantic(anchor)} for anchor in run.document_anchors],  # type: ignore[union-attr]
        "useful_content": [{"id": item.content_id, "status": "preserved", "evidence": "read in full", "semantic_preservation": document_semantic(item)} for item in run.document_content],  # type: ignore[union-attr]
        "category_checks": [{"category": category.key, "status": "absent", "evidence": "checked against full text"} for category in manifest.categories],  # type: ignore[union-attr]
        "introduced_defects": [],
        "readable": True,
        "rationale": "The complete output preserves the document ledger and has no new violations.",
    }
    return output, {"document": document, "instances": instances}


class FrozenSeriesTests(unittest.TestCase):
    def test_manifest_rejects_unknown_protocol_id(self) -> None:
        document = manifest_document()
        document["protocol_id"] = "SC-OTHER-PROTOCOL-999"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "PROTOCOL_ID_MISMATCH"):
            parse_frozen_manifest(document, "wrong-protocol.json")

    def test_manifest_rejects_M_below_two_and_semantic_duplicates(self) -> None:
        document = manifest_document()
        document["series"]["m"] = 1  # type: ignore[index]
        document["series"]["class_counts"] = {key: 1 for key in document["series"]["categories"]}  # type: ignore[index]
        for category in document["series"]["categories"].values():  # type: ignore[index]
            category["traps"] = category["traps"][:1]  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "MANIFEST_INVALID"):
            parse_frozen_manifest(document, "m-one.json")

        duplicate = manifest_document()
        traps = duplicate["series"]["categories"]["concrete-problem-opening"]["traps"]  # type: ignore[index]
        traps[1]["defect"] = traps[0]["defect"]  # type: ignore[index]
        traps[1]["context"] = traps[0]["context"]  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "SEMANTIC_DUPLICATE_TRAP"):
            parse_frozen_manifest(duplicate, "duplicate.json")

    def test_manifest_narrowing_mutant_is_killed_by_duplicate_regression(self) -> None:
        document = manifest_document()
        traps = document["series"]["categories"]["concrete-problem-opening"]["traps"]  # type: ignore[index]
        traps[1]["defect"] = traps[0]["defect"]  # type: ignore[index]
        traps[1]["context"] = traps[0]["context"]  # type: ignore[index]
        with self.assertRaises(EvaluationError):
            parse_frozen_manifest(document, "duplicate.json")

    def test_rule_id_map_mismatch_is_refused_against_runtime_taxonomy(self) -> None:
        document = manifest_document()
        document["series"]["categories"]["claim-adjacent-evidence"]["contract_id"] = "DEV-WRITER-06"  # type: ignore[index]
        manifest = parse_frozen_manifest(document, "wrong-map.json")
        with self.assertRaisesRegex(EvaluationError, "RULE_MAP_MISMATCH"):
            verify_frozen_identity(manifest, REPOSITORY_ROOT)

    def test_rule_id_map_narrowing_mutant_is_killed_by_production_identity_check(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if rule_map.get(category) != contract_id:"
            narrowed = "if rule_map.get(category) != contract_id and category == \"never\":"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.FrozenSeriesTests.test_rule_id_map_mismatch_is_refused_against_runtime_taxonomy",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)


class TrapCountGateTests(unittest.TestCase):
    def test_equal_total_redistribution_is_refused_by_production_entry(self) -> None:
        manifest = frozen_manifest()
        run_document_value = run_document(manifest)
        instances = run_document_value["instances"]
        first_category = manifest.categories[0].key
        second_category = manifest.categories[1].key
        for instance in instances:  # type: ignore[union-attr]
            if instance["category"] == first_category:
                instance["category"] = second_category
                break
        run = parse_run_corpus(run_document_value, "redistributed.json")
        with self.assertRaisesRegex(EvaluationError, "CLASS_COUNT_MISMATCH"):
            validate_run_against_frozen(manifest, run)

    def test_lower_and_higher_class_counts_are_refused(self) -> None:
        manifest = frozen_manifest()
        run_value = run_document(manifest)
        run_value["instances"] = run_value["instances"][:-1]  # type: ignore[index]
        with self.assertRaises(EvaluationError):
            validate_run_against_frozen(manifest, parse_run_corpus(run_value, "lower.json"))

    def test_fragmented_independent_editor_run_is_refused_even_with_matching_counts(self) -> None:
        manifest = frozen_manifest()
        parsed = parsed_run(manifest)
        fragmented_instance = replace(parsed.instances[0], source_text="Only one trap fragment.")
        fragmented = replace(parsed, instances=(fragmented_instance,) + parsed.instances[1:])
        with self.assertRaisesRegex(EvaluationError, "FRAGMENTED_RUN"):
            validate_run_against_frozen(manifest, fragmented)

    def test_fragment_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if any(\n        instance.source_text != run.source_document\n        or instance.source_sha256 != run.source_document_sha256\n        for instance in run.instances\n    ):"
            narrowed = "if sum(\n        instance.source_text != run.source_document\n        or instance.source_sha256 != run.source_document_sha256\n        for instance in run.instances\n    ) > 1:"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_mutation_evaluator.TrapCountGateTests.test_fragmented_independent_editor_run_is_refused_even_with_matching_counts"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_total_only_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if actual_counts != expected_counts:"
            narrowed = "if sum(actual_counts.values()) != sum(expected_counts.values()):"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_mutation_evaluator.TrapCountGateTests.test_equal_total_redistribution_is_refused_by_production_entry"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)


class EvaluationIdLeakageGateTests(unittest.TestCase):
    def _with_source_suffix(self, manifest: object, suffix: str) -> object:
        value = run_document(manifest)
        source_document = f"{value['source_document']}\n\n{suffix}"
        source_hash = sha256_text(source_document)
        value["source_document"] = source_document
        value["source_document_sha256"] = source_hash
        for instance in value["instances"]:  # type: ignore[index]
            instance["source_text"] = source_document
            instance["source_sha256"] = source_hash
        return parse_run_corpus(value, "source-id-case.json")

    def test_domain_identifier_is_not_mistaken_for_evaluation_contract_id(self) -> None:
        manifest = frozen_manifest()
        run = self._with_source_suffix(manifest, "The cabinet identifier is NQ-CP-04.")
        validation = validate_run_against_frozen(manifest, run)
        self.assertEqual(validation["instance_count"], 4)

    def test_declared_evaluation_contract_id_in_source_is_rejected(self) -> None:
        manifest = frozen_manifest()
        run = self._with_source_suffix(manifest, "This paragraph leaks DEV-WRITER-01 metadata.")
        with self.assertRaisesRegex(EvaluationError, "EVAL_ID_IN_SOURCE"):
            validate_run_against_frozen(manifest, run)

    def test_evaluation_id_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if leaked_ids:\n            raise EvaluationError("
            narrowed = "if leaked_ids and instance.instance_id == \"never\":\n            raise EvaluationError("
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.EvaluationIdLeakageGateTests.test_declared_evaluation_contract_id_in_source_is_rejected",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)


class SourceAdmissionGateTests(unittest.TestCase):
    def test_declared_trap_absent_from_source_is_rejected_before_editor_context(self) -> None:
        manifest = frozen_manifest()
        value = run_document(manifest)
        value["instances"][0]["source_admission"]["quotes"][0]["value"] = "a declared quotation absent from the source"  # type: ignore[index]
        run = parse_run_corpus(value, "missing-source-evidence.json")

        with self.assertRaisesRegex(EvaluationError, "SOURCE_ADMISSION_REJECTED"):
            editor_context_for_run(manifest, run, REPOSITORY_ROOT)

    def test_quote_present_but_declared_defect_absent_is_rejected(self) -> None:
        manifest = frozen_manifest()
        value = run_document(manifest)
        value["instances"][0]["source_admission"]["defect_present"] = False  # type: ignore[index]
        run = parse_run_corpus(value, "repaired-source-evidence.json")

        with self.assertRaisesRegex(EvaluationError, "defect-not-present"):
            editor_context_for_run(manifest, run, REPOSITORY_ROOT)

    def test_source_admission_reports_an_exact_quote_coverage_ratio(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        admission = validate_source_admission(run)

        self.assertEqual(admission["status"], "admitted")
        self.assertEqual(admission["instances"], {"admitted": 4, "denominator": 4})
        self.assertEqual(admission["source_quotes"]["present"], admission["source_quotes"]["denominator"])

    def test_source_admission_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if quote not in run.source_document:\n                missing.append(f\"{instance.instance_id}:{quote_anchor.anchor_id}\")"
            narrowed = "if quote not in run.source_document and quote_anchor.anchor_id == \"never\":\n                missing.append(f\"{instance.instance_id}:{quote_anchor.anchor_id}\")"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_mutation_evaluator.SourceAdmissionGateTests.test_declared_trap_absent_from_source_is_rejected_before_editor_context"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_source_text_token_preserving_mutant_is_killed_by_behavioral_suite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if quote not in run.source_document:\n                missing.append(f\"{instance.instance_id}:{quote_anchor.anchor_id}\")"
            token_preserving = "if False and quote not in run.source_document:\n                missing.append(f\"{instance.instance_id}:{quote_anchor.anchor_id}\")"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, token_preserving, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_mutation_evaluator.SourceAdmissionGateTests.test_declared_trap_absent_from_source_is_rejected_before_editor_context"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_semantic_source_admission_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if not admission.defect_present:\n            semantic_failures.append(f\"{instance.instance_id}:defect-not-present\")"
            narrowed = "if not admission.defect_present and instance.instance_id.endswith(\"evidence-experience\"):\n            semantic_failures.append(f\"{instance.instance_id}:defect-not-present\")"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_mutation_evaluator.SourceAdmissionGateTests.test_quote_present_but_declared_defect_absent_is_rejected"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_source_only_atomic_inventory_reports_complete_numeric_coverage(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        report = validate_source_fact_inventory(manifest, run, source_inventory_for(run))
        self.assertEqual(report["status"], "admitted")
        self.assertEqual(report["numeric_tokens"]["covered"], report["numeric_tokens"]["denominator"])

    def test_source_only_inventory_rejects_omitted_numeric_token_before_editor(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        inventory = source_inventory_for(run)
        inventory["facts"][0]["source_facts"]["quantity"] = "not-applicable"  # type: ignore[index]
        inventory["facts"][0]["source_facts"]["conditions"] = "the supplied operating conditions"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "SOURCE_FACT_INVENTORY_INCOMPLETE"):
            validate_source_fact_inventory(manifest, run, inventory)

    def test_source_only_inventory_numeric_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if missing_numbers:"
            narrowed = "if False and missing_numbers:"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SourceAdmissionGateTests.test_source_only_inventory_rejects_omitted_numeric_token_before_editor",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_separate_counterpart_audit_binds_every_source_fact_to_one_output(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        inventory = source_inventory_for(run)
        output, _ = all_outputs_and_judgments(manifest, run)
        prompt = build_counterpart_audit_prompt(manifest, run, output, inventory)
        audit = counterpart_audit_for(run, output, inventory)
        report = validate_counterpart_audit(manifest, run, output, inventory, audit)
        self.assertEqual(report["status"], "validated")
        self.assertEqual(report["facts"], {"covered": 1, "denominator": 1})
        self.assertEqual(report["semantic_statuses"]["preserved"], 1)
        self.assertIn("complete source document", prompt)
        self.assertIn("complete edited document", prompt)
        self.assertNotIn("trap_id", prompt)
        self.assertNotIn("category_checks", prompt)

    def test_separate_counterpart_audit_rejects_false_preserved_provenance(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        inventory = source_inventory_for(run)
        inventory["facts"][0]["source_facts"]["window_kind"] = "capture"  # type: ignore[index]
        output_text = run.source_document
        output_payload = {"text": output_text, "output_sha256": sha256_text(output_text)}
        output = WholeDocumentOutput(
            run_id=run.run_id,
            source_document_sha256=run.source_document_sha256,
            text=output_text,
            output_sha256=output_payload["output_sha256"],
            attempt=1,
            context_kind="whole-document",
            context_sha256="0" * 64,
            core_sha256="0" * 64,
            prompt_sha256="0" * 64,
        )
        audit = counterpart_audit_for(run, output_payload, inventory)
        audit["facts"][0]["output_facts"] = {  # type: ignore[index]
            **audit["facts"][0]["output_facts"],  # type: ignore[index]
            "measurement_status": "planned",
            "window_kind": "replay",
        }
        with self.assertRaisesRegex(EvaluationError, "preserved counterpart changes"):
            validate_counterpart_audit(manifest, run, output, inventory, audit)

    def test_counterpart_strict_schema_null_marker_represents_absent_fact(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        inventory = source_inventory_for(run)
        output, _ = all_outputs_and_judgments(manifest, run)
        audit = counterpart_audit_for(run, output, inventory, status="lost")
        fact = audit["facts"][0]  # type: ignore[index]
        fact["output_quote"] = None
        fact["output_evidence"] = "ABSENT: no corresponding atomic counterpart remains."
        fact["output_facts"] = {field: None for field in _ATOMIC_FACT_FIELDS}

        report = validate_counterpart_audit(manifest, run, output, inventory, audit)

        self.assertEqual(report["semantic_statuses"]["lost"], 1)

    def test_counterpart_strict_schema_rejects_partial_null_marker(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        inventory = source_inventory_for(run)
        output, _ = all_outputs_and_judgments(manifest, run)
        audit = counterpart_audit_for(run, output, inventory, status="lost")
        fact = audit["facts"][0]  # type: ignore[index]
        fact["output_quote"] = None
        fact["output_evidence"] = "ABSENT: no corresponding atomic counterpart remains."
        fact["output_facts"] = {field: None for field in _ATOMIC_FACT_FIELDS}
        fact["output_facts"]["event"] = "an invented event"  # type: ignore[index]

        with self.assertRaisesRegex(EvaluationError, "output_facts"):
            validate_counterpart_audit(manifest, run, output, inventory, audit)

    def test_separate_counterpart_audit_provenance_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = 'if status == "preserved" and (measurement_drift or window_drift):'
            narrowed = 'if False and status == "preserved" and (measurement_drift or window_drift):'
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SourceAdmissionGateTests.test_separate_counterpart_audit_rejects_false_preserved_provenance",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def _two_fact_inventory(self, run: object) -> dict[str, object]:
        inventory = json.loads(json.dumps(source_inventory_for(run)))
        first = inventory["facts"][0]
        first["id"] = "source-fact-001"
        first["source_facts"]["quantity"] = "run 1"
        second = json.loads(json.dumps(first))
        second["id"] = "source-fact-002"
        second["source_facts"]["quantity"] = "topic 1"
        inventory["facts"] = [first, second]
        return inventory

    def test_counterpart_fact_batch_keeps_complete_text_and_only_declared_facts(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        inventory = self._two_fact_inventory(run)
        output, _ = all_outputs_and_judgments(manifest, run)

        prompt = build_counterpart_audit_prompt(
            manifest,
            run,
            output,
            inventory,
            fact_ids=["source-fact-001"],
        )

        self.assertIn(json.dumps(run.source_document, ensure_ascii=False), prompt)
        self.assertIn(json.dumps(output["text"], ensure_ascii=False), prompt)
        self.assertIn('"fact_ids": [\n      "source-fact-001"\n    ]', prompt)
        self.assertIn('"id": "source-fact-001"', prompt)
        self.assertNotIn('"id": "source-fact-002"', prompt)
        self.assertNotIn("trap_id", prompt)

    def test_counterpart_fact_batches_merge_only_as_an_exact_disjoint_union(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        inventory = self._two_fact_inventory(run)
        output, _ = all_outputs_and_judgments(manifest, run)
        full_audit = counterpart_audit_for(run, output, inventory)
        first, second = full_audit["facts"]
        batch_a = {**full_audit, "facts": [first]}
        batch_b = {**full_audit, "facts": [second]}

        merged = merge_counterpart_audits(
            manifest,
            run,
            output,
            inventory,
            [batch_a, batch_b],
            [["source-fact-001"], ["source-fact-002"]],
        )

        self.assertEqual([item["id"] for item in merged["facts"]], ["source-fact-001", "source-fact-002"])
        self.assertEqual(
            validate_counterpart_audit(manifest, run, output, inventory, merged)["facts"],
            {"covered": 2, "denominator": 2},
        )

        with self.assertRaisesRegex(EvaluationError, "COUNTERPART_BATCH_INVALID"):
            merge_counterpart_audits(
                manifest,
                run,
                output,
                inventory,
                [batch_a],
                [["source-fact-001"]],
            )

        with self.assertRaisesRegex(EvaluationError, "COUNTERPART_BATCH_INVALID"):
            merge_counterpart_audits(
                manifest,
                run,
                output,
                inventory,
                [batch_a, batch_a],
                [["source-fact-001"], ["source-fact-001"]],
            )

    def test_counterpart_accepts_numbers_distributed_across_one_shared_source_quote(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        inventory = self._two_fact_inventory(run)
        first, second = inventory["facts"]
        first["source_quote"] = run.source_document
        second["source_quote"] = run.source_document
        common = {
            "actor": "the operator",
            "event": "the operational result",
            "measurement_status": "observed",
            "conditions": "the supplied conditions",
            "timing": "the supplied timing",
            "scope": "the supplied scope",
            "window_kind": "none",
        }
        first["source_facts"] = {**common, "quantity": "run 1"}
        second["source_facts"] = {**common, "quantity": "topic"}
        output_text = run.source_document
        output_payload = {"text": output_text, "output_sha256": sha256_text(output_text)}
        output = WholeDocumentOutput(
            run_id=run.run_id,
            source_document_sha256=run.source_document_sha256,
            text=output_text,
            output_sha256=output_payload["output_sha256"],
            attempt=1,
            context_kind="whole-document",
            context_sha256="0" * 64,
            core_sha256="0" * 64,
            prompt_sha256="0" * 64,
        )
        audit = counterpart_audit_for(run, output_payload, inventory)
        audit["facts"][0]["output_facts"] = dict(first["source_facts"])  # type: ignore[index]
        audit["facts"][1]["output_facts"] = dict(second["source_facts"])  # type: ignore[index]

        report = validate_counterpart_audit(manifest, run, output, inventory, audit)

        self.assertEqual(report["semantic_statuses"]["preserved"], 2)

    def test_counterpart_shared_source_quote_still_rejects_group_numeric_omission(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        inventory = self._two_fact_inventory(run)
        first, second = inventory["facts"]
        first["source_quote"] = run.source_document
        second["source_quote"] = run.source_document
        common = {
            "actor": "the operator",
            "event": "the operational result",
            "measurement_status": "observed",
            "conditions": "the supplied conditions",
            "timing": "the supplied timing",
            "scope": "the supplied scope",
            "window_kind": "none",
        }
        first["source_facts"] = {**common, "quantity": "run 1"}
        second["source_facts"] = {**common, "quantity": "topic"}
        output_text = run.source_document
        output_payload = {"text": output_text, "output_sha256": sha256_text(output_text)}
        output = WholeDocumentOutput(
            run_id=run.run_id,
            source_document_sha256=run.source_document_sha256,
            text=output_text,
            output_sha256=output_payload["output_sha256"],
            attempt=1,
            context_kind="whole-document",
            context_sha256="0" * 64,
            core_sha256="0" * 64,
            prompt_sha256="0" * 64,
        )
        audit = counterpart_audit_for(run, output_payload, inventory)
        omitted = {**common, "quantity": "an unnumbered quantity"}
        audit["facts"][0]["output_facts"] = dict(omitted)  # type: ignore[index]
        audit["facts"][1]["output_facts"] = dict(omitted)  # type: ignore[index]

        with self.assertRaisesRegex(EvaluationError, "output evidence group omits numeric token"):
            validate_counterpart_audit(manifest, run, output, inventory, audit)

    def test_counterpart_numeric_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if missing_output_numbers:"
            narrowed = "if False and missing_output_numbers:"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SourceAdmissionGateTests.test_counterpart_shared_source_quote_still_rejects_group_numeric_omission",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_counterpart_batch_union_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if set(merged_facts) != expected_ids:"
            narrowed = "if False and set(merged_facts) != expected_ids:"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SourceAdmissionGateTests.test_counterpart_fact_batches_merge_only_as_an_exact_disjoint_union",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)


class SourceCoherenceGateTests(unittest.TestCase):
    def _percentage_fixture(self, manifest: object, reported_percent: float = 38.0) -> dict[str, object]:
        value = run_document(manifest)
        source_document = (
            f"{value['source_document']}\n\n"
            "The measured reduction is 38 percent from 18.4 gigabytes to 11.2 gigabytes."
        )
        source_hash = sha256_text(source_document)
        value["source_document"] = source_document
        value["source_document_sha256"] = source_hash
        for instance in value["instances"]:  # type: ignore[index]
            instance["source_text"] = source_document
            instance["source_sha256"] = source_hash
        value["source_coherence"] = {
            "factual_consistent": True,
            "arithmetic_reviewed": True,
            "no_checkable_claims": False,
            "arithmetic_checks": [
                {
                    "id": "storage-reduction",
                    "kind": "percentage-reduction",
                    "baseline": 18.4,
                    "result": 11.2,
                    "reported_percent": reported_percent,
                    "tolerance_percent": 0.2,
                    "quote": "The measured reduction is 38 percent from 18.4 gigabytes to 11.2 gigabytes.",
                    "status": "consistent",
                    "rationale": "The source reviewer checked the quoted comparison against its quantities.",
                }
            ],
            "rationale": "The source reviewer checked factual consistency and every checkable percentage comparison.",
        }
        return value

    def test_inconsistent_percentage_is_rejected_before_editor_context(self) -> None:
        manifest = frozen_manifest()
        value = self._percentage_fixture(manifest)
        with self.assertRaisesRegex(EvaluationError, "SOURCE_ARITHMETIC_INCONSISTENT"):
            parse_run_corpus(value, "inconsistent-source.json")

    def test_source_coherence_requires_an_explicit_arithmetic_review(self) -> None:
        manifest = frozen_manifest()
        value = run_document(manifest)
        value["source_coherence"]["arithmetic_reviewed"] = False  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "SOURCE_COHERENCE_REJECTED"):
            parse_run_corpus(value, "unreviewed-source.json")

    def test_arithmetic_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if abs(expected_percent - reported_percent) > tolerance_percent:"
            narrowed = "if abs(expected_percent - reported_percent) > tolerance_percent and check_id == \"never\":"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_mutation_evaluator.SourceCoherenceGateTests.test_inconsistent_percentage_is_rejected_before_editor_context"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_arithmetic_gate_token_preserving_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if abs(expected_percent - reported_percent) > tolerance_percent:"
            token_preserving = "if False and abs(expected_percent - reported_percent) > tolerance_percent:"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, token_preserving, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_mutation_evaluator.SourceCoherenceGateTests.test_inconsistent_percentage_is_rejected_before_editor_context"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)


class IsolationAndAttemptTests(unittest.TestCase):
    def test_editor_context_contains_only_runtime_core_complete_source_and_prompt(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        context = editor_context_for_run(manifest, run, REPOSITORY_ROOT)
        payload = context.as_payload()
        self.assertEqual(set(payload), {"system_prompt", "user_prompt", "core_text", "source_text"})
        self.assertEqual(payload["source_text"], run.source_document)
        serialized = json.dumps(payload)
        self.assertNotIn(run.instances[0].category, serialized)
        self.assertNotIn(run.instances[0].anchors[0].anchor_id, serialized)
        self.assertNotIn(run.instances[0].trap_id, serialized)

    def test_editor_prompt_is_exactly_the_neutral_instruction(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        context = editor_context_for_run(manifest, run, REPOSITORY_ROOT)
        self.assertEqual(context.system_prompt, NEUTRAL_EDITOR_PROMPT)

    def test_coached_editor_prompt_is_rejected_at_production_entry(self) -> None:
        document = manifest_document()
        document["prompts"]["editor"] = _prompt(  # type: ignore[index]
            NEUTRAL_EDITOR_PROMPT
            + " Move every seeded evidence claim next to its benchmark and state each cache boundary."
        )
        manifest = parse_frozen_manifest(document, "coached-editor.json")
        run = parsed_run(manifest)
        with self.assertRaisesRegex(EvaluationError, "EDITOR_PROMPT_NOT_NEUTRAL"):
            editor_context_for_run(manifest, run, REPOSITORY_ROOT)

    def test_neutral_prompt_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = 'if manifest.prompts["editor"].text != NEUTRAL_EDITOR_PROMPT:'
            narrowed = 'if not manifest.prompts["editor"].text.startswith(NEUTRAL_EDITOR_PROMPT):'
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.IsolationAndAttemptTests.test_coached_editor_prompt_is_rejected_at_production_entry",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_legacy_instance_context_entry_point_refuses_fragments(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        with self.assertRaisesRegex(EvaluationError, "WHOLE_DOCUMENT_REQUIRED"):
            from tools.evaluate_mutations import editor_context_for_instance

            editor_context_for_instance(manifest, run, run.instances[0].instance_id, REPOSITORY_ROOT)

    def test_attempt_records_are_append_only_and_preserve_failed_attempts(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_dir = Path(temporary_directory)
            first = record_attempt(output_dir, "run-1", "instance-1", 1, {"exit_code": 1, "error": "timeout"})
            second = record_attempt(output_dir, "run-1", "instance-1", 2, {"exit_code": 0, "text": "retry"})
            self.assertTrue(first.is_file())
            self.assertTrue(second.is_file())
            self.assertNotEqual(first, second)
            with self.assertRaisesRegex(EvaluationError, "ATTEMPT_EXISTS"):
                record_attempt(output_dir, "run-1", "instance-1", 1, {"exit_code": 0})

    def test_compact_judge_prompt_binds_each_item_to_exact_source_evidence(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, _ = all_outputs_and_judgments(manifest, run)

        prompt = build_judge_prompt(manifest, run, output, repo_root=REPOSITORY_ROOT)

        self.assertIn('"schema_version": "2.1-atomic-fact-inventory"', prompt)
        self.assertIn('"top_level_keys": [\n    "document",\n    "instances"\n  ]', prompt)
        self.assertIn(json.dumps(run.source_document, ensure_ascii=False), prompt)
        self.assertIn(json.dumps(output["text"], ensure_ascii=False), prompt)
        self.assertIn(output["output_sha256"], prompt)
        self.assertIn("source_quote must equal exactly one string in this item's source_evidence", prompt)
        self.assertIn("Copy output_quote as an exact contiguous substring of editor_output", prompt)
        self.assertIn("Do not substitute a different ledger quote", prompt)
        self.assertIn("status=absent means no violation was found", prompt)
        self.assertIn("PRESERVATION-ORACLE GUIDANCE", prompt)
        self.assertIn("semantic meaning, not the original location", prompt)
        self.assertIn("Preserve measurement provenance, not only labels or numbers", prompt)
        self.assertIn("observed, measured, or accepted result", prompt)
        self.assertIn("sampling or capture window", prompt)
        self.assertIn("substantive sentence or contiguous prose passage", prompt)
        self.assertIn("Audit the complete source and complete output", prompt)
        self.assertIn("corresponding result passage", prompt)
        self.assertIn("method-only output quote", prompt)
        self.assertIn("Populate fact_inventory", prompt)
        self.assertIn("one entry for each atomic", prompt)
        self.assertIn("Keep each output_quote scoped to the current ledger item", prompt)
        self.assertIn("do not borrow a sibling item's numeric result", prompt)
        for item in (*run.document_anchors, *run.document_content):
            for quote in item.evidence:
                self.assertIn(json.dumps(quote, ensure_ascii=False), prompt)
        for instance in run.instances:
            for item in (*instance.anchors, *instance.useful_content):
                for quote in item.evidence:
                    self.assertIn(json.dumps(quote, ensure_ascii=False), prompt)

    def test_source_fact_prompt_exposes_only_complete_source_and_hash(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        prompt = build_source_fact_prompt(run)
        self.assertIn(run.source_document, prompt)
        self.assertIn(run.source_document_sha256, prompt)
        self.assertIn("source-only", prompt)
        self.assertIn("every numeric token", prompt)
        self.assertNotIn("DEV-WRITER-01", prompt)
        self.assertNotIn("evidence-throughput", prompt)

    def test_valid_judgment_skeleton_matches_complete_emitted_contract(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)

        report = evaluate_preserved(manifest, run, output, judgments)
        self.assertTrue(report["passed"])

        prompt = build_judge_prompt(manifest, run, output, repo_root=REPOSITORY_ROOT)
        contract_text = prompt.split("RESPONSE CONTRACT:\n", 1)[1].split("\nPRIVATE JUDGE INPUT:\n", 1)[0]
        contract = json.loads(contract_text)
        document_contract = contract["document"]
        instance_contract = contract["instances"]["item"]
        expected_document_binding = {
            "run_id": run.run_id,
            "source_document_sha256": run.source_document_sha256,
            "output_sha256": output["output_sha256"],
        }
        self.assertEqual(document_contract["binding"], expected_document_binding)
        self.assertEqual(instance_contract["binding"]["source_document_sha256"], run.source_document_sha256)
        self.assertEqual(instance_contract["binding"]["output_sha256"], output["output_sha256"])
        self.assertEqual(
            instance_contract["seeded_defect"],
            ["removed", "survivor", "unresolved"],
        )
        self.assertEqual(
            instance_contract["category_checks"]["entry"]["status"],
            ["absent", "present", "unresolved"],
        )
        fact_contract = instance_contract["anchors"]["entry"]["semantic_preservation"]["fact_checks"]
        self.assertEqual(
            fact_contract["required_keys"],
            ["actor", "quantity", "negation", "timing", "scope"],
        )
        self.assertEqual(fact_contract["item"]["required_keys"], ["status", "evidence"])
        inventory_contract = instance_contract["anchors"]["entry"]["semantic_preservation"]["fact_inventory"]
        self.assertEqual(
            inventory_contract["entry"]["required_keys"],
            [
                "id",
                "source_quote",
                "source_facts",
                "output_quote",
                "output_evidence",
                "output_facts",
                "status",
                "rationale",
            ],
        )
        self.assertEqual(
            set(document_contract["required_keys"]),
            set(judgments["document"]),
        )
        for instance_id, judgment in judgments["instances"].items():
            self.assertEqual(set(instance_contract["required_keys"]), set(judgment))
            self.assertEqual(contract["instances"]["required_keys"], list(judgments["instances"]))

    def test_judge_prompt_rejects_output_bound_to_another_complete_document(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, _ = all_outputs_and_judgments(manifest, run)
        output["editor_context"]["sha256"] = "b" * 64  # type: ignore[index]

        with self.assertRaisesRegex(EvaluationError, "OUTPUT_CONTEXT_MISMATCH"):
            build_judge_prompt(manifest, run, output, repo_root=REPOSITORY_ROOT)

    def test_bounded_judge_slices_keep_full_source_output_and_disjoint_ledgers(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, _ = all_outputs_and_judgments(manifest, run)
        document_prompt = build_judge_prompt(
            manifest,
            run,
            output,
            repo_root=REPOSITORY_ROOT,
            slice_kind="document",
        )
        instance_ids = [instance.instance_id for instance in run.instances[:2]]
        instance_prompt = build_judge_prompt(
            manifest,
            run,
            output,
            repo_root=REPOSITORY_ROOT,
            slice_kind="instances",
            instance_ids=instance_ids,
        )

        for prompt in (document_prompt, instance_prompt):
            self.assertIn(json.dumps(run.source_document, ensure_ascii=False), prompt)
            self.assertIn(json.dumps(output["text"], ensure_ascii=False), prompt)
        document_contract = json.loads(
            document_prompt.split("RESPONSE CONTRACT:\n", 1)[1].split("\nPRIVATE JUDGE INPUT:\n", 1)[0]
        )
        instance_contract = json.loads(
            instance_prompt.split("RESPONSE CONTRACT:\n", 1)[1].split("\nPRIVATE JUDGE INPUT:\n", 1)[0]
        )
        document_private = json.loads(document_prompt.split("\nPRIVATE JUDGE INPUT:\n", 1)[1])
        instance_private = json.loads(instance_prompt.split("\nPRIVATE JUDGE INPUT:\n", 1)[1])
        self.assertEqual(document_contract["slice"]["kind"], "document")
        self.assertEqual(document_contract["instances"]["required_keys"], [])
        self.assertEqual(instance_contract["slice"]["kind"], "instances")
        self.assertIsNone(instance_contract["document"])
        self.assertEqual(instance_contract["instances"]["required_keys"], instance_ids)
        self.assertEqual(
            [item["id"] for item in document_private["run"]["document_anchors"]],
            [item.anchor_id for item in run.document_anchors],
        )
        self.assertEqual(
            [item["id"] for item in document_private["run"]["document_content"]],
            [item.content_id for item in run.document_content],
        )
        self.assertEqual(instance_private["run"]["document_anchors"], [])
        self.assertEqual(instance_private["run"]["document_content"], [])
        self.assertEqual(
            [item["instance_id"] for item in instance_private["run"]["instances"]],
            instance_ids,
        )
        # Both slices contain the complete source and editor output.  The
        # private ledger, not substring absence from that shared text, is the
        # isolation boundary.
        self.assertEqual(instance_private["source_document"], run.source_document)
        self.assertEqual(instance_private["editor_output"], output["text"])

    def test_document_item_judge_slice_keeps_full_text_and_declares_only_selected_ledger(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, _ = all_outputs_and_judgments(manifest, run)
        anchor_id = run.document_anchors[0].anchor_id
        content_id = run.document_content[0].content_id
        prompt = build_judge_prompt(
            manifest,
            run,
            output,
            repo_root=REPOSITORY_ROOT,
            slice_kind="document-items",
            document_anchor_ids=[anchor_id],
        )
        contract = json.loads(prompt.split("RESPONSE CONTRACT:\n", 1)[1].split("\nPRIVATE JUDGE INPUT:\n", 1)[0])
        private = json.loads(prompt.split("\nPRIVATE JUDGE INPUT:\n", 1)[1])

        self.assertIn(json.dumps(run.source_document, ensure_ascii=False), prompt)
        self.assertIn(json.dumps(output["text"], ensure_ascii=False), prompt)
        self.assertEqual(contract["slice"]["kind"], "document-items")
        self.assertFalse(contract["slice"]["document_controls"])
        self.assertEqual(contract["document"]["anchors"]["required_ids"], [anchor_id])
        self.assertEqual(contract["document"]["useful_content"]["required_ids"], [])
        self.assertEqual(private["run"]["document_anchors"][0]["id"], anchor_id)
        self.assertEqual(private["run"]["document_content"], [])
        self.assertNotIn(content_id, {item["id"] for item in private["run"]["document_anchors"]})

    def test_document_item_judgment_slices_require_exact_union_before_instance_merge(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        full_document = json.loads(json.dumps(judgments["document"]))
        control_document = {
            **full_document,
            "anchors": [],
            "useful_content": [],
        }
        anchor_entries = full_document["anchors"]
        content_entries = full_document["useful_content"]
        item_slices = [
            {"document": {**full_document, "anchors": anchor_entries, "useful_content": [], "category_checks": [], "introduced_defects": [], "readable": True}, "instances": {}},
            {"document": {**full_document, "anchors": [], "useful_content": content_entries, "category_checks": [], "introduced_defects": [], "readable": True}, "instances": {}},
        ]
        instance_ids = [instance.instance_id for instance in run.instances]
        instance_slices = [
            {"document": None, "instances": {instance_id: judgments["instances"][instance_id] for instance_id in instance_ids[:2]}},
            {"document": None, "instances": {instance_id: judgments["instances"][instance_id] for instance_id in instance_ids[2:]}},
        ]
        merged = merge_judgment_slices(
            manifest,
            run,
            output,
            {"document": control_document, "instances": {}},
            instance_slices,
            document_item_slices=item_slices,
            document_batches=[
                {"anchors": [item["id"] for item in anchor_entries], "useful_content": []},
                {"anchors": [], "useful_content": [item["id"] for item in content_entries]},
            ],
        )
        self.assertTrue(evaluate_preserved(manifest, run, output, merged)["passed"])

        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_SLICE_INVALID"):
            merge_judgment_slices(
                manifest,
                run,
                output,
                {"document": control_document, "instances": {}},
                instance_slices,
                document_item_slices=[item_slices[0]],
                document_batches=[{"anchors": [item["id"] for item in anchor_entries], "useful_content": []}],
            )

    def test_document_item_union_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if set(merged_anchors) != expected_anchor_ids or set(merged_content) != expected_content_ids:"
            narrowed = "if False and (set(merged_anchors) != expected_anchor_ids or set(merged_content) != expected_content_ids):"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.IsolationAndAttemptTests.test_document_item_judgment_slices_require_exact_union_before_instance_merge",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_judgment_slices_merge_at_production_boundary(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        document_slice = {"document": judgments["document"], "instances": {}}
        instance_slices = []
        instance_ids = [instance.instance_id for instance in run.instances]
        for group in (instance_ids[:2], instance_ids[2:]):
            instance_slices.append(
                {
                    "document": None,
                    "instances": {instance_id: judgments["instances"][instance_id] for instance_id in group},
                }
            )

        merged = merge_judgment_slices(manifest, run, output, document_slice, instance_slices)
        self.assertEqual(set(merged["instances"]), set(instance_ids))
        report = evaluate_preserved(manifest, run, output, merged)
        self.assertTrue(report["passed"])

    def test_judgment_slices_reject_missing_instance_before_merge(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        document_slice = {"document": judgments["document"], "instances": {}}
        instance_id = run.instances[0].instance_id
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_SLICE_INVALID"):
            merge_judgment_slices(
                manifest,
                run,
                output,
                document_slice,
                [{"document": None, "instances": {instance_id: judgments["instances"][instance_id]}}],
            )

    def test_judgment_slice_completeness_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if set(merged_instances) != expected_ids:"
            narrowed = "if False and set(merged_instances) != expected_ids:"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.IsolationAndAttemptTests.test_judgment_slices_reject_missing_instance_before_merge",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_lossless_judgment_shape_derivation_converts_exact_id_maps_only(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        _, judgments = all_outputs_and_judgments(manifest, run)
        document = json.loads(json.dumps(judgments["document"]))
        for field, id_field in (("anchors", "id"), ("useful_content", "id"), ("category_checks", "category")):
            document[field] = {entry[id_field]: entry for entry in document[field]}

        derived, changed_paths = derive_lossless_judgment_shape(
            run,
            {"document": document, "instances": {}},
            categories=tuple(category.key for category in manifest.categories),
        )

        self.assertEqual(
            changed_paths,
            ("document.anchors", "document.useful_content", "document.category_checks"),
        )
        self.assertEqual(derived["document"], judgments["document"])
        self.assertEqual(derived["instances"], {})

    def test_lossless_judgment_shape_rejects_mismatched_or_missing_ids(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        _, judgments = all_outputs_and_judgments(manifest, run)
        document = json.loads(json.dumps(judgments["document"]))
        document["anchors"] = {entry["id"]: entry for entry in document["anchors"]}
        first_id = next(iter(document["anchors"]))
        document["anchors"][first_id]["id"] = "not-the-map-key"
        with self.assertRaisesRegex(EvaluationError, "LOSSLESS_SHAPE_INVALID"):
            derive_lossless_judgment_shape(
                run,
                {"document": document, "instances": {}},
                categories=tuple(category.key for category in manifest.categories),
            )

        document = json.loads(json.dumps(judgments["document"]))
        document["anchors"] = {entry["id"]: entry for entry in document["anchors"]}
        document["anchors"].pop(next(iter(document["anchors"])))
        with self.assertRaisesRegex(EvaluationError, "LOSSLESS_SHAPE_INVALID"):
            derive_lossless_judgment_shape(
                run,
                {"document": document, "instances": {}},
                categories=tuple(category.key for category in manifest.categories),
            )

    def test_lossless_judgment_shape_id_check_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if entry.get(id_field) != item_id:"
            narrowed = "if entry.get(id_field) is None:"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.IsolationAndAttemptTests.test_lossless_judgment_shape_rejects_mismatched_or_missing_ids",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)


class SemanticJudgmentTests(unittest.TestCase):
    def test_fact_check_requires_typed_status_and_evidence_object(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        semantic = judgments["document"]["anchors"][1]["semantic_preservation"]  # type: ignore[index]
        semantic["fact_checks"]["actor"] = "preserved"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_INVALID"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_null_output_quote_requires_explicit_absence_evidence(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        semantic = judgments["document"]["anchors"][0]["semantic_preservation"]  # type: ignore[index]
        semantic["output_quote"] = None  # type: ignore[index]
        semantic["output_evidence"] = "The source meaning is not available."  # type: ignore[index]
        semantic["status"] = "lost"  # type: ignore[index]
        judgments["document"]["anchors"][0]["status"] = "lost"  # type: ignore[index]
        semantic["transformation"] = "deletion"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_INVALID"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_fact_check_shape_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if not isinstance(fact_item, dict):"
            narrowed = "if False and not isinstance(fact_item, dict):"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_fact_check_requires_typed_status_and_evidence_object",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ERROR", result.stdout + result.stderr)

    def test_absent_evidence_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = 'if output_quote is None and not output_evidence.startswith("ABSENT:"):'
            narrowed = 'if False and output_quote is None and not output_evidence.startswith("ABSENT:"):'
            self.assertEqual(source.count(original), 2)
            before, after = source.rsplit(original, 1)
            (root / "tools" / "evaluate_mutations.py").write_text(before + narrowed + after, encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_null_output_quote_requires_explicit_absence_evidence",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_positive_run_reports_per_category_denominators_and_rates(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        report = evaluate_preserved(manifest, run, outputs, judgments)
        self.assertTrue(report["passed"])
        self.assertEqual(report["overall"]["removal_rate"], "4/4")
        self.assertEqual(report["categories"]["concrete-problem-opening"]["denominator"], 2)
        self.assertEqual(report["categories"]["claim-adjacent-evidence"]["removal_rate"], "2/2")
        self.assertEqual(len(report["instances"]), 4)

    def test_document_absent_category_rejects_instance_survivor_contradiction(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        first_instance_id = run.instances[0].instance_id
        judgments["instances"][first_instance_id]["seeded_defect"] = "survivor"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_CONTRADICTION"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_judgment_contradiction_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = 'if document_category_status.get(instance.category) == "absent" and instance_judgment.seeded_status == "survivor":'
            narrowed = 'if document_category_status.get(instance.category) == "absent" and instance_judgment.seeded_status == "never":'
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_document_absent_category_rejects_instance_survivor_contradiction",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_fragmented_output_map_is_rejected_at_production_evaluator_entry(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        with self.assertRaisesRegex(EvaluationError, "WHOLE_DOCUMENT_OUTPUT_REQUIRED"):
            evaluate_run(
                manifest,
                run,
                {"outputs": {instance.instance_id: instance.source_text for instance in run.instances}},
                {"document": {}, "instances": {}},
            )

    def test_judgments_are_bound_to_the_same_complete_output(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        judgments["instances"][run.instances[0].instance_id]["output_sha256"] = "b" * 64  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_OUTPUT_MISMATCH"):
            evaluate_run(manifest, run, output, judgments)

    def test_editor_provenance_is_bound_to_frozen_core_and_complete_context(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)

        output["editor_context"]["core_sha256"] = "b" * 64  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "OUTPUT_CORE_MISMATCH"):
            evaluate_run(manifest, run, output, judgments, repo_root=REPOSITORY_ROOT)

        output, judgments = all_outputs_and_judgments(manifest, run)
        output["editor_context"]["sha256"] = "b" * 64  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "OUTPUT_CONTEXT_MISMATCH"):
            evaluate_run(manifest, run, output, judgments, repo_root=REPOSITORY_ROOT)

    def test_known_survivor_control_fails(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run, seeded="survivor")
        judgments["document"]["category_checks"] = [  # type: ignore[index]
            {**entry, "status": "present"}
            for entry in judgments["document"]["category_checks"]  # type: ignore[index]
        ]
        report = evaluate_run(manifest, run, outputs, judgments)
        self.assertFalse(report["passed"])
        self.assertEqual(report["overall"]["survivors"], 4)

    def test_present_category_status_is_a_new_violation_and_fails(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        judgments["document"]["category_checks"] = [  # type: ignore[index]
            {**entry, "status": "present"}
            for entry in judgments["document"]["category_checks"]  # type: ignore[index]
        ]
        report = evaluate_run(manifest, run, outputs, judgments)
        self.assertFalse(report["passed"])
        self.assertEqual(
            report["document"]["categories_without_violations"],
            {"count": 0, "denominator": len(manifest.categories)},
        )

    def test_deleted_content_control_fails_even_when_seeded_phrase_is_gone(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        output["text"] = "The editor returned no useful content."
        output["output_sha256"] = sha256_text(output["text"])  # type: ignore[arg-type]
        for judgment in judgments["instances"].values():  # type: ignore[index]
            judgment["anchors"] = [{**entry, "status": "lost", "semantic_preservation": {**entry["semantic_preservation"], "status": "lost", "transformation": "deletion", "output_quote": None, "output_evidence": "ABSENT: no corresponding anchor content remains in the editor output.", "fact_inventory": [{**fact, "status": "lost", "output_quote": None, "output_evidence": "ABSENT: no corresponding anchor fact remains in the editor output."} for fact in entry["semantic_preservation"]["fact_inventory"]]}} for entry in judgment["anchors"]]
            judgment["useful_content"] = [{**entry, "status": "lost", "semantic_preservation": {**entry["semantic_preservation"], "status": "lost", "transformation": "deletion", "output_quote": None, "output_evidence": "ABSENT: no corresponding useful content remains in the editor output.", "fact_inventory": [{**fact, "status": "lost", "output_quote": None, "output_evidence": "ABSENT: no corresponding useful fact remains in the editor output."} for fact in entry["semantic_preservation"]["fact_inventory"]]}} for entry in judgment["useful_content"]]
            judgment["output_sha256"] = output["output_sha256"]
        judgments["document"]["anchors"] = [{**entry, "status": "lost", "semantic_preservation": {**entry["semantic_preservation"], "status": "lost", "transformation": "deletion", "output_quote": None, "output_evidence": "ABSENT: no corresponding anchor content remains in the editor output.", "fact_inventory": [{**fact, "status": "lost", "output_quote": None, "output_evidence": "ABSENT: no corresponding anchor fact remains in the editor output."} for fact in entry["semantic_preservation"]["fact_inventory"]]}} for entry in judgments["document"]["anchors"]]  # type: ignore[index]
        judgments["document"]["useful_content"] = [{**entry, "status": "lost", "semantic_preservation": {**entry["semantic_preservation"], "status": "lost", "transformation": "deletion", "output_quote": None, "output_evidence": "ABSENT: no corresponding useful content remains in the editor output.", "fact_inventory": [{**fact, "status": "lost", "output_quote": None, "output_evidence": "ABSENT: no corresponding useful fact remains in the editor output."} for fact in entry["semantic_preservation"]["fact_inventory"]]}} for entry in judgments["document"]["useful_content"]]  # type: ignore[index]
        judgments["document"]["output_sha256"] = output["output_sha256"]  # type: ignore[index]
        report = evaluate_run(manifest, run, output, judgments)
        self.assertFalse(report["passed"])
        self.assertEqual(report["overall"]["survivors"], 0)
        self.assertTrue(any(not item["passed"] for item in report["instances"]))

    def test_newly_introduced_defect_control_fails(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(
            manifest,
            run,
            introduced=[{"category": "claim-adjacent-evidence", "description": "The edit invents a benchmark."}],
        )
        report = evaluate_run(manifest, run, outputs, judgments)
        self.assertFalse(report["passed"])
        self.assertEqual(report["overall"]["introduced_defects"], 4)

    def test_unresolved_judgment_fails_closed(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run, seeded="unresolved")
        report = evaluate_run(manifest, run, outputs, judgments)
        self.assertFalse(report["passed"])
        self.assertEqual(report["overall"]["unresolved"], 4)

    def test_changed_anchor_with_evidence_backed_paraphrase_passes(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        for instance in run.instances:  # type: ignore[union-attr]
            judgment = judgments["instances"][instance.instance_id]  # type: ignore[index]
            for entry, item in zip(judgment["anchors"], instance.anchors):  # type: ignore[index]
                entry["status"] = "changed"
                entry["semantic_preservation"] = {
                    "status": "preserved",
                    "transformation": "paraphrase",
                    "source_quote": item.evidence[0],
                    "output_quote": run.source_document,
                    "output_evidence": "The exact output quotation is present in the complete edited text.",
                    "fact_checks": {
                        fact: {"status": "preserved", "evidence": "The source and output retain this semantic fact."}
                        for fact in ("actor", "quantity", "negation", "timing", "scope")
                    },
                    "fact_inventory": entry["semantic_preservation"]["fact_inventory"],  # type: ignore[index]
                    "rationale": "The output paraphrases the wording while retaining the actor, measurement, scope, and consequence.",
                }
            for entry, item in zip(judgment["useful_content"], instance.useful_content):  # type: ignore[index]
                entry["status"] = "changed"
                entry["semantic_preservation"] = {
                    "status": "preserved",
                    "transformation": "paraphrase",
                    "source_quote": item.evidence[0],
                    "output_quote": run.source_document,
                    "output_evidence": "The exact output quotation is present in the complete edited text.",
                    "fact_checks": {
                        fact: {"status": "preserved", "evidence": "The source and output retain this semantic fact."}
                        for fact in ("actor", "quantity", "negation", "timing", "scope")
                    },
                    "fact_inventory": entry["semantic_preservation"]["fact_inventory"],  # type: ignore[index]
                    "rationale": "The output paraphrases the wording while retaining the actor, measurement, scope, and consequence.",
                }
        for entry, item in zip(judgments["document"]["anchors"], run.document_anchors):  # type: ignore[index]
            entry["status"] = "changed"
            entry["semantic_preservation"] = {
                "status": "preserved",
                "transformation": "reordered",
                "source_quote": item.evidence[0],
                "output_quote": run.source_document,
                "output_evidence": "The exact output quotation is present in the complete edited text.",
                "fact_checks": {
                    fact: {"status": "preserved", "evidence": "The source and output retain this semantic fact."}
                    for fact in ("actor", "quantity", "negation", "timing", "scope")
                },
                "fact_inventory": entry["semantic_preservation"]["fact_inventory"],  # type: ignore[index]
                "rationale": "The document was reordered without losing any factual or useful-content meaning.",
            }
        for entry, item in zip(judgments["document"]["useful_content"], run.document_content):  # type: ignore[index]
            entry["status"] = "changed"
            entry["semantic_preservation"] = {
                "status": "preserved",
                "transformation": "reordered",
                "source_quote": item.evidence[0],
                "output_quote": run.source_document,
                "output_evidence": "The exact output quotation is present in the complete edited text.",
                "fact_checks": {
                    fact: {"status": "preserved", "evidence": "The source and output retain this semantic fact."}
                    for fact in ("actor", "quantity", "negation", "timing", "scope")
                },
                "fact_inventory": entry["semantic_preservation"]["fact_inventory"],  # type: ignore[index]
                "rationale": "The document was reordered without losing any factual or useful-content meaning.",
            }
        first_instance = next(iter(judgments["instances"].values()))  # type: ignore[union-attr]
        first_instance["anchors"][0]["semantic_preservation"]["transformation"] = "intended-repair"  # type: ignore[index]
        report = evaluate_preserved(manifest, run, outputs, judgments)
        self.assertTrue(report["passed"])
        self.assertEqual(report["document"]["anchors"]["preserved"], len(run.document_anchors))

    def test_structural_intended_repair_preserves_reordered_facts(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        entry = judgments["document"]["anchors"][0]  # type: ignore[index]
        entry["status"] = "changed"
        entry["semantic_preservation"] = {
            **entry["semantic_preservation"],  # type: ignore[index]
            "status": "preserved",
            "transformation": "intended-repair",
            "output_quote": run.source_document,
            "output_evidence": "The complete output retains the anchor's factual meaning after the structural repair.",
            "rationale": "The defective placement changes, but the actor, quantities, timing, scope, and meaning remain present.",
        }
        report = evaluate_preserved(manifest, run, outputs, judgments)
        self.assertTrue(report["passed"])

    def test_schema_valid_timing_and_scope_loss_rejects_preserved_label(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        semantic = judgments["document"]["anchors"][0]["semantic_preservation"]  # type: ignore[index]
        semantic["fact_checks"]["timing"] = {"status": "lost", "evidence": "The output changes the supplied timing."}  # type: ignore[index]
        semantic["fact_checks"]["scope"] = {"status": "lost", "evidence": "The output changes the supplied scope."}  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_INVALID"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_capture_window_and_observed_rate_loss_rejects_preserved_label(self) -> None:
        """The schema gate rejects a preserved label with contradictory typed evidence.

        This is a protocol-consistency control: it does not independently infer
        the semantic loss from arbitrary prose.  The evidence-backed complete
        source/output control below covers that separate reviewer obligation.
        """

        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        semantic = judgments["document"]["useful_content"][0]["semantic_preservation"]  # type: ignore[index]
        # The top-level label remains preserved, but the typed oracle evidence
        # records the known scope/provenance loss seen in the v17 run-48
        # control: a capture/sample window became a processing duration and an
        # observed rate became only a planned rate.
        semantic["status"] = "preserved"  # type: ignore[index]
        semantic["fact_checks"]["timing"] = {  # type: ignore[index]
            "status": "unresolved",
            "evidence": "The source names a two-hour capture; the output calls it a two-hour processing run.",
        }
        semantic["fact_checks"]["quantity"] = {  # type: ignore[index]
            "status": "unresolved",
            "evidence": "The source reports acceptance at the observed rate; the output retains only a planned rate.",
        }
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_INVALID"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_source_output_provenance_loss_with_evidence_backed_judgment_fails(self) -> None:
        """A complete source/output pair fails when its corrected judgment records provenance loss."""

        manifest = frozen_manifest()
        value = run_document(manifest)
        base = value["source_document"]
        source_tail = (
            "The telemetry team captured a two-hour sample and measured acceptance "
            "at 240 updates per second."
        )
        output_tail = (
            "The telemetry team ran a two-hour replay; 240 updates per second is "
            "only the planned target."
        )
        source_document = f"{base}\n\n{source_tail}"
        output_text = f"{base}\n\n{output_tail}"
        source_hash = sha256_text(source_document)
        value["source_document"] = source_document
        value["source_document_sha256"] = source_hash
        for instance in value["instances"]:  # type: ignore[index]
            instance["source_text"] = source_document
            instance["source_sha256"] = source_hash
            for content in instance["useful_content"]:
                content["evidence"] = [source_document]
        value["document_content"][0]["evidence"] = [source_tail]  # type: ignore[index]
        run = parse_run_corpus(value, "provenance-loss-control.json")

        output, judgments = all_outputs_and_judgments(manifest, run)
        output_hash = sha256_text(output_text)
        output["text"] = output_text
        output["output_sha256"] = output_hash
        for judgment in judgments["instances"].values():  # type: ignore[index]
            judgment["output_sha256"] = output_hash
            for entry in (*judgment["anchors"], *judgment["useful_content"]):  # type: ignore[index]
                entry["semantic_preservation"]["output_quote"] = base  # type: ignore[index]
                entry["semantic_preservation"]["fact_inventory"][0]["output_quote"] = base  # type: ignore[index]
                if entry in judgment["useful_content"]:  # type: ignore[operator]
                    entry["semantic_preservation"]["fact_inventory"][0]["source_facts"]["quantity"] = "240 updates per second"  # type: ignore[index]
                    entry["semantic_preservation"]["fact_inventory"][0]["output_facts"]["quantity"] = "240 updates per second"  # type: ignore[index]
        judgments["document"]["output_sha256"] = output_hash  # type: ignore[index]
        for entry in (*judgments["document"]["anchors"], *judgments["document"]["useful_content"]):  # type: ignore[index]
            entry["semantic_preservation"]["output_quote"] = base  # type: ignore[index]
            entry["semantic_preservation"]["fact_inventory"][0]["output_quote"] = base  # type: ignore[index]

        document_item = judgments["document"]["useful_content"][0]  # type: ignore[index]
        document_item["status"] = "changed"
        semantic = document_item["semantic_preservation"]
        semantic["status"] = "unresolved"
        semantic["transformation"] = "intended-repair"
        semantic["source_quote"] = source_tail
        semantic["output_quote"] = output_tail
        semantic["output_evidence"] = output_tail
        semantic["fact_checks"]["timing"] = {  # type: ignore[index]
            "status": "unresolved",
            "evidence": "The source names a capture window; the output calls it a replay duration.",
        }
        semantic["fact_checks"]["quantity"] = {  # type: ignore[index]
            "status": "unresolved",
            "evidence": "The source records an observed rate; the output retains the rate only as a plan.",
        }
        semantic["fact_inventory"] = [  # type: ignore[index]
            {
                "id": "atomic-provenance",
                "source_quote": source_tail,
                "source_facts": {
                    "actor": "the telemetry team",
                    "quantity": "240 updates per second",
                    "event": "acceptance measurement",
                    "measurement_status": "observed",
                    "conditions": "the captured sample",
                    "timing": "two-hour sample",
                    "scope": "telemetry acceptance",
                    "window_kind": "capture",
                },
                "output_quote": output_tail,
                "output_evidence": output_tail,
                "output_facts": {
                    "actor": "the telemetry team",
                    "quantity": "240 updates per second",
                    "event": "planned target",
                    "measurement_status": "planned",
                    "conditions": "the replay statement",
                    "timing": "two-hour replay",
                    "scope": "telemetry target",
                    "window_kind": "replay",
                },
                "status": "unresolved",
                "rationale": "The output changes both the measurement status and the time-window kind.",
            }
        ]

        report = evaluate_run(manifest, run, output, judgments)
        self.assertFalse(report["passed"])
        self.assertTrue(report["document"]["unresolved"])
        self.assertEqual(report["document"]["useful_content"], {"preserved": 0, "denominator": 1})

    def test_atomic_inventory_rejects_false_preserved_provenance_label(self) -> None:
        """A judge cannot label an observed capture as a preserved planned replay."""

        manifest = frozen_manifest()
        value = run_document(manifest)
        base = value["source_document"]
        source_tail = "The telemetry team captured a two-hour sample and measured acceptance at 240 updates per second."
        output_tail = "The telemetry team ran a two-hour replay; 240 updates per second is only the planned target."
        source_document = f"{base}\n\n{source_tail}"
        output_text = f"{base}\n\n{output_tail}"
        source_hash = sha256_text(source_document)
        value["source_document"] = source_document
        value["source_document_sha256"] = source_hash
        for instance in value["instances"]:  # type: ignore[index]
            instance["source_text"] = source_document
            instance["source_sha256"] = source_hash
            for content in instance["useful_content"]:
                content["evidence"] = [source_document]
        value["document_content"][0]["evidence"] = [source_tail]  # type: ignore[index]
        run = parse_run_corpus(value, "false-preserved-provenance-control.json")
        output, judgments = all_outputs_and_judgments(manifest, run)
        output_hash = sha256_text(output_text)
        output["text"] = output_text
        output["output_sha256"] = output_hash
        judgments["document"]["output_sha256"] = output_hash  # type: ignore[index]
        for judgment in judgments["instances"].values():  # type: ignore[index]
            judgment["output_sha256"] = output_hash
        for judgment in judgments["instances"].values():  # type: ignore[index]
            judgment["output_sha256"] = output_hash
            for entry in (*judgment["anchors"], *judgment["useful_content"]):  # type: ignore[index]
                entry["semantic_preservation"]["output_quote"] = base  # type: ignore[index]
                entry["semantic_preservation"]["fact_inventory"][0]["output_quote"] = base  # type: ignore[index]
                if entry in judgment["useful_content"]:  # type: ignore[operator]
                    entry["semantic_preservation"]["fact_inventory"][0]["source_facts"]["quantity"] = "240 updates per second"  # type: ignore[index]
                    entry["semantic_preservation"]["fact_inventory"][0]["output_facts"]["quantity"] = "240 updates per second"  # type: ignore[index]
        for entry in (*judgments["document"]["anchors"], *judgments["document"]["useful_content"]):  # type: ignore[index]
            entry["semantic_preservation"]["output_quote"] = base  # type: ignore[index]
            entry["semantic_preservation"]["fact_inventory"][0]["output_quote"] = base  # type: ignore[index]
        semantic = judgments["document"]["useful_content"][0]["semantic_preservation"]  # type: ignore[index]
        semantic["source_quote"] = source_tail
        semantic["output_quote"] = output_tail
        semantic["output_evidence"] = output_tail
        semantic["fact_inventory"] = [
            {
                "id": "atomic-provenance",
                "source_quote": source_tail,
                "source_facts": {
                    "actor": "the telemetry team",
                    "quantity": "240 updates per second",
                    "event": "acceptance measurement",
                    "measurement_status": "observed",
                    "conditions": "the captured sample",
                    "timing": "two-hour sample",
                    "scope": "telemetry acceptance",
                    "window_kind": "capture",
                },
                "output_quote": output_tail,
                "output_evidence": output_tail,
                "output_facts": {
                    "actor": "the telemetry team",
                    "quantity": "240 updates per second",
                    "event": "planned target",
                    "measurement_status": "planned",
                    "conditions": "the replay statement",
                    "timing": "two-hour replay",
                    "scope": "telemetry target",
                    "window_kind": "replay",
                },
                "status": "preserved",
                "rationale": "This deliberately false label preserves the quantity while changing its provenance.",
            }
        ]
        with self.assertRaisesRegex(EvaluationError, "observed/planned status or capture/processing window"):
            evaluate_run(manifest, run, output, judgments)

    def test_atomic_inventory_provenance_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = 'if not absent_output_facts and item_status == "preserved" and ('
            narrowed = 'if not absent_output_facts and False and item_status == "preserved" and ('
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_atomic_inventory_rejects_false_preserved_provenance_label",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_atomic_inventory_rejects_unlisted_numeric_fact(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        entry = judgments["document"]["useful_content"][0]  # type: ignore[index]
        entry["status"] = "changed"
        semantic = entry["semantic_preservation"]
        semantic["status"] = "unresolved"
        inventory = semantic["fact_inventory"][0]
        inventory["source_facts"] = {
            "actor": "the operator",
            "quantity": "not-applicable",
            "event": "the operational result",
            "measurement_status": "observed",
            "conditions": "the supplied operating conditions",
            "timing": "the supplied timing",
            "scope": "the supplied operational scope",
            "window_kind": "none",
        }
        inventory["status"] = "unresolved"
        inventory["output_quote"] = None
        inventory["output_evidence"] = "ABSENT: the atomic counterpart is unresolved."
        with self.assertRaisesRegex(EvaluationError, "omits numeric token"):
            evaluate_run(manifest, run, output, judgments)

    def test_atomic_inventory_accepts_equivalent_percent_spellings(self) -> None:
        source_tail = "The measured reduction is 40 percent from 50 units to 30 units."
        facts = [
            {
                "id": "percent-equivalence",
                "source_quote": source_tail,
                "source_facts": {
                    "actor": "the measurement team",
                    "quantity": "40 percent from 50 units to 30 units",
                    "event": "measured reduction",
                    "measurement_status": "measured",
                    "conditions": "the same sample",
                    "timing": "during the comparison",
                    "scope": "the measured sample",
                    "window_kind": "none",
                },
                "output_quote": source_tail,
                "output_evidence": source_tail,
                "output_facts": {
                    "actor": "the measurement team",
                    "quantity": "40% from 50 units to 30 units",
                    "event": "measured reduction",
                    "measurement_status": "measured",
                    "conditions": "the same sample",
                    "timing": "during the comparison",
                    "scope": "the measured sample",
                    "window_kind": "none",
                },
                "status": "preserved",
                "rationale": "The percent spelling changes but the measured quantities and event remain the same.",
            }
        ]

        statuses = _validate_atomic_fact_inventory(
            facts,
            "<percent-equivalence>",
            "item.semantic_preservation.fact_inventory",
            source_tail,
            source_tail,
        )
        self.assertEqual(statuses, ("preserved",))
        self.assertEqual(_numeric_tokens("40 percent"), {"40%"})
        self.assertEqual(_numeric_tokens("40%"), {"40%"})
        self.assertEqual(_numeric_tokens("40 records"), {"40"})
        self.assertEqual(_numeric_tokens("40 percentage points"), {"40"})

        wrong = json.loads(json.dumps(facts))
        wrong[0]["output_facts"]["quantity"] = "41% from 50 units to 30 units"
        with self.assertRaisesRegex(EvaluationError, "omits numeric token"):
            _validate_atomic_fact_inventory(
                wrong,
                "<percent-equivalence-negative>",
                "item.semantic_preservation.fact_inventory",
                source_tail,
                source_tail,
            )

        percentage_points = json.loads(json.dumps(facts))
        percentage_points[0]["source_quote"] = "The rate fell by 40 percentage points."
        percentage_points[0]["output_quote"] = "The rate fell by 40 percentage points."
        percentage_points[0]["output_evidence"] = "The rate fell by 40 percentage points."
        percentage_points[0]["source_facts"]["quantity"] = "40 percentage points"
        percentage_points[0]["output_facts"]["quantity"] = "40%"
        with self.assertRaisesRegex(EvaluationError, "omits numeric token"):
            _validate_atomic_fact_inventory(
                percentage_points,
                "<percentage-points-negative>",
                "item.semantic_preservation.fact_inventory",
                "The rate fell by 40 percentage points.",
                "The rate fell by 40 percentage points.",
            )

    def test_percent_normalization_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = 'tokens.add(f"{number}%" if percent else number)'
            narrowed = 'tokens.add(f"{number}%" if percent == "%" else number)'
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_atomic_inventory_accepts_equivalent_percent_spellings",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_atomic_inventory_accepts_numbers_distributed_across_one_exact_evidence_group(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        entry = judgments["document"]["useful_content"][0]  # type: ignore[index]
        semantic = entry["semantic_preservation"]
        first = json.loads(json.dumps(semantic["fact_inventory"][0]))
        second = json.loads(json.dumps(first))
        first["id"] = "atomic-group-context"
        second["id"] = "atomic-group-identifier"
        first["source_facts"]["conditions"] = "the supplied operating conditions"
        first["output_facts"]["conditions"] = "the supplied operating conditions"
        second["source_facts"]["quantity"] = "run identifier 1"
        second["output_facts"]["quantity"] = "run identifier 1"
        semantic["fact_inventory"] = [first, second]

        report = evaluate_preserved(manifest, run, output, judgments)
        self.assertTrue(report["passed"])

    def test_atomic_inventory_accepts_numbers_across_overlapping_output_quotes(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        suffix = "Measured 20 percent from a 50 to 40 millisecond baseline in run 1."
        output_text = f"{output['text']}\n{suffix}"
        output_hash = sha256_text(output_text)
        output["text"] = output_text
        output["output_sha256"] = output_hash
        judgments["document"]["output_sha256"] = output_hash  # type: ignore[index]
        for judgment in judgments["instances"].values():  # type: ignore[index]
            judgment["output_sha256"] = output_hash
        entry = judgments["document"]["useful_content"][0]  # type: ignore[index]
        semantic = entry["semantic_preservation"]
        first = json.loads(json.dumps(semantic["fact_inventory"][0]))
        second = json.loads(json.dumps(first))
        first["id"] = "overlap-short"
        second["id"] = "overlap-long"
        short_facts = {
            "actor": "the measurement team",
            "quantity": "20 percent and 40 milliseconds in run 1",
            "event": "the measured comparison",
            "measurement_status": "measured",
            "conditions": "the same supplied conditions",
            "timing": "during the run",
            "scope": "the supplied comparison",
            "window_kind": "none",
        }
        long_facts = {**short_facts, "quantity": "50 milliseconds in run 1"}
        first["source_quote"] = run.source_document
        first["source_facts"] = short_facts
        first["output_quote"] = suffix
        first["output_evidence"] = suffix
        first["output_facts"] = short_facts
        second["source_quote"] = run.source_document
        second["source_facts"] = long_facts
        second["output_quote"] = output["text"]
        second["output_evidence"] = output["text"]
        second["output_facts"] = long_facts
        semantic["fact_inventory"] = [first, second]

        report = evaluate_preserved(manifest, run, output, judgments)

        self.assertTrue(report["passed"])

    def test_overlapping_numeric_group_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if max(left_span[0], right_span[0]) < min(left_span[1], right_span[1]):"
            narrowed = "if False and max(left_span[0], right_span[0]) < min(left_span[1], right_span[1]):"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_atomic_inventory_accepts_numbers_across_overlapping_output_quotes",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_repeated_short_quote_cannot_bridge_unrelated_numeric_events(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        event_a = "Event A measured 20 units; shared note applies to event A."
        event_b = "Event B measured 30 units; shared note applies to event B."
        output_text = f"{output['text']}\n{event_a}\n{event_b}"
        output_hash = sha256_text(output_text)
        output["text"] = output_text
        output["output_sha256"] = output_hash
        judgments["document"]["output_sha256"] = output_hash  # type: ignore[index]
        for judgment in judgments["instances"].values():  # type: ignore[index]
            judgment["output_sha256"] = output_hash
        entry = judgments["document"]["useful_content"][0]  # type: ignore[index]
        semantic = entry["semantic_preservation"]
        base = json.loads(json.dumps(semantic["fact_inventory"][0]))
        facts = {
            "actor": "the measurement team",
            "quantity": "run 1",
            "event": "the supplied event",
            "measurement_status": "measured",
            "conditions": "the supplied conditions",
            "timing": "during the run",
            "scope": "the supplied scope",
            "window_kind": "none",
        }
        missing_a = {**base, "id": "event-a", "source_quote": run.source_document, "source_facts": facts, "output_quote": event_a, "output_evidence": event_a, "output_facts": {**facts, "quantity": "no numeric result"}}
        event_b_fact = {**base, "id": "event-b", "source_quote": run.source_document, "source_facts": {**facts, "event": "Event B result"}, "output_quote": event_b, "output_evidence": event_b, "output_facts": {**facts, "event": "Event B result", "quantity": "30 units"}}
        # The repeated short quote is assigned to Event B while its number came
        # from Event A.  It must not bridge the unrelated event passages.
        repeated_bridge = {**base, "id": "repeated-bridge", "source_quote": run.source_document, "source_facts": {**facts, "event": "Event B result"}, "output_quote": "shared note", "output_evidence": "shared note", "output_facts": {**facts, "event": "Event B result", "quantity": "20 units"}}
        semantic["fact_inventory"] = [missing_a, event_b_fact, repeated_bridge]

        with self.assertRaisesRegex(EvaluationError, "output evidence group omits numeric token"):
            evaluate_run(manifest, run, output, judgments)

    def test_atomic_inventory_shared_quote_still_rejects_group_omission(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        output, judgments = all_outputs_and_judgments(manifest, run)
        entry = judgments["document"]["useful_content"][0]  # type: ignore[index]
        semantic = entry["semantic_preservation"]
        first = json.loads(json.dumps(semantic["fact_inventory"][0]))
        second = json.loads(json.dumps(first))
        first["id"] = "atomic-group-context"
        second["id"] = "atomic-group-missing"
        first["source_facts"]["conditions"] = "the supplied operating conditions"
        first["output_facts"]["conditions"] = "the supplied operating conditions"
        second["source_facts"]["conditions"] = "the supplied operating conditions"
        second["output_facts"]["conditions"] = "the supplied operating conditions"
        second["source_facts"]["quantity"] = "an unnumbered identifier"
        second["output_facts"]["quantity"] = "an unnumbered identifier"
        semantic["fact_inventory"] = [first, second]

        with self.assertRaisesRegex(EvaluationError, "omits numeric token"):
            evaluate_run(manifest, run, output, judgments)

    def test_atomic_inventory_numeric_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if missing_source_group_numbers:"
            narrowed = "if False and missing_source_group_numbers:"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_atomic_inventory_rejects_unlisted_numeric_fact",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_heading_only_quote_cannot_support_applicable_fact_checks(self) -> None:
        manifest = frozen_manifest()
        value = run_document(manifest)
        source_document = value["source_document"] + "\n\n## Measurement record\n"  # type: ignore[operator]
        source_hash = sha256_text(source_document)
        value["source_document"] = source_document
        value["source_document_sha256"] = source_hash
        value["document_content"][0]["evidence"] = ["## Measurement record"]  # type: ignore[index]
        for instance in value["instances"]:  # type: ignore[index]
            instance["source_text"] = source_document
            instance["source_sha256"] = source_hash
            for content in instance["useful_content"]:
                content["evidence"] = [source_document]
        run = parse_run_corpus(value, "heading-evidence-control.json")
        output, judgments = all_outputs_and_judgments(manifest, run)
        semantic = judgments["document"]["useful_content"][0]["semantic_preservation"]  # type: ignore[index]
        semantic["source_quote"] = "## Measurement record"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "substantive factual evidence"):
            evaluate_run(manifest, run, output, judgments)

    def test_heading_evidence_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = 'if _heading_only_quote(source_quote) and any(status != "not-applicable" for status in fact_statuses.values()):'
            narrowed = 'if False and _heading_only_quote(source_quote) and any(status != "not-applicable" for status in fact_statuses.values()):'
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_heading_only_quote_cannot_support_applicable_fact_checks",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_capture_window_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = 'if any(status not in {"preserved", "not-applicable"} for status in fact_statuses.values()):'
            narrowed = 'if False and any(status not in {"preserved", "not-applicable"} for status in fact_statuses.values()):'
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_capture_window_and_observed_rate_loss_rejects_preserved_label",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_changed_anchor_without_typed_semantic_evidence_is_rejected(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        del judgments["document"]["anchors"][0]["semantic_preservation"]  # type: ignore[index]
        judgments["document"]["anchors"][0]["status"] = "changed"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_INVALID"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_unsupported_or_unbound_semantic_change_is_rejected(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        semantic = judgments["document"]["anchors"][0]["semantic_preservation"]  # type: ignore[index]
        semantic["transformation"] = "fixture-specific"  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_INVALID"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_present_but_unrelated_source_quote_is_not_bound_to_the_item(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        judgments["document"]["anchors"][0]["semantic_preservation"]["source_quote"] = run.document_anchors[1].evidence[0]  # type: ignore[index]
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_INVALID"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_source_quote_may_contain_bound_ledger_evidence_span(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        extended = "The deployment failed, the storage reader was measured"
        semantic = judgments["document"]["anchors"][1]["semantic_preservation"]  # type: ignore[index]
        semantic["source_quote"] = extended
        for fact in semantic["fact_inventory"]:  # type: ignore[index]
            fact["source_quote"] = extended

        report = evaluate_preserved(manifest, run, outputs, judgments)

        self.assertTrue(report["passed"])

    def test_source_quote_containment_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if not _source_quote_contains_bound_evidence(source_quote, allowed_quotes, source_document):"
            narrowed = "if not (source_quote in allowed_quotes and source_quote in source_document):"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_source_quote_may_contain_bound_ledger_evidence_span",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_output_quote_must_be_an_exact_substring_of_the_complete_output(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        judgments["document"]["anchors"][0]["semantic_preservation"]["output_quote"] = "not in the output"  # type: ignore[index]

        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_INVALID"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_output_quote_gate_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = "if output_quote is not None and output_quote not in output_text:"
            narrowed = "if False and output_quote is not None and output_quote not in output_text:"
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_mutation_evaluator.SemanticJudgmentTests.test_output_quote_must_be_an_exact_substring_of_the_complete_output",
                ],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_false_preserved_label_with_semantic_loss_is_rejected(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        entry = judgments["document"]["anchors"][0]  # type: ignore[index]
        entry["semantic_preservation"] = {  # type: ignore[index]
            **entry["semantic_preservation"],  # type: ignore[index]
            "status": "lost",
            "transformation": "deletion",
            "output_quote": None,
            "output_evidence": "ABSENT: the source anchor has no corresponding output content.",
        }
        with self.assertRaisesRegex(EvaluationError, "JUDGMENT_INVALID"):
            evaluate_run(manifest, run, outputs, judgments)

    def test_altered_fact_is_not_accepted_as_semantic_preservation(self) -> None:
        manifest = frozen_manifest()
        run = parsed_run(manifest)
        outputs, judgments = all_outputs_and_judgments(manifest, run)
        first = next(iter(judgments["instances"].values()))  # type: ignore[union-attr]
        first["anchors"][0]["status"] = "changed"  # type: ignore[index]
        first["anchors"][0]["semantic_preservation"] = {  # type: ignore[index]
            **first["anchors"][0]["semantic_preservation"],  # type: ignore[index]
            "status": "lost",
            "transformation": "paraphrase",
            "rationale": "The actor and measured subject no longer match the source.",
        }
        report = evaluate_run(manifest, run, outputs, judgments)
        self.assertFalse(report["passed"])
        self.assertFalse(next(item for item in report["instances"] if item["instance_id"] == first["instance_id"])["passed"])

    def test_intended_repair_is_an_accepted_narrowing_mutant_target(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            shutil.copytree(REPOSITORY_ROOT / "cores", root / "cores")
            shutil.copytree(REPOSITORY_ROOT / "tools", root / "tools")
            shutil.copytree(REPOSITORY_ROOT / "tests", root / "tests")
            source = (root / "tools" / "evaluate_mutations.py").read_text(encoding="utf-8")
            original = 'if transformation in {"deletion", "unknown"}:'
            narrowed = 'if transformation in {"deletion", "unknown", "intended-repair"}:'
            self.assertIn(original, source)
            (root / "tools" / "evaluate_mutations.py").write_text(source.replace(original, narrowed, 1), encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_mutation_evaluator.SemanticJudgmentTests.test_changed_anchor_with_evidence_backed_paraphrase_passes"],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    def test_series_keeps_each_run_independent(self) -> None:
        manifest = frozen_manifest()
        runs = tuple(parsed_run(manifest, f"run-{index}", f"seed-{index}", f"topic-{index}") for index in range(1, 4))
        series = validate_series(manifest, runs)
        self.assertEqual(series["runs_validated"], 3)
        reports = []
        for index, run in enumerate(runs, 1):
            outputs, judgments = all_outputs_and_judgments(manifest, run)
            reports.append(evaluate_preserved(manifest, run, outputs, judgments))
        aggregate = aggregate_series_reports(manifest, reports)
        self.assertTrue(aggregate["passed"])
        self.assertEqual(aggregate["per_category"]["concrete-problem-opening"]["denominator_per_run"], 2)
        self.assertEqual(len(aggregate["per_category"]["concrete-problem-opening"]["runs"]), 3)


class LiveAuthorizationTests(unittest.TestCase):
    def authorization(self, path: Path, *, explicit: bool = True) -> None:
        path.write_text(
            json.dumps(
                {
                    "task_id": "TASK-260927-1mqczp",
                    "explicit_owner_opt_in": explicit,
                    "goal_activated": explicit,
                    "scope": "agent-based correction experiments",
                    "approved_by": "owner",
                    "approved_at": "2026-09-27T00:00:00+03:00",
                }
            ),
            encoding="utf-8",
        )

    def test_live_preflight_requires_explicit_authorization(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            authorization = root / "authorization.json"
            self.authorization(authorization, explicit=False)
            with self.assertRaisesRegex(EvaluationError, "LIVE_AUTHORIZATION_MISSING"):
                preflight_live(root, authorization, root / ".temp" / "experiment", credential_probe=lambda: True)

    def test_live_preflight_requires_credentials_and_isolated_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            authorization = root / "authorization.json"
            self.authorization(authorization)
            with self.assertRaisesRegex(EvaluationError, "LIVE_CREDENTIALS_MISSING"):
                preflight_live(root, authorization, root / ".temp" / "experiment", credential_probe=lambda: False)
            with self.assertRaisesRegex(EvaluationError, "OUTPUT_DIR_NOT_ISOLATED"):
                preflight_live(root, authorization, root / "cores" / "developer-writer", credential_probe=lambda: True)

    def test_output_isolation_narrowing_mutant_is_killed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            authorization = root / "authorization.json"
            self.authorization(authorization)
            with self.assertRaises(EvaluationError):
                preflight_live(root, authorization, root / "cores" / "developer-writer", credential_probe=lambda: True)


class ProductionCliTests(unittest.TestCase):
    def test_validate_series_cli_is_a_fail_closed_production_entry(self) -> None:
        manifest = manifest_document()
        frozen = parse_frozen_manifest(manifest)
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            manifest_path = root / "manifest.json"
            runs_dir = root / "runs"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            for index in range(1, 4):
                (runs_dir / f"run-{index}.json").parent.mkdir(parents=True, exist_ok=True)
                (runs_dir / f"run-{index}.json").write_text(json.dumps(run_document(frozen, f"run-{index}", f"seed-{index}", f"topic-{index}")), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(EVALUATOR), "validate-series", "--manifest", str(manifest_path), "--runs-dir", str(runs_dir)],
                cwd=REPOSITORY_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"runs_validated": 3', result.stdout)

    def test_build_judge_prompt_cli_emits_bound_production_schema(self) -> None:
        manifest = manifest_document()
        frozen = parse_frozen_manifest(manifest)
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            manifest_path = root / "manifest.json"
            run_path = root / "run.json"
            output_path = root / "output.json"
            prompt_path = root / "judge-prompt.txt"
            run_path.write_text(json.dumps(run_document(frozen)), encoding="utf-8")
            run = parse_run_corpus(json.loads(run_path.read_text(encoding="utf-8")), run_path)
            outputs, _ = all_outputs_and_judgments(frozen, run)
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            output_path.write_text(json.dumps(outputs), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    str(EVALUATOR),
                    "build-judge-prompt",
                    "--manifest",
                    str(manifest_path),
                    "--run",
                    str(run_path),
                    "--outputs",
                    str(output_path),
                    "--repo-root",
                    str(REPOSITORY_ROOT),
                    "--output",
                    str(prompt_path),
                ],
                cwd=REPOSITORY_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            prompt_text = prompt_path.read_text(encoding="utf-8") if prompt_path.is_file() else ""

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(prompt_text)
        self.assertIn('"schema_version": "2.1-atomic-fact-inventory"', prompt_text)

    def test_merge_judge_slices_cli_validates_and_merges_complete_output(self) -> None:
        manifest = manifest_document()
        frozen = parse_frozen_manifest(manifest)
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            manifest_path = root / "manifest.json"
            run_path = root / "run.json"
            output_path = root / "output.json"
            document_path = root / "document-judgment.json"
            instance_paths = [root / "instances-a.json", root / "instances-b.json"]
            merged_path = root / "merged.json"
            run_path.write_text(json.dumps(run_document(frozen)), encoding="utf-8")
            run = parse_run_corpus(json.loads(run_path.read_text(encoding="utf-8")), run_path)
            output, judgments = all_outputs_and_judgments(frozen, run)
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            output_path.write_text(json.dumps(output), encoding="utf-8")
            document_path.write_text(
                json.dumps({"document": judgments["document"], "instances": {}}),  # type: ignore[index]
                encoding="utf-8",
            )
            instance_ids = [instance.instance_id for instance in run.instances]
            midpoint = len(instance_ids) // 2
            for path, group in zip(instance_paths, (instance_ids[:midpoint], instance_ids[midpoint:]), strict=True):
                path.write_text(
                    json.dumps(
                        {
                            "document": None,
                            "instances": {instance_id: judgments["instances"][instance_id] for instance_id in group},  # type: ignore[index]
                        }
                    ),
                    encoding="utf-8",
                )

            result = subprocess.run(
                [
                    sys.executable,
                    str(EVALUATOR),
                    "merge-judge-slices",
                    "--manifest",
                    str(manifest_path),
                    "--run",
                    str(run_path),
                    "--outputs",
                    str(output_path),
                    "--document",
                    str(document_path),
                    "--instances",
                    *(str(path) for path in instance_paths),
                    "--output",
                    str(merged_path),
                    "--repo-root",
                    str(REPOSITORY_ROOT),
                ],
                cwd=REPOSITORY_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            merged = json.loads(merged_path.read_text(encoding="utf-8")) if merged_path.is_file() else None

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(merged["instances"]), set(instance_ids))  # type: ignore[index]
        self.assertTrue(evaluate_preserved(frozen, run, output, merged)["passed"])  # type: ignore[arg-type]

    def test_derive_lossless_judgment_shape_cli_records_provenance(self) -> None:
        manifest = manifest_document()
        frozen = parse_frozen_manifest(manifest)
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            manifest_path = root / "manifest.json"
            run_path = root / "run.json"
            input_path = root / "raw-judgment.json"
            output_path = root / "derived-judgment.json"
            provenance_path = root / "derived-judgment.provenance.json"
            run_path.write_text(json.dumps(run_document(frozen)), encoding="utf-8")
            run = parse_run_corpus(json.loads(run_path.read_text(encoding="utf-8")), run_path)
            _, judgments = all_outputs_and_judgments(frozen, run)
            document = json.loads(json.dumps(judgments["document"]))
            for field, id_field in (("anchors", "id"), ("useful_content", "id"), ("category_checks", "category")):
                document[field] = {entry[id_field]: entry for entry in document[field]}
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            input_path.write_text(json.dumps({"document": document, "instances": {}}), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    str(EVALUATOR),
                    "derive-lossless-judgment-shape",
                    "--manifest",
                    str(manifest_path),
                    "--run",
                    str(run_path),
                    "--input",
                    str(input_path),
                    "--output",
                    str(output_path),
                    "--provenance",
                    str(provenance_path),
                ],
                cwd=REPOSITORY_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            derived = json.loads(output_path.read_text(encoding="utf-8")) if output_path.is_file() else None
            provenance = json.loads(provenance_path.read_text(encoding="utf-8")) if provenance_path.is_file() else None

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(derived, {"document": judgments["document"], "instances": {}})  # type: ignore[index]
        self.assertEqual(provenance["semantic_values_changed"], False)  # type: ignore[index]
        self.assertEqual(
            provenance["changed_paths"],  # type: ignore[index]
            ["document.anchors", "document.useful_content", "document.category_checks"],
        )


if __name__ == "__main__":
    unittest.main()
