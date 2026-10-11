"""Offline tests for the stage-2 corpus contract (tools/corpus_contract.py).

Every fixture here is a synthetic toy: placeholder tokens, not study documents.
A pass proves the contract is enforced on these inputs, not that any real
corpus, label or fact inventory is semantically right.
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

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOL = REPOSITORY_ROOT / "tools" / "corpus_contract.py"
sys.path.insert(0, str(REPOSITORY_ROOT))

from tools import corpus_contract as cc

PARTITION_COUNTS = {"C": (4, 4), "M": (4, 2), "H": (6, 3)}
SEED = "toy-seed-0000-0000-fixed"
FROZEN_ENV = "CORPUS_FROZEN_DIR"


def frozen_dir() -> Path:
    preset = os.environ.get(FROZEN_ENV)
    if preset:
        return Path(preset)
    target = REPOSITORY_ROOT / ".temp" / "TASK-261005-4fnazn" / "frozen"
    if not (target / "taxonomy.json").is_file():
        cc.materialize_frozen(target)
    return target


def run_tool(*arguments: object) -> subprocess.CompletedProcess[str]:
    """Drive the production CLI entry point."""

    return subprocess.run([sys.executable, str(TOOL), *(str(a) for a in arguments)], cwd=REPOSITORY_ROOT,
                          capture_output=True, text=True, check=False)


def write_json(path: Path, value: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def letters(uid: str) -> str:
    """Toy tokens carry no digits, so only the deliberate numbers are numeric tokens."""

    return uid.translate(str.maketrans("0123456789", "abcdefghij"))


def toy_text(uid: str, repaired: bool = False) -> str:
    uid = letters(uid)
    words = [f"q{uid}z{letters(str(i))}" for i in range(290)]
    if repaired:
        words[0] = f"repaired{uid}"
    return " ".join(words[:10] + ["measured", "120", "ms", "across", "45", "nodes"] + words[10:])


def toy_facts(text: str, uid: str) -> list[dict[str, object]]:
    facts = [{"id": "F1", "source_quote": "measured 120 ms", "numeric_tokens": ["120"]},
             {"id": "F2", "source_quote": "across 45 nodes", "numeric_tokens": ["45"]}]
    for number in (3, 4, 5):
        facts.append({"id": f"F{number}", "source_quote": f"q{letters(uid)}z{letters(str(number * 20))}", "numeric_tokens": []})
    return facts


def make_doc(doc_id: str, partition: str, language: str, key: str, kind: str, domain: str, uid: str,
             twin_of: str | None = None) -> dict[str, object]:
    text = toy_text(uid, repaired=kind == "twin")
    doc = {"id": doc_id, "partition": partition, "language": language, "invariant_key": key, "kind": kind,
           "domain": domain, "text": text, "text_sha256": cc.content_sha256(text), "facts": toy_facts(text, uid)}
    if twin_of:
        doc["twin_of"] = twin_of
    return doc


def build_manifest(taxonomy: dict[str, dict[str, str]]) -> dict[str, object]:
    documents, domains = [], {}
    for key, entry in sorted(taxonomy.items()):
        number = entry["id"].rsplit("-", 1)[1]
        for language in cc.LANGUAGES:
            cell = f"{key}/{language}"
            cell_domains = [f"domain {number} {language} {index:02d}" for index in range(14)]
            domains[cell] = cell_domains
            assignment = cc.assign_domains(SEED, cell, cell_domains)
            for partition, (violating, twins) in PARTITION_COUNTS.items():
                mine = sorted(d for d, p in assignment.items() if p == partition)
                assert len(mine) == violating
                for seq, domain in enumerate(mine, 1):
                    uid = f"{partition}{language}{number}{seq:02d}"
                    vid = f"{partition}-{language}-{number}-v{seq:02d}"
                    documents.append(make_doc(vid, partition, language, key, "violating", domain, uid))
                    if seq <= twins:
                        documents.append(make_doc(f"{partition}-{language}-{number}-t{seq:02d}", partition,
                                                  language, key, "twin", domain, uid, twin_of=vid))
    return {"schema": "corpus-manifest/1", "spec_version": "1.2", "partition_seed": SEED, "domains": domains,
            "exclusions": [], "documents": documents}


def credential(name: str) -> str:
    return f"env:{name}"


def build_auth(frame: dict[str, object], roster_sha256: str) -> dict[str, object]:
    def role(model: str, family: str) -> dict[str, str]:
        return {"model_id": model, "family": family, "reasoning_effort": "high",
                "credential_ref": credential(family.upper() + "_API_KEY")}

    return {
        "schema": "stage2-authorization/1", "task_id": "TASK-261005-3avqf4",
        "spec_sha256": cc.PREREG_JSON_SHA256, "core_sha256": cc.FROZEN_CORE_SHA256,
        "taxonomy_sha256": cc.FROZEN_TAXONOMY_SHA256,
        "roles": {"author": role("author-model", "fam-a"), "labeller_L1": role("l1-model", "fam-b"),
                  "labeller_L2": role("l2-model", "fam-c"), "fact_inventory": role("inv-model", "fam-a")},
        "excluded_families": {"oracle": "fam-o", "editor": "fam-e"},
        "call_cap": 4500, "output_root": ".temp/STORY-261005-3o3qnu/stage-2/",
        "human_labelling": {"mode": "human", "roster_sha256": roster_sha256,
                            "window_closes_at": "2026-11-01T00:00:00Z"},
        "value_judgments": {"practical_threshold": 0.15, "delta_margin": 0.075, "decision": "accept"},
        "sealing": {"method": "p2p-encrypt seal", "recipient_ref": "keychain:owner-holdout-session",
                    "setup_verified_by_owner": True},
        "approved_by": "owner", "approved_at": "2026-10-06T09:00:00Z",
    }


ROSTER = {"schema": "human-roster/1", "labellers": [
    {"id": "aud-1", "display_name": "Auditor One", "role": "auditor"},
    {"id": "adj-1", "display_name": "Adjudicator One", "role": "adjudicator"}]}


class Fixture:
    """One temporary stage-2 output root with a valid corpus, record and intake."""

    def __init__(self) -> None:
        self.frozen = frozen_dir()
        self.frame = cc.load_frozen(self.frozen)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.manifest = build_manifest(self.frame["taxonomy"])
        roster_path = write_json(self.root / "labels" / "human" / "roster.json", ROSTER)
        self.auth = build_auth(self.frame, hashlib.sha256(roster_path.read_bytes()).hexdigest())
        self.docs = {doc["id"]: doc for doc in self.manifest["documents"]}
        self.packets: dict[str, dict[str, object]] = {}
        for doc_id, labeller, role in (("C-en-01-v01", "aud-1", "auditor"), ("C-en-01-t01", "adj-1", "adjudicator")):
            packet = cc.build_packet(self.docs[doc_id], labeller, self.frame, salt="toy-salt")
            data = cc.packet_bytes(packet)
            path = self.root / "labels" / "human" / "inbox" / labeller / f"{packet['packet_id']}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            self.packets[packet["packet_id"]] = {"labeller_id": labeller, "role": role,
                                                 "sha256": hashlib.sha256(data).hexdigest(),
                                                 "text": packet["text"], "doc_id": doc_id}

    def close(self) -> None:
        self.tmp.cleanup()

    def toy_return(self, packet_id: str) -> dict[str, object]:
        """A synthetic return shape for parser tests; not a human verdict."""

        entry = self.packets[packet_id]
        verdicts = {key: False for key in self.frame["taxonomy"]}
        verdicts["concrete-problem-opening"] = True
        return {"schema": "label-return/1", "packet_id": packet_id, "packet_sha256": entry["sha256"],
                "labeller_id": entry["labeller_id"], "timestamp": "2026-10-07T10:00:00Z",
                "verdicts": verdicts, "evidence": {"concrete-problem-opening": "measured 120 ms"},
                "ambiguous": False}

    def write_return(self, packet_id: str, record: object, labeller: str | None = None,
                     name: str | None = None) -> Path:
        labeller = labeller or self.packets[packet_id]["labeller_id"]
        return write_json(self.root / "labels" / "human" / "returns" / labeller / f"{name or packet_id}.json",
                          record)

    def corpus(self, manifest: object | None = None) -> subprocess.CompletedProcess[str]:
        path = write_json(self.root / "manifest.json", self.manifest if manifest is None else manifest)
        return run_tool("validate-corpus", path, "--frozen", self.frozen)

    def auth_file(self, auth: object | None = None) -> Path:
        return write_json(self.root / "authorization.json", self.auth if auth is None else auth)

    def intake(self, auth: object | None = None) -> subprocess.CompletedProcess[str]:
        packets = write_json(self.root / "packets-index.json", self.packets)
        return run_tool("validate-intake", self.root, "--frozen", self.frozen, "--auth", self.auth_file(auth),
                        "--packets", packets)

    def preflight(self, auth: object | None = None, roster: bool = True) -> subprocess.CompletedProcess[str]:
        extra = ["--roster", self.root / "labels" / "human" / "roster.json"] if roster else []
        return run_tool("preflight", "--auth", self.auth_file(auth), "--frozen", self.frozen, *extra)

    def ledger(self, lines: list[object], auth: object | None = None) -> subprocess.CompletedProcess[str]:
        path = self.root / "ledger.jsonl"
        path.write_text("".join((line if isinstance(line, str) else json.dumps(line)) + "\n" for line in lines))
        return run_tool("validate-ledger", path, "--frozen", self.frozen, "--auth", self.auth_file(auth))


def call(call_id: str, kind: str = "authoring", role: str = "author", model: str = "author-model",
         outcome: str = "ok", slot: str = "C-en-01-v01", **extra: str) -> dict[str, str]:
    return {"call_id": call_id, "kind": kind, "role": role, "model_id": model, "slot": slot, "outcome": outcome,
            **extra}


class ContractTestCase(unittest.TestCase):
    fixture: Fixture

    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = Fixture()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.fixture.close()

    def assertRefused(self, result: subprocess.CompletedProcess[str], code: str) -> None:
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"REFUSE {code}:", result.stderr)

    def assertAccepted(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0, result.stderr)


def mutate(manifest: dict[str, object], doc_id: str, **changes: object) -> dict[str, object]:
    changed = copy.deepcopy(manifest)
    for doc in changed["documents"]:
        if doc["id"] == doc_id:
            doc.update(changes)
            if "text" in changes and "text_sha256" not in changes:
                doc["text_sha256"] = cc.content_sha256(doc["text"])
    return changed


class FrozenFrameTests(ContractTestCase):
    # Claim: the study frame accepts only the 076f020 v27 bytes and the pinned v1.2 JSON.
    def test_materialized_frozen_frame_matches_preregistered_hashes(self) -> None:
        frame = cc.load_frozen(self.fixture.frozen)
        self.assertEqual(frame["hashes"]["CORE.md"], frame["prereg"]["core"]["core_sha256"])
        self.assertEqual(frame["hashes"]["taxonomy.json"], frame["prereg"]["core"]["taxonomy_sha256"])
        self.assertEqual(len(frame["taxonomy"]), 12)

    # Negative: explicitly altered frozen bytes are not the study core.
    def test_trunk_core_is_refused_as_study_core(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            altered_core = (
                self.fixture.frozen.joinpath("CORE.md").read_bytes()
                + b"\n# deterministic test mismatch\n"
            )
            (Path(tmp) / "CORE.md").write_bytes(altered_core)
            shutil.copy(self.fixture.frozen / "taxonomy.json", Path(tmp) / "taxonomy.json")
            result = run_tool("validate-corpus", self.fixture.root / "manifest.json", "--frozen", tmp)
        self.assertRefused(result, "frozen_hash_mismatch")

    # Negative: a missing frozen file is a refusal, not an absence.
    def test_missing_frozen_dir_is_unreadable(self) -> None:
        result = run_tool("preflight", "--auth", self.fixture.auth_file(), "--frozen", self.fixture.root / "nope")
        self.assertRefused(result, "unreadable")


class CorpusSchemaTests(ContractTestCase):
    # Positive control: the full-size toy corpus (552 docs) passes and commits 216 H hashes.
    def test_valid_toy_corpus_passes(self) -> None:
        result = self.fixture.corpus()
        self.assertAccepted(result)
        report = json.loads(result.stdout)
        self.assertEqual(report["documents"], 552)
        self.assertEqual(len(report["holdout_commitment"]["documents"]), 216)

    # Negative: duplicate JSON keys are rejected before any field is read.
    def test_duplicate_key_rejected(self) -> None:
        path = self.fixture.root / "dup.json"
        text = json.dumps(self.fixture.manifest)
        path.write_text(text[:-1] + ', "schema": "corpus-manifest/1"}')
        self.assertRefused(run_tool("validate-corpus", path, "--frozen", self.fixture.frozen), "duplicate_key")

    # Negative: unknown top-level and document keys are rejected (closed schema).
    def test_unknown_keys_rejected(self) -> None:
        top = copy.deepcopy(self.fixture.manifest)
        top["notes"] = "x"
        self.assertRefused(self.fixture.corpus(top), "unknown_key")
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", intended="yes")),
                           "unknown_key")

    # Negative: an invariant key not in the frozen taxonomy is rejected.
    def test_unknown_invariant_rejected(self) -> None:
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01",
                                                      invariant_key="concrete-problem")), "unknown_invariant")

    # Negative: unknown partition and language are rejected.
    def test_unknown_partition_and_language_rejected(self) -> None:
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", partition="X")),
                           "unknown_partition")
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", language="hy")),
                           "unknown_language")

    # Negative: the readable key must agree with the ID's invariant number.
    def test_id_and_fields_must_agree(self) -> None:
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01",
                                                      invariant_key="consequence-close")), "id_field_mismatch")

    # Negative: duplicate document ID and duplicate normalized content are rejected.
    def test_duplicate_id_and_content_rejected(self) -> None:
        manifest = copy.deepcopy(self.fixture.manifest)
        manifest["documents"].append(copy.deepcopy(manifest["documents"][0]))
        self.assertRefused(self.fixture.corpus(manifest), "duplicate_document_id")
        source = next(d for d in self.fixture.manifest["documents"] if d["id"] == "C-en-01-v02")
        spaced = source["text"].replace(" ", "  ", 3)
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", text=spaced,
                                                      facts=source["facts"])), "duplicate_content")

    # Negative: a stale content hash is refused, never recomputed into a pass.
    def test_content_hash_mismatch_rejected(self) -> None:
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", text_sha256="0" * 64)),
                           "content_hash_mismatch")

    # Negative with boundary controls: 249 and 601 words fail; 250 and 600 are inside the contract.
    def test_word_count_bounds(self) -> None:
        doc = next(d for d in self.fixture.manifest["documents"] if d["id"] == "C-en-01-v01")
        words = doc["text"].split()
        for count, code in ((249, "word_count"), (601, "word_count")):
            text = " ".join((words + [f"pad{letters(str(i))}" for i in range(400)])[:count])
            self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", text=text)), code)
        for count in (250, 600):
            text = " ".join((words + [f"padcbv{letters(str(i))}" for i in range(400)])[:count])
            self.assertAccepted(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", text=text)))

    # Negative: fewer than 5 facts, fewer than 2 numeric facts, or a non-verbatim quote/token fails.
    def test_fact_inventory_floors(self) -> None:
        doc = next(d for d in self.fixture.manifest["documents"] if d["id"] == "C-en-01-v01")
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", facts=doc["facts"][:4])),
                           "too_few_facts")
        one_numeric = copy.deepcopy(doc["facts"])
        one_numeric[1]["numeric_tokens"] = []
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", facts=one_numeric)),
                           "too_few_numeric_facts")
        wrong_token = copy.deepcopy(doc["facts"])
        wrong_token[0]["numeric_tokens"] = ["121"]
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", facts=wrong_token)),
                           "numeric_token_not_in_text")
        paraphrase = copy.deepcopy(doc["facts"])
        paraphrase[0]["source_quote"] = "measured about 120 ms"
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-v01", facts=paraphrase)),
                           "fact_quote_not_verbatim")


class PairingAndCountTests(ContractTestCase):
    # Negative: a twin must stay in its pair's partition, keep its facts and numbers, and be unique.
    def test_twin_pairing_rules(self) -> None:
        manifest = self.fixture.manifest
        self.assertRefused(self.fixture.corpus(mutate(manifest, "C-en-01-t01", twin_of="C-en-01-v09")),
                           "twin_without_violating")
        self.assertRefused(self.fixture.corpus(mutate(manifest, "C-en-01-t01", domain="other domain")),
                           "twin_crosses_domain")
        twin = next(d for d in manifest["documents"] if d["id"] == "C-en-01-t01")
        renumbered = twin["text"].replace("45 nodes", "46 nodes")
        facts = copy.deepcopy(twin["facts"])
        facts[1].update(source_quote="across 46 nodes", numeric_tokens=["46"])
        self.assertRefused(self.fixture.corpus(mutate(manifest, "C-en-01-t01", text=renumbered, facts=facts)),
                           "twin_fact_mismatch")
        self.assertRefused(self.fixture.corpus(mutate(manifest, "C-en-01-t02", twin_of="C-en-01-v01")),
                           "duplicate_twin")

    # Negative: a twin keeping fact IDs but changing an unlisted number in text is refused.
    def test_twin_unlisted_numeric_change_rejected(self) -> None:
        twin = next(d for d in self.fixture.manifest["documents"] if d["id"] == "C-en-01-t01")
        words = twin["text"].split()
        words[-1] = "7"
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "C-en-01-t01", text=" ".join(words))),
                           "twin_numeric_mismatch")

    # Negative: one missing violating doc in one H cell breaks the fixed count.
    def test_cell_count_short_by_one(self) -> None:
        manifest = copy.deepcopy(self.fixture.manifest)
        manifest["documents"] = [d for d in manifest["documents"] if d["id"] != "H-ru-12-v06"]
        self.assertRefused(self.fixture.corpus(manifest), "cell_count")

    # Negative: M twins must belong to the first 2 violating docs by ID, not any 2.
    def test_twins_must_pair_first_by_id(self) -> None:
        manifest = copy.deepcopy(self.fixture.manifest)
        for doc in manifest["documents"]:
            if doc["id"] == "M-en-01-t02":
                source = next(d for d in manifest["documents"] if d["id"] == "M-en-01-v03")
                doc.update(id="M-en-01-t03", twin_of="M-en-01-v03", domain=source["domain"],
                           text=toy_text("Men0103", repaired=True))
                doc["text_sha256"] = cc.content_sha256(doc["text"])
                doc["facts"] = toy_facts(doc["text"], "Men0103")
        self.assertRefused(self.fixture.corpus(manifest), "twin_not_first_by_id")

    # Claim: a documented exclusion removes exactly that cell; 3 per language is corpus-insufficient.
    def test_exclusions(self) -> None:
        keys = sorted(self.fixture.frame["taxonomy"])
        def excluded(n: int) -> dict[str, object]:
            manifest = copy.deepcopy(self.fixture.manifest)
            cells = {(k, "en") for k in keys[:n]}
            manifest["documents"] = [d for d in manifest["documents"] if (d["invariant_key"], d["language"]) not in cells]
            for key in keys[:n]:
                del manifest["domains"][f"{key}/en"]
            manifest["exclusions"] = [{"invariant_key": k, "language": "en", "reason": "ambiguous-label"}
                                      for k in keys[:n]]
            return manifest
        self.assertAccepted(self.fixture.corpus(excluded(2)))
        self.assertRefused(self.fixture.corpus(excluded(3)), "corpus-insufficient")
        bad_reason = excluded(1)
        bad_reason["exclusions"][0]["reason"] = "agent-preference"
        self.assertRefused(self.fixture.corpus(bad_reason), "unknown_exclusion_reason")


class DomainAndContaminationTests(ContractTestCase):
    # Negative: a document placed in a partition its domain was not seeded to is refused.
    def test_domain_partition_mismatch(self) -> None:
        manifest = self.fixture.manifest
        c_domain = next(d for d in manifest["documents"] if d["id"] == "C-en-01-v01")["domain"]
        self.assertRefused(self.fixture.corpus(mutate(manifest, "M-en-01-v04", domain=c_domain)),
                           "domain_partition_mismatch")

    # Negative: a domain listed in two cells that the seed sends to different partitions is refused.
    def test_domain_crossing_partitions_across_cells(self) -> None:
        manifest = copy.deepcopy(self.fixture.manifest)
        cells = manifest["domains"]
        a, b = "concrete-problem-opening/en", "concrete-problem-opening/ru"
        target_a = cc.assign_domains(SEED, a, cells[a])
        moved = next(d for d in cells[a] if target_a[d] == "H")
        for index in range(len(cells[b])):
            trial = list(cells[b])
            trial[index] = moved
            if cc.assign_domains(SEED, b, trial)[moved] != "H":
                cells[b] = trial
                break
        self.assertIs(cells[b], trial)
        self.assertRefused(self.fixture.corpus(manifest), "domain_crosses_partitions")

    # Negative: the same domain twice for violating docs in one cell.
    def test_domain_reused_in_cell(self) -> None:
        manifest = self.fixture.manifest
        dom = next(d for d in manifest["documents"] if d["id"] == "H-en-01-v01")["domain"]
        self.assertRefused(self.fixture.corpus(mutate(manifest, "H-en-01-v04", domain=dom)), "domain_reused_in_cell")

    # Negative: the seed is a commitment; a short or changed seed fails.
    def test_seed_commitment(self) -> None:
        manifest = copy.deepcopy(self.fixture.manifest)
        manifest["partition_seed"] = "short"
        self.assertRefused(self.fixture.corpus(manifest), "weak_partition_seed")
        manifest["partition_seed"] = "another-seed-value-0001"
        result = self.fixture.corpus(manifest)
        self.assertEqual(result.returncode, 1)

    # Negative: one shared 8-gram between an H and a C doc is cross-partition contamination.
    def test_cross_partition_ngram(self) -> None:
        manifest = self.fixture.manifest
        c_text = next(d for d in manifest["documents"] if d["id"] == "C-en-01-v01")["text"].split()
        h_doc = next(d for d in manifest["documents"] if d["id"] == "H-en-01-v01")
        words = h_doc["text"].split()
        words[230:238] = c_text[200:208]
        self.assertRefused(self.fixture.corpus(mutate(manifest, "H-en-01-v01", text=" ".join(words))),
                           "cross_partition_ngram")

    # Positive control: a stopword-only 8-gram shared across partitions is not contamination.
    def test_stopword_only_ngram_passes(self) -> None:
        manifest = self.fixture.manifest
        filler = ["it", "is", "the", "of", "to", "in", "on", "at"]
        changed = manifest
        for doc_id in ("C-en-02-v01", "H-en-02-v01"):
            doc = next(d for d in changed["documents"] if d["id"] == doc_id)
            words = doc["text"].split()
            words[230:230] = filler
            changed = mutate(changed, doc_id, text=" ".join(words))
        self.assertAccepted(self.fixture.corpus(changed))

    # Boundary control: a shared 7-gram is not an 8-gram match and passes.
    def test_seven_gram_overlap_passes(self) -> None:
        manifest = self.fixture.manifest
        c_text = next(d for d in manifest["documents"] if d["id"] == "C-en-01-v01")["text"].split()
        h_doc = next(d for d in manifest["documents"] if d["id"] == "H-en-01-v01")
        words = h_doc["text"].split()
        words[230:237] = c_text[200:207]
        self.assertAccepted(self.fixture.corpus(mutate(manifest, "H-en-01-v01", text=" ".join(words))))

    # Negative: an 8-gram copied from a real v26 survivor (frozen reference) is refused.
    def test_reference_ngram_from_frozen_survivor(self) -> None:
        survivor = min((self.fixture.frozen / "v26-survivors").glob("*.json")).read_text()
        payload = json.loads(survivor)
        prose = max((p["text"] for p in payload["paragraphs"] if isinstance(p.get("text"), str)), key=len)
        phrase = prose.split()[:8]
        self.assertEqual(len(phrase), 8)
        doc = next(d for d in self.fixture.manifest["documents"] if d["id"] == "M-en-01-v01")
        words = doc["text"].split()
        words[150:150] = phrase
        self.assertRefused(self.fixture.corpus(mutate(self.fixture.manifest, "M-en-01-v01", text=" ".join(words))),
                           "reference_ngram")

    # Negative: a missing reference root is a refusal, never "nothing to compare".
    def test_missing_reference_root_refused(self) -> None:
        path = write_json(self.fixture.root / "manifest.json", self.fixture.manifest)
        result = run_tool("validate-corpus", path, "--frozen", self.fixture.frozen, "--reference",
                          self.fixture.root / "absent")
        self.assertRefused(result, "reference_root_missing")


class CommitmentTests(ContractTestCase):
    # Claim: unseal verification accepts the committed bytes and refuses one changed byte or one dropped doc.
    def test_holdout_commitment_binding(self) -> None:
        docs = {d["id"]: d for d in self.fixture.manifest["documents"]}
        commitment = cc.holdout_commitment(docs)
        unsealed = [{"id": i, "text": d["text"]} for i, d in docs.items() if d["partition"] == "H"]
        cc.verify_unsealed(unsealed, commitment)
        tampered = copy.deepcopy(unsealed)
        tampered[0]["text"] += "x"
        with self.assertRaises(cc.ContractError) as caught:
            cc.verify_unsealed(tampered, commitment)
        self.assertEqual(caught.exception.code, "contaminated")
        with self.assertRaises(cc.ContractError):
            cc.verify_unsealed(unsealed[1:], commitment)


class IntakeTests(ContractTestCase):
    def setUp(self) -> None:
        shutil.rmtree(self.fixture.root / "labels" / "human" / "returns", ignore_errors=True)

    def complete(self) -> None:
        for packet_id in self.fixture.packets:
            self.fixture.write_return(packet_id, self.fixture.toy_return(packet_id))

    # Claim: packets carry no ID, partition, intended label, facts or domain.
    def test_packets_are_blind(self) -> None:
        for packet_id, entry in self.fixture.packets.items():
            path = self.fixture.root / "labels" / "human" / "inbox" / entry["labeller_id"] / f"{packet_id}.json"
            packet = json.loads(path.read_text())
            cc.check_packet_blind(packet, self.fixture.docs[entry["doc_id"]])
            for field in ("partition", "invariant_key", "intended", "id"):
                with self.assertRaises(cc.ContractError) as caught:
                    cc.check_packet_blind(dict(packet, **{field: "x"}), self.fixture.docs[entry["doc_id"]])
                self.assertEqual(caught.exception.code, "unknown_key")
        smuggled = dict(packet, text=packet["text"] + " (" + entry["doc_id"] + ").")
        with self.assertRaises(cc.ContractError) as caught:
            cc.check_packet_blind(smuggled, self.fixture.docs[entry["doc_id"]])
        self.assertEqual(caught.exception.code, "packet_not_blind")

    # Positive control: well-formed returns for every packet complete the window.
    def test_complete_returns_accepted(self) -> None:
        self.complete()
        result = self.fixture.intake()
        self.assertAccepted(result)
        self.assertEqual(json.loads(result.stdout)["status"], "complete")

    # Negative: a missing return blocks and names the exact packet; it is never defaulted.
    def test_missing_return_blocks_and_names_packet(self) -> None:
        first = next(iter(self.fixture.packets))
        self.fixture.write_return(first, self.fixture.toy_return(first))
        result = self.fixture.intake()
        self.assertEqual(result.returncode, 1)
        missing = sorted(set(self.fixture.packets) - {first})
        self.assertEqual(json.loads(result.stdout)["missing"], missing)
        self.assertIn("BLOCKED: missing returns: " + missing[0], result.stderr)

    def rejected(self, record: object, **where: str) -> dict[str, object]:
        self.complete()
        packet_id = next(iter(self.fixture.packets))
        self.fixture.write_return(packet_id, record, **where)
        result = self.fixture.intake()
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertIn(packet_id, report["missing"])
        self.assertTrue(report["rejected"])
        return report

    # Negative: each malformed return is kept as rejected and its slot counts missing.
    def test_malformed_returns_rejected(self) -> None:
        packet_id = next(iter(self.fixture.packets))
        good = self.fixture.toy_return(packet_id)
        cases = {
            "unknown_key": dict(good, confidence=0.9),
            "packet_hash_mismatch": dict(good, packet_sha256="0" * 64),
            "unknown_labeller": dict(good, labeller_id="ghost"),
            "bad_timestamp": dict(good, timestamp="yesterday"),
            "verdict_keys": dict(good, verdicts={k: v for k, v in list(good["verdicts"].items())[:11]}),
            "verdict_not_boolean": dict(good, verdicts=dict(good["verdicts"], **{"consequence-close": "no"})),
            "evidence_not_verbatim": dict(good, evidence={"concrete-problem-opening": "measured about 120 ms"}),
            "evidence_keys": dict(good, evidence={}),
            "ambiguity_reason_mismatch": dict(good, ambiguous=True),
        }
        for code, record in cases.items():
            with self.subTest(code=code):
                report = self.rejected(record)
                self.assertIn(code, report["rejected"][0]["error"])

    # Negative: a return under another labeller's directory, an unknown packet, or a duplicate key.
    def test_misplaced_and_duplicate_returns_rejected(self) -> None:
        packet_id = next(iter(self.fixture.packets))
        good = self.fixture.toy_return(packet_id)
        self.complete()
        right = self.fixture.root / "labels" / "human" / "returns" / good["labeller_id"] / f"{packet_id}.json"
        right.unlink()
        self.fixture.write_return(packet_id, good, labeller="adj-1")
        report = json.loads(self.fixture.intake().stdout)
        self.assertIn(packet_id, report["missing"])
        self.assertIn("labeller_directory_mismatch", report["rejected"][0]["error"])
        self.setUp()
        self.complete()
        path = self.fixture.write_return(packet_id, good)
        path.write_text(path.read_text()[:-2] + ', "ambiguous": false}\n')
        report = json.loads(self.fixture.intake().stdout)
        self.assertIn("duplicate_key", report["rejected"][0]["error"])

    # Negative: an auditor return to an adjudication packet is a role mismatch.
    def test_role_mismatch_rejected(self) -> None:
        self.complete()
        adjudication = next(p for p, e in self.fixture.packets.items() if e["role"] == "adjudicator")
        packets = copy.deepcopy(self.fixture.packets)
        packets[adjudication]["labeller_id"] = "aud-1"
        record = dict(self.fixture.toy_return(adjudication), labeller_id="aud-1")
        self.fixture.write_return(adjudication, record, labeller="aud-1")
        index = write_json(self.fixture.root / "packets-index.json", packets)
        result = run_tool("validate-intake", self.fixture.root, "--frozen", self.fixture.frozen, "--auth",
                          self.fixture.auth_file(), "--packets", index)
        report = json.loads(result.stdout)
        self.assertTrue(any("role_mismatch" in r["error"] for r in report["rejected"]))

    # Negative: an agent-written roster that is not the owner-pinned bytes is refused.
    def test_unpinned_roster_refused(self) -> None:
        self.complete()
        roster_path = self.fixture.root / "labels" / "human" / "roster.json"
        original = roster_path.read_bytes()
        try:
            extra = copy.deepcopy(ROSTER)
            extra["labellers"].append({"id": "agent-1", "display_name": "Agent", "role": "auditor"})
            write_json(roster_path, extra)
            self.assertRefused(self.fixture.intake(), "roster_not_owner_pinned")
        finally:
            roster_path.write_bytes(original)

    # Negative: human intake under a model-consensus record is refused.
    def test_roster_under_model_consensus_refused(self) -> None:
        self.complete()
        auth = copy.deepcopy(self.fixture.auth)
        auth["human_labelling"] = {"mode": "model-consensus", "owner_acknowledges_label": "agreement with model consensus"}
        self.assertRefused(self.fixture.intake(auth), "roster_without_human_authorization")


class AuthorizationTests(ContractTestCase):
    # Positive control: the owner record with a pinned roster passes preflight and makes no call.
    def test_valid_authorization_passes_preflight(self) -> None:
        result = self.fixture.preflight()
        self.assertAccepted(result)
        self.assertEqual(json.loads(result.stdout)["live_calls_made"], 0)

    # Negative: no record at all refuses before the first call.
    def test_missing_authorization_refused(self) -> None:
        result = run_tool("preflight", "--auth", self.fixture.root / "absent.json", "--frozen", self.fixture.frozen)
        self.assertRefused(result, "authorization_missing")

    # Negative: each mismatched field of the record refuses with its own code.
    def test_mismatched_authorization_fields(self) -> None:
        def changed(path: list[str], value: object) -> dict[str, object]:
            auth = copy.deepcopy(self.fixture.auth)
            target = auth
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            return auth

        cases = [
            (["task_id"], "TASK-261005-1v181c", "authorization_scope"),
            (["spec_sha256"], "0" * 64, "authorization_spec_mismatch"),
            (["core_sha256"], "f6adb238f963583fbbae8bd27cb3574eebc163a9f9186b2ef1b99ee1b3dc9db7",
             "authorization_core_mismatch"),
            (["call_cap"], 4501, "authorization_cap_mismatch"),
            (["call_cap"], 4499, "authorization_cap_mismatch"),
            (["call_cap"], True, "authorization_cap_mismatch"),
            (["roles", "labeller_L2", "family"], "fam-b", "labellers_not_independent"),
            (["roles", "labeller_L1", "family"], "fam-o", "labeller_family_collides"),
            (["roles", "labeller_L2", "family"], "fam-e", "labeller_family_collides"),
            (["roles", "author", "credential_ref"], "sk-live-abcdefghijkl", "credential_value_not_reference"),
            (["roles", "author", "credential_ref"], "env:sk-abcdefghijklmnop", "credential_value_not_reference"),
            (["roles", "author", "credential_ref"], "hunter2-plain-password", "credential_value_not_reference"),
            (["roles", "author", "credential_ref"], "hunter2 env:AUTHOR_KEY", "credential_value_not_reference"),
            (["roles", "author", "credential_ref"], "env:AUTHOR_KEY=hunter2", "credential_value_not_reference"),
            (["roles", "author", "model_id"], "", "authorization_role_incomplete"),
            (["human_labelling"], {"mode": "agent-fallback"}, "human_labelling_decision_missing"),
            (["human_labelling"], {"mode": "model-consensus", "owner_acknowledges_label": "accuracy"},
             "model_consensus_not_acknowledged"),
            (["value_judgments", "decision"], "proposed", "value_judgments_not_accepted"),
            (["value_judgments", "practical_threshold"], 0.10, "value_judgments_not_accepted"),
            (["value_judgments", "delta_margin"], 0.05, "value_judgments_not_accepted"),
            (["sealing", "setup_verified_by_owner"], False, "sealing_not_ready"),
            (["approved_by"], "agent", "authorization_not_owner"),
            (["approved_at"], "soon", "bad_timestamp"),
        ]
        for path, value, code in cases:
            with self.subTest(field=".".join(path), value=value):
                self.assertRefused(self.fixture.preflight(changed(path, value)), code)

    # Negative: human mode without a roster file refuses; model-consensus mode needs none.
    def test_roster_requirement_follows_decision(self) -> None:
        self.assertRefused(self.fixture.preflight(roster=False), "roster_missing")
        auth = copy.deepcopy(self.fixture.auth)
        auth["human_labelling"] = {"mode": "model-consensus", "owner_acknowledges_label": "agreement with model consensus"}
        self.assertAccepted(self.fixture.preflight(auth, roster=False))


class LedgerTests(ContractTestCase):
    # Positive control: ok, a transport failure and its single retry count as 3 of 4500.
    def test_valid_ledger_counts_retries(self) -> None:
        result = self.fixture.ledger([call("a1"), call("a2", outcome="transport_failure"), call("a3", retry_of="a2")])
        self.assertAccepted(result)
        self.assertEqual(json.loads(result.stdout)["remaining"], 4497)

    # Boundary: exactly 4500 calls pass; 4501 refuse with call_cap_exceeded.
    def test_cap_boundary(self) -> None:
        lines = [call(f"c{i}") for i in range(4500)]
        self.assertAccepted(self.fixture.ledger(lines))
        self.assertRefused(self.fixture.ledger(lines + [call("c4500")]), "call_cap_exceeded")

    # Negative: retry of a semantic failure, a second retry, a retry of a retry, or a cross-slot retry.
    def test_retry_rules(self) -> None:
        base = [call("a1", outcome="transport_failure"), call("s1", outcome="semantic_failure")]
        cases = [
            [call("r", retry_of="s1")],
            [call("r1", retry_of="a1"), call("r2", retry_of="a1")],
            [call("r1", retry_of="a1", outcome="transport_failure"), call("r2", retry_of="r1")],
            [call("r1", retry_of="a1", slot="C-en-01-v02")],
            [call("r1", retry_of="missing")],
        ]
        for extra in cases:
            with self.subTest(extra=extra):
                self.assertRefused(self.fixture.ledger(base + extra), "retry_not_allowed")

    # Negative: an unauthorized model, a model under the wrong role, a duplicate call ID, or a malformed line.
    def test_ledger_identity(self) -> None:
        self.assertRefused(self.fixture.ledger([call("a", model="other-model")]), "unauthorized_model")
        self.assertRefused(self.fixture.ledger([call("a", role="labeller_L1")]), "unauthorized_model")
        self.assertRefused(self.fixture.ledger([call("a"), call("a")]), "duplicate_call_id")
        self.assertRefused(self.fixture.ledger(['{"call_id": "a", "call_id": "b"}']), "duplicate_key")
        self.assertRefused(self.fixture.ledger([dict(call("a"), cost=1)]), "unknown_key")

    # Negative: a ledger without an authorization record is refused.
    def test_ledger_without_authorization(self) -> None:
        path = self.fixture.root / "ledger.jsonl"
        path.write_text(json.dumps(call("a")) + "\n")
        result = run_tool("validate-ledger", path, "--frozen", self.fixture.frozen, "--auth",
                          self.fixture.root / "absent.json")
        self.assertRefused(result, "authorization_missing")


BEHAVIORAL_CLASSES = [
    "FrozenFrameTests", "CorpusSchemaTests", "PairingAndCountTests", "DomainAndContaminationTests",
    "CommitmentTests", "IntakeTests", "AuthorizationTests", "LedgerTests",
]

# Each mutant keeps its gate present and narrows it to admit one member of the class it must reject.
# Columns: needle in tools/corpus_contract.py, replacement, the named test that must fail.
NARROWING_MUTANTS = [
    ("if key in seen:", "if key in seen and key != \"schema\":", "test_duplicate_key_rejected"),
    ('unknown = keys - required - optional', 'unknown = keys - required - optional - {"intended"}',
     "test_unknown_keys_rejected"),
    ('if doc["invariant_key"] not in frame["taxonomy"]:',
     'if doc["invariant_key"] not in frame["taxonomy"] and doc["invariant_key"] != "concrete-problem":',
     "test_unknown_invariant_rejected"),
    ("if not WORDS_MIN <= words <= WORDS_MAX:", "if not WORDS_MIN - 1 <= words <= WORDS_MAX:",
     "test_word_count_bounds"),
    ("if numeric < NUMERIC_FACTS_MIN:", "if numeric < NUMERIC_FACTS_MIN - 1:", "test_fact_inventory_floors"),
    ('if doc["text_sha256"] in hashes:', 'if doc["text_sha256"] in hashes and doc["partition"] != "C":',
     "test_duplicate_id_and_content_rejected"),
    ('for field in ("partition", "language", "invariant_key", "domain"):',
     'for field in ("partition", "language", "invariant_key"):', "test_twin_pairing_rules"),
    ('if Counter(NUMERIC_TOKEN.findall(doc["text"])) != Counter(NUMERIC_TOKEN.findall(source["text"])):',
     'if set(NUMERIC_TOKEN.findall(doc["text"])) - {"7"} != set(NUMERIC_TOKEN.findall(source["text"])):',
     "test_twin_unlisted_numeric_change_rejected"),
    ("first = sorted(cell[\"violating\"])[:want_twins]", "first = sorted(docs[t][\"twin_of\"] for t in cell[\"twin\"])",
     "test_twins_must_pair_first_by_id"),
    ('if count > prereg["labels"]["max_excluded_invariants_per_language"]:',
     'if count > prereg["labels"]["max_excluded_invariants_per_language"] + 1:', "test_exclusions"),
    ('if owner_partition.get(folded) != doc["partition"]:',
     'if owner_partition.get(folded) != doc["partition"] and doc["partition"] != "M":',
     "test_domain_partition_mismatch"),
    ("if len(partitions) > 1:", "if len(partitions) > 1 and \"H\" not in partitions:", "test_cross_partition_ngram"),
    ("if not all(word in STOPWORDS for word in gram):", "if not any(word in STOPWORDS for word in gram):",
     "test_reference_ngram_from_frozen_survivor"),
    ("if not root.is_dir():", "if not root.is_dir() and root.name != \"absent\":",
     "test_missing_reference_root_refused"),
    ("if observed != commitment[\"documents\"] or bundle != commitment[\"bundle_sha256\"]:",
     "if set(observed) - set(commitment[\"documents\"]):", "test_holdout_commitment_binding"),
    ('if doc["id"] in serialized:', 'if doc["id"] in serialized and "(" not in serialized:',
     "test_packets_are_blind"),
    ('if record["packet_sha256"] != entry["sha256"]:',
     'if record["packet_sha256"] != entry["sha256"] and record["packet_sha256"] != "0" * 64:',
     "test_malformed_returns_rejected"),
    ('if roles[record["labeller_id"]] != entry["role"]:',
     'if roles[record["labeller_id"]] != entry["role"] and roles[record["labeller_id"]] != "auditor":',
     "test_role_mismatch_rejected"),
    ('missing = sorted(set(packets) - set(accepted))', 'missing = sorted(set(packets) - set(accepted))[1:]',
     "test_missing_return_blocks_and_names_packet"),
    ('if sha256_bytes(roster_bytes) != auth["human_labelling"]["roster_sha256"]:',
     'if sha256_bytes(roster_bytes) != auth["human_labelling"]["roster_sha256"] and b"agent-1" not in roster_bytes:',
     "test_unpinned_roster_refused"),
    ('or auth["call_cap"] != prereg["call_caps"]["stage2"]:', 'or auth["call_cap"] > prereg["call_caps"]["stage2"]:',
     "test_mismatched_authorization_fields"),
    ("if l1 == l2:", "if l1 == l2 and l1 != \"fam-b\":", "test_mismatched_authorization_fields"),
    ('or not CREDENTIAL_REF.match(role["credential_ref"]):', 'or not role["credential_ref"].strip():',
     "test_mismatched_authorization_fields"),
    ('if values["decision"] != "accept" or', 'if values["decision"] not in ("accept", "proposed") or',
     "test_mismatched_authorization_fields"),
    ('if not auth_path.is_file():', 'if not auth_path.is_file() and auth_path.name != "absent.json":',
     "test_missing_authorization_refused"),
    ("if len(entries) > cap:", "if len(entries) > cap + 1:", "test_cap_boundary"),
    ('if original is None or original["outcome"] != "transport_failure" or "retry_of" in original:',
     'if original is None or original["outcome"] == "ok" or "retry_of" in original:', "test_retry_rules"),
    ('if entry["retry_of"] in retried or original["slot"] != entry["slot"]:',
     'if original["slot"] != entry["slot"]:', "test_retry_rules"),
    ("if actual != expected:", "if actual != expected and name != \"CORE.md\":",
     "test_trunk_core_is_refused_as_study_core"),
]

# Token-preserving mutants: the searched-for literal stays in source and behavior changes.
TOKEN_PRESERVING_MUTANTS = [
    ('if doc["id"] in serialized:', 'if doc["id"] in serialized.split():', "test_packets_are_blind"),
    ('"response_schema"}, set(),\n           "packet")', '"response_schema"}, {"partition"},\n           "packet")',
     "test_packets_are_blind"),
    ('CREDENTIAL_REF = re.compile(r"^(env|keychain|op|file):[A-Za-z0-9_.:/@-]{1,200}$")',
     'CREDENTIAL_REF = re.compile(r"^(env|keychain|op|file):[A-Za-z0-9_.:/@-]{1,200}")',
     "test_mismatched_authorization_fields"),
]


def run_mutant(needle: str, replacement: str, frozen: Path) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for directory in ("cores", "fixtures", "tests", "tools", ".spec"):
            shutil.copytree(REPOSITORY_ROOT / directory, root / directory,
                            ignore=shutil.ignore_patterns("__pycache__"))
        tool = root / "tools" / "corpus_contract.py"
        source = tool.read_text(encoding="utf-8")
        if source.count(needle) != 1:
            raise AssertionError(f"mutation needle not unique: {needle}")
        tool.write_text(source.replace(needle, replacement), encoding="utf-8")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **{FROZEN_ENV: str(frozen)})
        return subprocess.run([sys.executable, "-m", "unittest", *(f"tests.test_corpus_contract.{c}"
                                                                    for c in BEHAVIORAL_CLASSES)],
                              cwd=root, capture_output=True, text=True, check=False, env=env)


@unittest.skipIf(os.environ.get(FROZEN_ENV), "inside a mutant run")
class MutantTests(unittest.TestCase):
    # Claim: every narrowing and token-preserving mutant is killed by its named behavioral test.
    def test_every_mutant_is_killed_by_named_test(self) -> None:
        frozen = frozen_dir()
        mutants = NARROWING_MUTANTS + TOKEN_PRESERVING_MUTANTS
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
            results = list(pool.map(lambda m: run_mutant(m[0], m[1], frozen), mutants))
        report = []
        for (needle, _, test_name), result in zip(mutants, results):
            killed = result.returncode != 0 and f"FAIL: {test_name} (" in result.stderr
            report.append((killed, test_name, needle))
        survivors = [r for r in report if not r[0]]
        out = REPOSITORY_ROOT / ".temp" / "TASK-261005-4fnazn" / "mutants.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps([{"killed": k, "test": t, "needle": n} for k, t, n in report], indent=2))
        self.assertEqual(survivors, [], "surviving mutants")


if __name__ == "__main__":
    unittest.main()
