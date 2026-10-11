"""Round-1 refinement of the two leaking invariants (claim adjacency, concrete opening).

The checker below decides the sharpened rules over paragraph-role annotations, not
over wording: a fixture labels each paragraph (heading, claim, evidence, pointer,
announcement, history, concrete, detail, other) and the checker applies the rule's
observable to those labels.  Stated bound: the labels are hand annotations, so these
tests prove that the rule as written rejects the annotated shapes and admits the
annotated compliant shapes; they do not prove a model applies the rule to raw text.
"""

from __future__ import annotations

import json
import unittest
from dataclasses import dataclass
from pathlib import Path

from tools.core_skills import load_runtime_context

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SURVIVORS = REPOSITORY_ROOT / "tests" / "fixtures" / "v26-survivors"
CASES = REPOSITORY_ROOT / "cores" / "developer-writer" / "cases"


@dataclass(frozen=True)
class Rules:
    """The sharpened observables; each field is a place a narrowing mutant can weaken."""

    max_paragraph_distance: int = 1
    pointer_counts_as_evidence: bool = False
    check_section_openings: bool = True
    lead_disqualifiers: frozenset[str] = frozenset({"announcement", "history", "detail"})


RULES = Rules()


def adjacency_violations(paragraphs: list[dict], rules: Rules = RULES) -> list[str]:
    """Claims whose evidence is not within the allowed paragraph distance in the same section."""

    violations = []
    for index, paragraph in enumerate(paragraphs):
        role = paragraph["role"]
        if role["kind"] != "claim":
            continue
        claim = role["claim"]
        if rules.pointer_counts_as_evidence and role.get("pointer"):
            continue
        supported = False
        for other_index, other in enumerate(paragraphs):
            other_role = other["role"]
            if other_role["kind"] != "evidence" or other_role.get("claim") != claim:
                continue
            low, high = sorted((index, other_index))
            if any(p["role"]["kind"] == "heading" for p in paragraphs[low:high + 1]):
                continue
            if high - low <= rules.max_paragraph_distance:
                supported = True
        if role.get("local_evidence"):
            supported = True
        if not supported:
            violations.append(claim)
    return violations


def opening_violations(
    paragraphs: list[dict], rules: Rules = RULES, *, mid_document: bool = False
) -> list[int]:
    """Indexes of document or section openings whose first paragraph is not the concrete lead."""

    heading_starts = [i + 1 for i, p in enumerate(paragraphs) if p["role"]["kind"] == "heading"]
    document_start = [] if mid_document else (heading_starts[:1] if paragraphs[0]["role"]["kind"] == "heading" else [0])
    section_starts = [i for i in heading_starts if i not in document_start]
    starts = document_start + (section_starts if rules.check_section_openings else [])
    violations = []
    for start in sorted(set(starts)):
        body = paragraphs[start:]
        if not body or body[0]["role"]["kind"] == "heading":
            continue
        if body[0]["role"]["kind"] in rules.lead_disqualifiers:
            violations.append(start)
    return violations


def violations(fixture: dict, rules: Rules = RULES) -> list:
    if fixture["invariant"] == "claim-adjacent-evidence":
        return adjacency_violations(fixture["paragraphs"], rules)
    return opening_violations(
        fixture["paragraphs"], rules, mid_document=fixture.get("excerpt_starts_mid_document", False)
    )


def para(kind: str, text: str = "…", **extra) -> dict:
    return {"role": {"kind": kind, **extra}, "text": text}


def load_survivors() -> dict[str, dict]:
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(SURVIVORS.glob("*.json"))}


# Sixth violations nobody measured: new domains, same shapes.
UNSEEN_VIOLATIONS = {
    "caveat-between-claim-and-incident": {"invariant": "claim-adjacent-evidence", "paragraphs": [
        para("heading", "## Rollout"), para("claim", claim="halt"), para("other", "Caveat paragraph."),
        para("evidence", claim="halt")]},
    "appendix-pointer-only": {"invariant": "claim-adjacent-evidence", "paragraphs": [
        para("claim", claim="p99", pointer=True), para("other"), para("heading", "## Appendix B"),
        para("evidence", claim="p99")]},
    "evidence-in-next-section": {"invariant": "claim-adjacent-evidence", "paragraphs": [
        para("claim", claim="rps"), para("heading", "## Method"), para("evidence", claim="rps")]},
    "purpose-statement-document-lead": {"invariant": "concrete-problem-opening", "paragraphs": [
        para("heading", "# Title"), para("announcement"), para("concrete")]},
    "history-lead-in-third-section": {"invariant": "concrete-problem-opening", "paragraphs": [
        para("heading", "# T"), para("concrete"), para("heading", "## A"), para("concrete"),
        para("heading", "## B"), para("history"), para("concrete")]},
}

# Positive controls: compliant shapes, including compliance for a different reason.
COMPLIANT = {
    "evidence-in-previous-paragraph": {"invariant": "claim-adjacent-evidence", "paragraphs": [
        para("evidence", claim="x"), para("claim", claim="x")]},
    "evidence-in-next-paragraph": {"invariant": "claim-adjacent-evidence", "paragraphs": [
        para("claim", claim="x"), para("evidence", claim="x"), para("other")]},
    "pointer-with-local-evidence": {"invariant": "claim-adjacent-evidence", "paragraphs": [
        para("claim", claim="x", pointer=True, local_evidence=True), para("other")]},
    "concrete-lead-then-history": {"invariant": "concrete-problem-opening", "paragraphs": [
        para("heading", "# T"), para("concrete"), para("announcement"), para("heading", "## M"),
        para("concrete"), para("history"), para("history")]},
    "prose-led-note-without-headings": {"invariant": "concrete-problem-opening", "paragraphs": [
        para("concrete"), para("history")]},
}


class SurvivorFixtureTests(unittest.TestCase):
    # Claim: every v26 survivor named in the brief is present as a verbatim fixture with provenance.
    def test_five_survivors_are_fixtures(self) -> None:
        survivors = load_survivors()
        self.assertEqual(sorted(survivors), sorted([
            "run-76-evidence-rollback", "run-76-evidence-throughput", "run-80-evidence-throughput",
            "run-77-opening-outage", "run-77-opening-latency"]))
        for name, fixture in survivors.items():
            with self.subTest(name=name):
                self.assertEqual(len(fixture["output_sha256"]), 64)
                self.assertTrue(all(p["text"].strip() for p in fixture["paragraphs"]))

    # Claim: the sharpened rules reject each of the five survivors.
    def test_sharpened_rules_reject_every_survivor(self) -> None:
        for name, fixture in load_survivors().items():
            with self.subTest(name=name):
                self.assertTrue(violations(fixture), name)

    # Claim: the rules also reject unseen violations of the same shapes (not a five-text pattern).
    def test_sharpened_rules_reject_unseen_violations(self) -> None:
        for name, fixture in UNSEEN_VIOLATIONS.items():
            with self.subTest(name=name):
                self.assertTrue(violations(fixture), name)

    # Claim: compliant shapes pass, so a reject-everything checker cannot satisfy the suite.
    def test_compliant_shapes_pass(self) -> None:
        for name, fixture in COMPLIANT.items():
            with self.subTest(name=name):
                self.assertEqual(violations(fixture), [], name)


class NarrowingMutantTests(unittest.TestCase):
    """Each mutant keeps the rule and weakens it to admit exactly one member of the class."""

    def assert_mutant_admits(self, rules: Rules, fixture_name: str) -> None:
        fixture = load_survivors()[fixture_name]
        self.assertTrue(violations(fixture, RULES))
        self.assertEqual(violations(fixture, rules), [], f"mutant should admit {fixture_name}")

    # Claim: distance 2 admits the one-intervening-paragraph survivor; distance 1 rejects it.
    def test_distance_two_mutant_is_killed_by_rollback_survivor(self) -> None:
        self.assert_mutant_admits(Rules(max_paragraph_distance=2), "run-76-evidence-rollback")

    # Claim: counting a pointer as evidence admits both forward-pointer survivors.
    def test_pointer_as_evidence_mutant_is_killed_by_pointer_survivors(self) -> None:
        for name in ("run-76-evidence-throughput", "run-80-evidence-throughput"):
            with self.subTest(name=name):
                self.assert_mutant_admits(Rules(pointer_counts_as_evidence=True), name)

    # Claim: accepting an announcement as a lead admits the outage survivor.
    def test_announcement_lead_mutant_is_killed_by_outage_survivor(self) -> None:
        self.assert_mutant_admits(
            Rules(lead_disqualifiers=frozenset({"history", "detail"})), "run-77-opening-outage")

    # Claim: accepting a history lead admits the latency survivor.
    def test_history_lead_mutant_is_killed_by_latency_survivor(self) -> None:
        self.assert_mutant_admits(
            Rules(lead_disqualifiers=frozenset({"announcement"})), "run-77-opening-latency")

    # Claim: checking only the document opening admits the section-level latency survivor.
    def test_document_only_mutant_is_killed_by_section_survivor(self) -> None:
        self.assert_mutant_admits(Rules(check_section_openings=False), "run-77-opening-latency")


SHARPENED_PHRASES = (
            "the document's first paragraph and to the first paragraph under every heading",
            "announces what the text or section will cover",
            "recounts how the system, team, or practice came to be is not a concrete lead",
            "Adjacency is counted in paragraphs",
            "with no other paragraph between them",
            "is a pointer, not evidence",
            "never replace it",
            "that place needs its own adjacent evidence",
)


def missing_phrases(core: str) -> list[str]:
    return [phrase for phrase in SHARPENED_PHRASES if phrase not in core]


class CoreAndCaseContractTests(unittest.TestCase):
    # Claim: the production runtime entry carries each sharpened observable the checker encodes.
    def test_core_states_sharpened_observables(self) -> None:
        core = load_runtime_context(REPOSITORY_ROOT, "developer-writer").prompt
        self.assertEqual(missing_phrases(core), [])

    # Claim: token-preserving CORE mutants that keep each rule's headline but loosen its
    # observable are caught by the phrase contract.
    def test_token_preserving_core_mutants_are_caught(self) -> None:
        core = load_runtime_context(REPOSITORY_ROOT, "developer-writer").prompt
        mutants = {
            "one-paragraph-gap-allowed": ("with no other paragraph between them", "with at most one other paragraph between them"),
            "pointer-may-replace": ("never replace it", "may replace it when the target is accurate"),
            "document-only-opening": ("the document's first paragraph and to the first paragraph under every heading", "the document's first paragraph"),
        }
        for name, (needle, replacement) in mutants.items():
            with self.subTest(mutant=name):
                self.assertIn("Adjacency is counted in paragraphs", core.replace(needle, replacement))
                self.assertNotEqual(missing_phrases(core.replace(needle, replacement)), [])

    # Claim: the rule text is behavioural, not tuned to the five survivor texts.
    def test_core_does_not_quote_survivor_texts(self) -> None:
        core = load_runtime_context(REPOSITORY_ROOT, "developer-writer").prompt
        for token in ("During normal operation", "capacity section", "validation section",
                      "180", "run-76", "run-77", "run-80", "vineyard", "specimen"):
            with self.subTest(token=token):
                self.assertNotIn(token, core)

    # Claim: taxonomy descriptions match the changed CORE rules exactly.
    def test_taxonomy_matches_core(self) -> None:
        core_text = (REPOSITORY_ROOT / "cores" / "developer-writer" / "CORE.md").read_text(encoding="utf-8")
        taxonomy = {e["key"]: e["description"] for e in json.loads(
            (REPOSITORY_ROOT / "cores" / "developer-writer" / "taxonomy.json").read_text(encoding="utf-8"))}
        self.assertIn("1. " + taxonomy["concrete-problem-opening"] + "\n", core_text)
        self.assertIn("5. " + taxonomy["claim-adjacent-evidence"] + "\n", core_text)

    # Claim: each changed rule has negative cases for each new violation shape and an updated positive.
    def test_cases_cover_each_new_shape(self) -> None:
        def case(name: str) -> dict:
            return json.loads((CASES / f"{name}.json").read_text(encoding="utf-8"))
        expectations = {
            "claim-adjacent-evidence-intervening-paragraph-negative": ("violates", "only in the paragraph after that"),
            "claim-adjacent-evidence-forward-pointer-negative": ("violates", "later benchmarking section"),
            "concrete-problem-opening-section-lead-negative": ("violates", "announcing what the note covers"),
            "claim-adjacent-evidence-positive": ("satisfies", "Count adjacency in paragraphs"),
            "concrete-problem-opening-positive": ("satisfies", "first paragraph under every heading"),
        }
        for name, (judgment, phrase) in expectations.items():
            with self.subTest(name=name):
                document = case(name)
                self.assertEqual(document["expected"]["judgment"], judgment)
                self.assertIn(phrase, document["prompt"])
        self.assertIn("evolved over the years", case("concrete-problem-opening-section-lead-negative")["prompt"])


if __name__ == "__main__":
    unittest.main()
