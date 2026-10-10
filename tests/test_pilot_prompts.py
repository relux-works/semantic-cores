"""Offline tests for the pilot v1.3 prompt templates and evidence binding (tools/pilot_prompts.py).

Every text, response and label here is a synthetic toy built by the test, not a
study document, a model output or a human judgment. A pass proves the templates
and validator enforce the stated rules on these inputs, not that any verdict is right.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOL = REPOSITORY_ROOT / "tools" / "pilot_prompts.py"
sys.path.insert(0, str(REPOSITORY_ROOT))

from tests.test_corpus_contract import FROZEN_ENV, frozen_dir
from tools import pilot_prompts as pp
from tools.corpus_contract import ContractError

FROZEN = frozen_dir()
FRAME = pp.cc.load_frozen(FROZEN)
EVALUATOR = pp.load_evaluator(FROZEN)
SPEC = pp.pc.load_pilot_spec()
KEYS = set(FRAME["taxonomy"])

BASE = ("# Cache rollout\n\nThe platform team moved the session cache to 3 regions. "
        "Median latency fell from 120 ms to 80 ms over 14 days.\n")
TOY_V = BASE + "Overall it went fine.\n"
TOY_T = BASE + "Users now wait less on login.\n"
OTHER = "# Queue notes\n\nThe queue drained 40 jobs per minute.\n"
UNIT = {"cell": "en-01", "language": "en", "violating_text": TOY_V, "compliant_text": TOY_T,
        "violation_note": "The closing sentence is vague."}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


V_ID, OTHER_ID = pp.document_id(TOY_V, "toy"), pp.document_id(OTHER, "toy")
REGISTRY = {V_ID: TOY_V, OTHER_ID: OTHER}
TARGET = pp.target_key(FRAME, "en-01")


def oracle(**changes: object) -> dict[str, object]:
    record = {"document_id": V_ID, "document_sha256": sha(TOY_V), "invariant_key": TARGET, "verdict": "violates",
              "evidence": ["Overall it went fine."], "rationale": "toy"}
    record.update(changes)
    return record


def labels(**changes: object) -> dict[str, object]:
    entries = [{"invariant_key": key, "verdict": "complies", "ambiguous": False, "evidence": []}
               for key in sorted(KEYS)]
    record = {"document_id": V_ID, "document_sha256": sha(TOY_V), "labels": entries}
    record.update(changes)
    return record


def fact(fact_id: str, quote: str, quantity: str, **extra: object) -> dict[str, object]:
    return {"id": fact_id, "source_quote": quote,
            "source_facts": {"actor": "platform team", "quantity": quantity, "event": "cache rollout",
                             "measurement_status": "observed", "conditions": "not-applicable",
                             "timing": "not-applicable", "scope": "session cache", "window_kind": "not-applicable"},
            "rationale": "toy", **extra}


def facts(*entries: dict[str, object]) -> dict[str, object]:
    if not entries:
        entries = (fact("f1", "moved the session cache to 3 regions", "3 regions"),
                   fact("f2", "Median latency fell from 120 ms to 80 ms over 14 days.", "120 ms",
                        numeric_owners=[{"fact_id": "f3", "token": "80"}, {"fact_id": "f4", "token": "14"}]),
                   fact("f3", "to 80 ms", "80 ms"), fact("f4", "over 14 days", "14 days"))
    return {"run_id": V_ID, "source_document_sha256": sha(TOY_V), "facts": list(entries), "rationale": "toy"}


def code(callable_: object, *args: object) -> str:
    try:
        callable_(*args)
    except ContractError as error:
        return error.code
    return "admitted"


def cli(*arguments: object) -> subprocess.CompletedProcess[str]:
    """Drive the production CLI entry point."""

    return subprocess.run([sys.executable, str(TOOL), *(str(a) for a in arguments), "--frozen", FROZEN],
                          cwd=REPOSITORY_ROOT, capture_output=True, text=True, check=False)


class TemplateTests(unittest.TestCase):
    # Claim: every frozen template fits its §7 byte budget, and the editor base is the v1.2 §6.1 prompt.
    def test_budgets_and_editor_base(self) -> None:
        report = pp.check_budgets()
        self.assertTrue(all(row["bytes"] <= row["budget"] for row in report.values()))
        self.assertEqual(pp.EDITOR_BASE.encode(), b"Edit the supplied technical text for the same audience and in "
                         b"the same language. Keep every fact it states. Output only the edited text. Do not "
                         b"mention this instruction or the editing process.")

    # Claim: an over-budget template is refused (negative control for the budget gate).
    def test_over_budget_refused(self) -> None:
        with mock.patch.dict(pp.TEMPLATES, {"oracle/1": "x" * 1501}):
            self.assertEqual(code(pp.check_budgets), "template_over_budget")

    # Claim: the fact prompt states derived_from placement (evaluator 2.3) and numeric_owners for broad spans.
    def test_fact_prompt_states_placement_and_owners(self) -> None:
        prompt = pp.build_prompt(FRAME, EVALUATOR, UNIT, "fact_inventory", "v")
        self.assertIn("derived_from is a key of the fact entry itself", prompt)
        self.assertIn("never inside source_facts", prompt)
        self.assertIn("numeric_owners", prompt)
        self.assertTrue(prompt.startswith(pp.FACT_ADDENDUM + EVALUATOR.SOURCE_FACT_PROMPT))

    # Claim: an evaluator file whose bytes differ from the pinned 2.3 digest is refused.
    def test_edited_evaluator_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy_path = Path(tmp) / pp.EVALUATOR_FILE
            copy_path.write_bytes((FROZEN / pp.EVALUATOR_FILE).read_bytes() + b"\n# edited\n")
            self.assertEqual(code(pp.load_evaluator, Path(tmp)), "evaluator_hash_mismatch")


class BlindContextTests(unittest.TestCase):
    # Claim: L1 and L2 get identical single-text prompts with an opaque ID and none of twin, core, cell or note.
    def test_labeller_contexts_are_isolated_and_blind(self) -> None:
        l1 = pp.build_prompt(FRAME, EVALUATOR, UNIT, "labeller_L1", "v")
        l2 = pp.build_prompt(FRAME, EVALUATOR, UNIT, "labeller_L2", "v")
        self.assertEqual(l1, l2)
        self.assertNotIn(UNIT["cell"], l1)
        self.assertNotIn(UNIT["violation_note"], l1)
        self.assertRegex(l1, r"document_id=doc-[0-9a-f]{12}\n")
        self.assertNotEqual(l1, pp.build_prompt(FRAME, EVALUATOR, UNIT, "labeller_L1", "t"))

    # Claim: the oracle sees only its target rule, never another rule, the core or the cell.
    def test_oracle_sees_target_rule_only(self) -> None:
        prompt = pp.build_prompt(FRAME, EVALUATOR, UNIT, "oracle", "src-v")
        self.assertIn(FRAME["taxonomy"][TARGET]["description"], prompt)
        for key, entry in FRAME["taxonomy"].items():
            if key != TARGET:
                self.assertNotIn(entry["description"], prompt)
        self.assertNotIn((FROZEN / "CORE.md").read_text(), prompt)
        for key, entry in FRAME["taxonomy"].items():
            if key != TARGET:
                unit = dict(UNIT, violating_text=TOY_V + entry["description"])
                self.assertEqual(code(pp.build_prompt, FRAME, EVALUATOR, unit, "oracle", "src-v"),
                                 "blind_context_leak", key)

    # Claim: the output oracle cannot learn the condition: on/off outputs with equal bytes give equal prompts.
    def test_output_oracle_has_no_condition(self) -> None:
        self.assertEqual(pp.build_output_oracle_prompt(FRAME, "en-01", TOY_T),
                         pp.build_output_oracle_prompt(FRAME, "en-01", TOY_T))
        self.assertEqual(code(pp.build_prompt, FRAME, EVALUATOR, UNIT, "oracle", "out-v-on"), "output_text_required")

    # Claim: editor on and off differ only by the delimited core block; outside it no taxonomy key, ID or description.
    # Bound: CORE.md itself restates invariant descriptions, so `on` carries them inside the core block only.
    def test_editor_on_off_identical_but_core(self) -> None:
        on = pp.build_prompt(FRAME, EVALUATOR, UNIT, "editor", "v-on")
        off = pp.build_prompt(FRAME, EVALUATOR, UNIT, "editor", "v-off")
        core = (FROZEN / "CORE.md").read_text()
        self.assertEqual(on.replace(f"\n\nWRITING CORE:\n<<<CORE\n{core}\nCORE>>>", ""), off)
        for key, entry in FRAME["taxonomy"].items():
            self.assertNotIn(key, off)
            self.assertNotIn(entry["id"], off)
            self.assertNotIn(entry["description"], off)

    # Claim: only the four editor slots are admitted; malformed or unknown conditions are refused, not core-off.
    def test_editor_slot_allowlist(self) -> None:
        for slot in ("v-on", "v-off", "t-on", "t-off"):
            self.assertIn("TEXT:", pp.build_prompt(FRAME, EVALUATOR, UNIT, "editor", slot))
        for slot in ("v-maybe", "v-ON", "v-of", "x", "", "v", "t-on-x", "x-on"):
            self.assertEqual(code(pp.build_prompt, FRAME, EVALUATOR, UNIT, "editor", slot), "unknown_slot", slot)

    # Claim: a text that would carry any taxonomy key or ID into the editor is refused, for every invariant.
    def test_editor_taxonomy_leak_refused(self) -> None:
        for key, entry in FRAME["taxonomy"].items():
            for token in (key, entry["id"]):
                unit = dict(UNIT, violating_text=TOY_V + token)
                self.assertEqual(code(pp.build_prompt, FRAME, EVALUATOR, unit, "editor", "v-off"),
                                 "blind_context_leak", token)

    # Claim: a labeller context that would carry the twin or the author note is refused.
    def test_twin_and_note_leaks_refused(self) -> None:
        self.assertIn(TOY_V, pp.build_prompt(FRAME, EVALUATOR, UNIT, "labeller_L1", "v"))
        unit = dict(UNIT, compliant_text=BASE)
        self.assertEqual(code(pp.build_prompt, FRAME, EVALUATOR, unit, "labeller_L1", "v"), "blind_context_leak")
        unit = dict(UNIT, violation_note="Overall it went fine.")
        self.assertEqual(code(pp.build_prompt, FRAME, EVALUATOR, unit, "labeller_L1", "v"), "blind_context_leak")

    # Claim: the author sees the target rule but never the core.
    def test_author_prompt(self) -> None:
        prompt = pp.build_prompt(FRAME, EVALUATOR, UNIT, "author", "author")
        self.assertIn(FRAME["taxonomy"][TARGET]["description"], prompt)
        self.assertNotIn((FROZEN / "CORE.md").read_text(), prompt)


class OracleEvidenceTests(unittest.TestCase):
    def check(self, record: object, target: str = TARGET) -> str:
        return code(pp.validate_oracle, record, REGISTRY, V_ID, target)

    # Claim: a verbatim, unique, non-heading quote bound to the right document and invariant is admitted.
    def test_positive_control(self) -> None:
        self.assertEqual(self.check(oracle()), "admitted")
        self.assertEqual(self.check(oracle(verdict="complies", evidence=[])), "admitted")

    # Claim: missing, paraphrased, whitespace-altered, ambiguous and heading-only spans are refused.
    def test_span_violations(self) -> None:
        self.assertEqual(self.check(oracle(evidence=[])), "evidence_missing")
        self.assertEqual(self.check(oracle(evidence=["overall it went fine."])), "quote_not_in_document")
        self.assertEqual(self.check(oracle(evidence=[" Overall it went fine. "])), "quote_not_in_document")
        self.assertEqual(self.check(oracle(evidence=["ms"])), "quote_ambiguous")
        self.assertEqual(self.check(oracle(evidence=["# Cache rollout"])), "quote_heading_only")
        self.assertEqual(self.check(oracle(evidence=["Overall it went fine.", "Overall it went fine."])),
                         "evidence_duplicate")
        self.assertEqual(self.check(oracle(evidence=[""])), "evidence_type")

    # Claim: a quote whose occurrences overlap ('101' in '10101') is ambiguous; a unique quote there still binds.
    def test_overlapping_quote_ambiguous(self) -> None:
        text = "Build 10101 shipped."
        registry = {"doc-ovl": text}
        record = oracle(document_id="doc-ovl", document_sha256=sha(text), evidence=["101"])
        self.assertEqual(code(pp.validate_oracle, record, registry, "doc-ovl", TARGET), "quote_ambiguous")
        record = oracle(document_id="doc-ovl", document_sha256=sha(text), evidence=["10101"])
        self.assertEqual(code(pp.validate_oracle, record, registry, "doc-ovl", TARGET), "admitted")
        text = "Ran 111 jobs."
        record = oracle(document_id="doc-ovl", document_sha256=sha(text), evidence=["11"])
        self.assertEqual(code(pp.validate_oracle, record, {"doc-ovl": text}, "doc-ovl", TARGET), "quote_ambiguous")

    # Claim: a quote from another document, a wrong/unknown ID or another document's SHA is refused.
    def test_document_binding(self) -> None:
        self.assertEqual(self.check(oracle(evidence=["The queue drained 40 jobs per minute."])),
                         "quote_not_in_document")
        self.assertEqual(self.check(oracle(document_id=OTHER_ID, document_sha256=sha(OTHER))), "wrong_document")
        self.assertEqual(self.check(oracle(document_id="doc-000000000000")), "unknown_document")
        self.assertEqual(self.check(oracle(document_sha256=sha(OTHER))), "document_sha_mismatch")

    # Claim: wrong invariant, unknown verdict, unknown/missing key and wrong types are refused.
    def test_schema(self) -> None:
        other_key = min(KEYS - {TARGET})
        self.assertEqual(self.check(oracle(invariant_key=other_key, verdict="complies", evidence=[])),
                         "wrong_invariant")
        self.assertEqual(self.check(oracle(verdict="maybe")), "verdict_unknown")
        self.assertEqual(self.check(dict(oracle(), extra=1)), "unknown_key")
        record = oracle()
        del record["rationale"]
        self.assertEqual(self.check(record), "missing_key")
        self.assertEqual(self.check(oracle(evidence="Overall it went fine.")), "evidence_type")


class LabelEvidenceTests(unittest.TestCase):
    def check(self, record: object) -> str:
        return code(pp.validate_labels, record, REGISTRY, V_ID, KEYS)

    # Claim: a complete 12-invariant label with bound evidence is admitted.
    def test_positive_control(self) -> None:
        record = labels()
        record["labels"][0].update(verdict="violates", evidence=["Overall it went fine."])
        self.assertEqual(self.check(record), "admitted")

    # Claim: duplicate, missing, unknown invariants, non-boolean ambiguity and unbound violates are refused.
    def test_violations(self) -> None:
        record = labels()
        record["labels"].append(copy.deepcopy(record["labels"][0]))
        self.assertEqual(self.check(record), "duplicate_invariant")
        record = labels()
        record["labels"].pop()
        self.assertEqual(self.check(record), "labels_incomplete")
        record = labels()
        record["labels"][0]["invariant_key"] = "made-up"
        self.assertEqual(self.check(record), "unknown_invariant")
        record = labels()
        record["labels"][0]["ambiguous"] = 1
        self.assertEqual(self.check(record), "evidence_type")
        record = labels()
        record["labels"][0]["verdict"] = "violates"
        self.assertEqual(self.check(record), "evidence_missing")


class FactEvidenceTests(unittest.TestCase):
    def check(self, record: object) -> str:
        return code(pp.validate_facts, record, REGISTRY, V_ID, EVALUATOR)

    # Claim: an inventory whose broad span delegates every unrestated number to a restating sibling is admitted.
    def test_positive_control(self) -> None:
        self.assertEqual(self.check(facts()), "admitted")

    # Claim: a broad span with an unrestated, undelegated number is refused.
    def test_numeric_owner_missing(self) -> None:
        record = facts()
        record["facts"][1]["numeric_owners"] = [{"fact_id": "f3", "token": "80"}]
        self.assertEqual(self.check(record), "numeric_owner_missing")

    # Claim: delegating an own number, to a non-restating sibling, to self or a non-quoted token is refused.
    def test_numeric_owner_invalid(self) -> None:
        for owner in ({"fact_id": "f3", "token": "120"}, {"fact_id": "f1", "token": "80"},
                      {"fact_id": "f2", "token": "80"}, {"fact_id": "f3", "token": "3"},
                      {"fact_id": "nope", "token": "80"}, {"fact_id": "f3", "token": "80 14"}):
            record = facts()
            record["facts"][1]["numeric_owners"] = [owner, {"fact_id": "f4", "token": "14"}]
            self.assertEqual(self.check(record), "numeric_owner_invalid", owner)

    # Claim: a number the span's own facts restate cannot be delegated, even to a sibling that restates it.
    def test_own_number_not_delegable(self) -> None:
        record = facts()
        record["facts"][2]["source_facts"]["quantity"] = "80 ms, down from 120 ms"
        record["facts"][1]["numeric_owners"].append({"fact_id": "f3", "token": "120"})
        self.assertEqual(self.check(record), "numeric_owner_invalid")

    # Claim: a sibling whose quote holds the number but whose facts do not restate it cannot own it.
    def test_owner_must_restate(self) -> None:
        record = facts()
        record["facts"][2]["source_facts"]["quantity"] = "latency target"
        self.assertEqual(self.check(record), "numeric_owner_invalid")

    # Claim: derived_from inside source_facts is refused by name; on a non-derived fact it is refused (evaluator 2.3).
    def test_derived_from_placement(self) -> None:
        record = facts()
        record["facts"][3]["source_facts"]["derived_from"] = ["f1"]
        self.assertEqual(self.check(record), "derived_from_misplaced")
        record = facts()
        record["facts"][3]["derived_from"] = ["f1"]
        self.assertEqual(self.check(record), "derived_from_invalid")

    # Claim: duplicate IDs, unbound quotes, a missing number and binding errors are refused.
    def test_violations(self) -> None:
        record = facts()
        record["facts"][3]["id"] = "f3"
        self.assertEqual(self.check(record), "duplicate_fact")
        record = facts()
        record["facts"][0]["source_quote"] = "moved the cache to 3 regions"
        self.assertEqual(self.check(record), "quote_not_in_document")
        record = facts()
        del record["facts"][1]["numeric_owners"]
        self.assertEqual(self.check(record), "numeric_owner_missing")
        record = facts()
        record["facts"][1].update(source_quote="Median latency fell", numeric_owners=[])
        record["facts"][1]["source_facts"]["quantity"] = "not-applicable"
        self.assertEqual(self.check(record), "inventory_incomplete")
        self.assertEqual(self.check(dict(facts(), run_id=OTHER_ID, source_document_sha256=sha(OTHER))),
                         "wrong_document")
        record = facts()
        record["facts"][0]["source_facts"]["window_kind"] = "forever"
        self.assertEqual(self.check(record), "evidence_type")


class CallPlanTests(unittest.TestCase):
    # Claim: tranche 1 is exactly 3 units x 21 calls + 10 fixed = 73 <= 100, each slot mapped and isolated.
    def test_tranche_one(self) -> None:
        plan = pp.call_plan(SPEC, 1)
        self.assertEqual((plan["planned_calls"], plan["call_cap"], plan["retry_reserve"]), (73, 100, 27))
        self.assertEqual(plan["unit_calls"], {"en-01": 21, "ru-05": 21, "en-11": 21})
        self.assertTrue(all(slot["template"] and slot["context"] == "isolated" for slot in plan["slots"]))

    # Claim: a hidden extra unit call or a plan over the cap is refused.
    def test_extra_call_and_cap_refused(self) -> None:
        extra = pp.pc.planned_slots(SPEC, 1) + [("en-01", "oracle", "src-v-again")]
        with mock.patch.object(pp.pc, "planned_slots", return_value=extra):
            self.assertEqual(code(pp.call_plan, SPEC, 1), "call_plan_mismatch")
        spec = copy.deepcopy(SPEC)
        spec["ramp"]["tranche_caps"][0] = 72
        self.assertEqual(code(pp.call_plan, spec, 1), "call_plan_mismatch")


class OwnerPacketTests(unittest.TestCase):
    # Claim: the packet is never live-ready and its embedded authorization is refused as unfilled.
    def test_packet_unsigned(self) -> None:
        packet = pp.owner_packet(SPEC, FRAME, EVALUATOR, 1)
        self.assertIs(packet["live_ready"], False)
        self.assertEqual(code(pp.pc.validate_auth, packet["authorization_template"], SPEC, FRAME),
                         "owner_field_unfilled")
        self.assertEqual(code(pp.pc.anchor_path, "owner-anchor:x", REPOSITORY_ROOT), "trusted_anchor_unavailable")

    # Claim: three local families cannot satisfy role independence; human L2 can (adapter's own gate).
    def test_family_shortage(self) -> None:
        self.assertNotEqual(code(pp.pc.validate_roles, pp.proposed_roles("three-local-families"),
                                 {"mode": "model-consensus"}), "admitted")
        self.assertEqual(code(pp.pc.validate_roles, pp.proposed_roles("human-L2"), {"mode": "human"}), "admitted")


class CliTests(unittest.TestCase):
    # Claim: the CLI admits a bound oracle response and refuses a paraphrased one with its named code.
    def test_validate_evidence_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            registry, good, bad = Path(tmp, "docs.json"), Path(tmp, "good.json"), Path(tmp, "bad.json")
            registry.write_text(json.dumps(REGISTRY))
            good.write_text(json.dumps(oracle()))
            bad.write_text(json.dumps(oracle(evidence=["Overall, it went fine."])))
            base = ("validate-evidence", "--kind", "oracle", "--documents", registry, "--document-id", V_ID,
                    "--target", TARGET, "--response")
            self.assertEqual(cli(*base, good).returncode, 0)
            refused = cli(*base, bad)
            self.assertEqual(refused.returncode, 1)
            self.assertIn("REFUSE quote_not_in_document", refused.stderr)
            dup = Path(tmp, "dup.json")
            dup.write_text('{"document_id": "x", "document_id": "y"}')
            self.assertIn("REFUSE duplicate_key", cli(*base, dup).stderr)

    # Claim: owner-packet and call-plan run offline through the CLI; the packet says it is not live-ready.
    def test_packet_cli(self) -> None:
        result = cli("owner-packet", "--tranche", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIs(json.loads(result.stdout)["live_ready"], False)
        self.assertEqual(cli("call-plan", "--tranche", "4").returncode, 1)


BEHAVIORAL_CLASSES = ("TemplateTests", "BlindContextTests", "OracleEvidenceTests", "LabelEvidenceTests",
                      "FactEvidenceTests", "CallPlanTests", "OwnerPacketTests", "CliTests")

# Each mutant keeps its gate present and narrows it to admit one member of the class it must reject.
NARROWING_MUTANTS = [
    ("    if text.find(quote, first + 1) != -1:\n", "    if text.count(quote) > 1:\n",
     "OracleEvidenceTests.test_overlapping_quote_ambiguous"),
    ("    if text.find(quote, first + 1) != -1:\n", "    if text.find(quote, first + 2) != -1:\n",
     "OracleEvidenceTests.test_overlapping_quote_ambiguous"),
    ("    if text.find(quote, first + 1) != -1:\n", "    if text.find(quote, first + len(quote)) != -1:\n",
     "OracleEvidenceTests.test_overlapping_quote_ambiguous"),
    ("        if slot not in EDITOR_SLOTS:\n", "        if slot not in EDITOR_SLOTS and slot[-3:] not in (\"-ON\",):\n",
     "BlindContextTests.test_editor_slot_allowlist"),
    ("        if slot not in EDITOR_SLOTS:\n", "        if slot not in EDITOR_SLOTS and slot.count(\"-\") != 1:\n",
     "BlindContextTests.test_editor_slot_allowlist"),
    ("if all(re.fullmatch(r\"#{1,6}", "if len(lines) > 1 and all(re.fullmatch(r\"#{1,6}",
     "OracleEvidenceTests.test_span_violations"),
    ("    if doc_id != expected_id:\n", "    if doc_id != expected_id and not doc_id.startswith(\"doc-\"):\n",
     "OracleEvidenceTests.test_document_binding"),
    ("    if record[sha_field] != sha256_bytes(text.encode(\"utf-8\")):\n",
     "    if record[sha_field] not in {sha256_bytes(t.encode(\"utf-8\")) for t in registry.values()}:\n",
     "OracleEvidenceTests.test_document_binding"),
    ("    if verdict == \"violates\" and not quotes:\n",
     "    if verdict == \"violates\" and not quotes and len(text) < 100:\n", "OracleEvidenceTests.test_span_violations"),
    ("    if len(set(quotes)) != len(quotes):\n", "    if len(set(quotes)) < len(quotes) - 1:\n",
     "OracleEvidenceTests.test_span_violations"),
    ("    if record[\"invariant_key\"] != target:\n",
     "    if record[\"invariant_key\"] != target and record[\"verdict\"] != \"complies\":\n",
     "OracleEvidenceTests.test_schema"),
    ("        if key in seen:\n", "        if key in seen and seen[key] != label[\"verdict\"]:\n",
     "LabelEvidenceTests.test_violations"),
    ("    if set(seen) != keys:\n", "    if len(keys - set(seen)) > 1:\n", "LabelEvidenceTests.test_violations"),
    ("isinstance(label[\"ambiguous\"], bool)", "isinstance(label[\"ambiguous\"], (bool, int))",
     "LabelEvidenceTests.test_violations"),
    ("        missing = quoted - own - delegated\n",
     "        missing = set(sorted(quoted - own - delegated)[1:])\n", "FactEvidenceTests.test_numeric_owner_missing"),
    ("if token not in quoted or token in own or token not in restated(sibling):",
     "if token not in quoted or token not in restated(sibling):", "FactEvidenceTests.test_own_number_not_delegable"),
    ("or token not in restated(sibling):", "or token not in restated(sibling) | numbers(sibling[\"source_quote\"]):",
     "FactEvidenceTests.test_owner_must_restate"),
    ("        if fact_id in by_id:\n",
     "        if fact_id in by_id and by_id[fact_id][\"source_quote\"] == fact[\"source_quote\"]:\n",
     "FactEvidenceTests.test_violations"),
    ("evaluator._validate_source_fact_lineage(lineage, ",
     ("evaluator._validate_source_fact_lineage({k: v for k, v in lineage.items() if v[2] is None "
      "or v[1][\"measurement_status\"] == \"derived-rounded\"}, "), "FactEvidenceTests.test_derived_from_placement"),
    ("    uncovered = numbers(text) - ", "    uncovered = set(sorted(numbers(text))[1:]) - ",
     "FactEvidenceTests.test_violations"),
    ("        for name, entry in frame[\"taxonomy\"].items():\n            forbidden.update",
     "        for name, entry in list(frame[\"taxonomy\"].items())[1:]:\n            forbidden.update",
     "BlindContextTests.test_editor_taxonomy_leak_refused"),
    ("        if value and value in prompt:\n", "        if value and value in prompt and what != \"author_note\":\n",
     "BlindContextTests.test_twin_and_note_leaks_refused"),
    ("if name != key})", "if name != key and entry[\"id\"] != \"DEV-WRITER-02\"})",
     "BlindContextTests.test_oracle_sees_target_rule_only"),
    ("or len(slots) > cap:", "or len(slots) > cap + 1:", "CallPlanTests.test_extra_call_and_cap_refused"),
    ("if any(count != len(pc.UNIT_SLOTS)", "if any(count < len(pc.UNIT_SLOTS)",
     "CallPlanTests.test_extra_call_and_cap_refused"),
    ("    if sha256_bytes(data) != EVALUATOR_SHA256:\n",
     "    if sha256_bytes(data) != EVALUATOR_SHA256 and b\"# edited\" not in data:\n",
     "TemplateTests.test_edited_evaluator_refused"),
]
# Token-preserving mutants: the searched-for `text.find(quote)` / `EDITOR_SLOTS` stays and the behavior changes.
TOKEN_PRESERVING_MUTANTS = [
    ("    first = text.find(quote)\n", "    first = text.find(quote)\n    first = first if first != -1 else text.lower().find(quote.lower())\n",
     "OracleEvidenceTests.test_span_violations"),
    ("    first = text.find(quote)\n", "    first = text.find(quote)\n    first = first if first != -1 else text.find(quote.strip())\n",
     "OracleEvidenceTests.test_span_violations"),
    ("        if slot not in EDITOR_SLOTS:\n", "        if slot.lower() not in EDITOR_SLOTS:\n",
     "BlindContextTests.test_editor_slot_allowlist"),
]


def run_mutant(needle: str, replacement: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for directory in ("cores", "fixtures", "tests", "tools", ".spec"):
            shutil.copytree(REPOSITORY_ROOT / directory, root / directory, ignore=shutil.ignore_patterns("__pycache__"))
        tool = root / "tools" / "pilot_prompts.py"
        source = tool.read_text(encoding="utf-8")
        if source.count(needle) != 1:
            raise AssertionError(f"mutation needle not unique: {needle}")
        tool.write_text(source.replace(needle, replacement), encoding="utf-8")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **{FROZEN_ENV: str(FROZEN)})
        return subprocess.run([sys.executable, "-m", "unittest",
                               *(f"tests.test_pilot_prompts.{c}" for c in BEHAVIORAL_CLASSES)],
                              cwd=root, capture_output=True, text=True, check=False, env=env)


@unittest.skipIf(os.environ.get(FROZEN_ENV), "inside a mutant run")
class MutantTests(unittest.TestCase):
    # Claim: every narrowing and token-preserving mutant is killed by its named behavioral test.
    def test_every_mutant_is_killed_by_named_test(self) -> None:
        mutants = NARROWING_MUTANTS + TOKEN_PRESERVING_MUTANTS
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
            results = list(pool.map(lambda m: run_mutant(m[0], m[1]), mutants))
        report = []
        for (needle, replacement, test_name), outcome in zip(mutants, results):
            cls, method = test_name.split(".")
            killed = outcome.returncode != 0 and f"{method} (tests.test_pilot_prompts.{cls}" in outcome.stderr \
                and ("FAIL: " + method in outcome.stderr or "ERROR: " + method in outcome.stderr)
            report.append({"killed": killed, "test": test_name, "needle": needle, "replacement": replacement})
        out = REPOSITORY_ROOT / ".temp" / "TASK-261006-1rb2zw" / "mutants.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2))
        self.assertEqual([r for r in report if not r["killed"]], [], "surviving mutants")


if __name__ == "__main__":
    unittest.main()
