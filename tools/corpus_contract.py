#!/usr/bin/env python3
"""Offline stage-2 corpus contract for SC-DEVWRITER-STAGED-VALIDATION v1.2.

This tool enforces the deterministic part of the preregistered corpus contract
before any corpus document exists. It makes no model call and never writes a
label. Every refusal is a named ``ContractError`` code; the CLI exits 1 on a
refusal and 0 only when every check of the subcommand held.

Subcommands:
  materialize-frozen --out DIR      bytes of the v27 study core, taxonomy and
                                    v26 survivors from commit 076f020, hash-checked
  validate-corpus MANIFEST --frozen DIR [--reference ROOT ...]
  validate-intake ROOT --frozen DIR --packets PACKETS.json
  validate-ledger LEDGER.jsonl --auth AUTH.json
  preflight --auth AUTH.json --frozen DIR [--roster ROSTER.json]

What a pass proves: the inputs satisfy the contract encoded here. It does not
prove that any label, document or fact inventory is semantically right.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = REPOSITORY_ROOT / ".spec" / "STORY-261005-3o3qnu"
PREREG_JSON = SPEC_DIR / "validation-preregistration.json"
PREREG_JSON_SHA256 = "b2b0355809c2beb7e71d886ac4c52109f6876f1b060b1c7c6fc51bc6dd8ed7f9"
FROZEN_COMMIT = "076f020"
FROZEN_CORE_SHA256 = "3a9bbe4b2acf7c04ffd781a3969b923020b1e3aa2ba1b1e6444903408c9e18f4"
FROZEN_TAXONOMY_SHA256 = "ad18e4befc188482aadfdf5821b4e5ec56724dc53458be3c524f57dc653c6fa8"
STAGE2_TASK_ID = "TASK-261005-3avqf4"
FROZEN_SURVIVORS = "tests/fixtures/v26-survivors"
REFERENCE_ROOTS = ("cores/developer-writer/cases", "fixtures/blog")

PARTITIONS = ("C", "M", "H")
LANGUAGES = ("en", "ru")
WORDS_MIN, WORDS_MAX = 250, 600
FACTS_MIN, NUMERIC_FACTS_MIN = 5, 2
DOMAINS_PER_CELL = 14
EXCLUSION_REASONS = ("ambiguous-label", "oracle-unreliable", "short-after-replacement")
DOC_ID = re.compile(r"^(C|M|H)-(en|ru)-(0[1-9]|1[0-2])-(v|t)([0-9]{2})$")
ISO_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")
CREDENTIAL_REF = re.compile(r"^(env|keychain|op|file):[A-Za-z0-9_.:/@-]{1,200}$")
SECRET_SHAPES = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|AKIA[0-9A-Z]{12,}|-----BEGIN|xox[bp]-|ghp_[A-Za-z0-9]{8,})")
NUMERIC_TOKEN = re.compile(r"\d+(?:[.,]\d+)*")
_STOPWORD_TEXT = (
    "a an the of to in on at for and or but is are was were be been it this that "
    "with as by from not no so if then than into over its their there these those "
    "и в во на с со к по из за от до не но а что как это то же ли для при о об"
)
STOPWORDS = frozenset(_STOPWORD_TEXT.split())


class ContractError(ValueError):
    """A named, fail-closed contract refusal."""

    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


# --- strict parsing -------------------------------------------------------


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for key, value in pairs:
        if key in seen:
            raise ContractError("duplicate_key", key)
        seen[key] = value
    return seen


def load_strict(path: Path) -> Any:
    """Parse JSON fail-closed. A failed read is a refusal, never an absence."""

    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ContractError("unreadable", f"{path}: {error.strerror}") from None
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicates)
    except json.JSONDecodeError as error:
        raise ContractError("malformed_json", f"{path}: {error.msg}") from None


def closed(record: Any, required: set[str], optional: set[str], where: str) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise ContractError("not_an_object", where)
    keys = set(record)
    unknown = keys - required - optional
    if unknown:
        raise ContractError("unknown_key", f"{where}: {sorted(unknown)}")
    missing = required - keys
    if missing:
        raise ContractError("missing_key", f"{where}: {sorted(missing)}")
    return record


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def content_sha256(text: str) -> str:
    return sha256_bytes(normalize_text(text).encode("utf-8"))


# --- frozen study frame ---------------------------------------------------


def load_prereg() -> dict[str, Any]:
    try:
        data = PREREG_JSON.read_bytes()
    except OSError as error:
        raise ContractError("unreadable", f"{PREREG_JSON}: {error.strerror}") from None
    if sha256_bytes(data) != PREREG_JSON_SHA256:
        raise ContractError("prereg_hash_mismatch", str(PREREG_JSON))
    prereg = load_strict(PREREG_JSON)
    if prereg.get("version") != "1.2" or prereg.get("live_calls_authorized") is not False:
        raise ContractError("prereg_identity", "expected version 1.2 with live calls unauthorized")
    return prereg


def load_frozen(frozen_dir: Path) -> dict[str, Any]:
    """Return the v27 study frame: taxonomy keys bound to the frozen hashes."""

    hashes = {}
    for name, expected in (("CORE.md", FROZEN_CORE_SHA256), ("taxonomy.json", FROZEN_TAXONOMY_SHA256)):
        try:
            data = (frozen_dir / name).read_bytes()
        except OSError as error:
            raise ContractError("unreadable", f"{frozen_dir / name}: {error.strerror}") from None
        actual = sha256_bytes(data)
        if actual != expected:
            raise ContractError("frozen_hash_mismatch", f"{name}: {actual}")
        hashes[name] = actual
    taxonomy = load_strict(frozen_dir / "taxonomy.json")
    entries = {}
    for entry in taxonomy:
        entries[entry["key"]] = {"id": entry["id"], "description": entry["description"]}
    prereg = load_prereg()
    if len(entries) != prereg["invariant_count"]:
        raise ContractError("taxonomy_count", str(len(entries)))
    return {"taxonomy": entries, "hashes": hashes, "prereg": prereg, "dir": frozen_dir}


def materialize_frozen(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = ["cores/developer-writer/CORE.md", "cores/developer-writer/taxonomy.json",
             "tools/evaluate_mutations.py"]
    listing = _git("ls-tree", "-r", "--name-only", FROZEN_COMMIT, FROZEN_SURVIVORS).decode().split()
    if not listing:
        raise ContractError("unreadable", f"{FROZEN_COMMIT}:{FROZEN_SURVIVORS} has no files")
    for path in paths + listing:
        data = _git("show", f"{FROZEN_COMMIT}:{path}")
        target = out_dir / (Path(path).name if path in paths else Path("v26-survivors") / Path(path).name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    load_frozen(out_dir)


def _git(*arguments: str) -> bytes:
    result = subprocess.run(["git", *arguments], cwd=REPOSITORY_ROOT, capture_output=True, check=False)
    if result.returncode != 0:
        raise ContractError("unreadable", f"git {' '.join(arguments)}: {result.stderr.decode().strip()}")
    return result.stdout


# --- corpus manifest ------------------------------------------------------


def expected_cell_counts(prereg: dict[str, Any], partition: str) -> tuple[int, int]:
    spec = prereg["partitions"][partition]
    return spec["violating_per_cell"], spec["twins_per_cell"]


def assign_domains(seed: str, cell: str, domains: list[str]) -> dict[str, str]:
    """Deterministic C/M/H assignment of a cell's 14 domains from the manifest seed."""

    ordered = sorted(domains)
    random.Random(sha256_bytes(f"{seed}|{cell}".encode())).shuffle(ordered)
    return {domain: ("C" if index < 4 else "M" if index < 8 else "H") for index, domain in enumerate(ordered)}


def validate_document(doc: Any, frame: dict[str, Any]) -> dict[str, Any]:
    closed(doc, {"id", "partition", "language", "invariant_key", "kind", "domain", "text",
                 "text_sha256", "facts"}, {"twin_of"}, "document")
    match = DOC_ID.match(doc["id"]) if isinstance(doc["id"], str) else None
    if not match:
        raise ContractError("bad_document_id", repr(doc["id"]))
    if doc["partition"] not in PARTITIONS:
        raise ContractError("unknown_partition", f"{doc['id']}: {doc['partition']!r}")
    if doc["language"] not in LANGUAGES:
        raise ContractError("unknown_language", f"{doc['id']}: {doc['language']!r}")
    if doc["invariant_key"] not in frame["taxonomy"]:
        raise ContractError("unknown_invariant", f"{doc['id']}: {doc['invariant_key']!r}")
    if doc["kind"] not in ("violating", "twin"):
        raise ContractError("unknown_kind", f"{doc['id']}: {doc['kind']!r}")
    number = frame["taxonomy"][doc["invariant_key"]]["id"].rsplit("-", 1)[1]
    kind_letter = "v" if doc["kind"] == "violating" else "t"
    if (match[1], match[2], match[3], match[4]) != (doc["partition"], doc["language"], number, kind_letter):
        raise ContractError("id_field_mismatch", doc["id"])
    if (doc["kind"] == "twin") != ("twin_of" in doc):
        raise ContractError("twin_of_misuse", doc["id"])
    if not isinstance(doc["text"], str) or not isinstance(doc["domain"], str) or not doc["domain"].strip():
        raise ContractError("bad_field_type", doc["id"])
    words = len(doc["text"].split())
    if not WORDS_MIN <= words <= WORDS_MAX:
        raise ContractError("word_count", f"{doc['id']}: {words}")
    if doc["text_sha256"] != content_sha256(doc["text"]):
        raise ContractError("content_hash_mismatch", doc["id"])
    validate_facts(doc)
    return doc


def validate_facts(doc: dict[str, Any]) -> None:
    facts = doc["facts"]
    if not isinstance(facts, list) or len(facts) < FACTS_MIN:
        raise ContractError("too_few_facts", doc["id"])
    numeric = 0
    ids = set()
    for fact in facts:
        closed(fact, {"id", "source_quote", "numeric_tokens"}, set(), f"{doc['id']} fact")
        quote = fact["source_quote"]
        if not isinstance(quote, str) or not quote.strip() or normalize_text(quote) not in normalize_text(doc["text"]):
            raise ContractError("fact_quote_not_verbatim", f"{doc['id']}: {fact['id']}")
        if not isinstance(fact["numeric_tokens"], list):
            raise ContractError("bad_field_type", f"{doc['id']}: {fact['id']}")
        if fact["id"] in ids:
            raise ContractError("duplicate_fact_id", f"{doc['id']}: {fact['id']}")
        ids.add(fact["id"])
        for token in fact["numeric_tokens"]:
            if not isinstance(token, str) or not NUMERIC_TOKEN.fullmatch(token):
                raise ContractError("bad_numeric_token", f"{doc['id']}: {token!r}")
            if token not in NUMERIC_TOKEN.findall(quote):
                raise ContractError("numeric_token_not_in_text", f"{doc['id']}: {token}")
        if fact["numeric_tokens"]:
            numeric += 1
    if numeric < NUMERIC_FACTS_MIN:
        raise ContractError("too_few_numeric_facts", doc["id"])


def validate_corpus(manifest: Any, frame: dict[str, Any], reference_texts: list[str]) -> dict[str, Any]:
    prereg = frame["prereg"]
    closed(manifest, {"schema", "spec_version", "partition_seed", "domains", "exclusions", "documents"},
           set(), "manifest")
    if manifest["schema"] != "corpus-manifest/1" or manifest["spec_version"] != prereg["version"]:
        raise ContractError("manifest_identity", f"{manifest['schema']!r} {manifest['spec_version']!r}")
    if not isinstance(manifest["partition_seed"], str) or len(manifest["partition_seed"]) < 16:
        raise ContractError("weak_partition_seed", "seed must be a fixed string of >= 16 chars")

    excluded = set()
    per_language = Counter()
    for exclusion in manifest["exclusions"]:
        closed(exclusion, {"invariant_key", "language", "reason"}, set(), "exclusion")
        if exclusion["invariant_key"] not in frame["taxonomy"] or exclusion["language"] not in LANGUAGES:
            raise ContractError("unknown_exclusion", repr(exclusion))
        if exclusion["reason"] not in EXCLUSION_REASONS:
            raise ContractError("unknown_exclusion_reason", repr(exclusion["reason"]))
        cell = (exclusion["invariant_key"], exclusion["language"])
        if cell in excluded:
            raise ContractError("duplicate_exclusion", repr(cell))
        excluded.add(cell)
        per_language[exclusion["language"]] += 1
    for language, count in per_language.items():
        if count > prereg["labels"]["max_excluded_invariants_per_language"]:
            raise ContractError("corpus-insufficient", f"{language}: {count} excluded invariants")

    docs: dict[str, dict[str, Any]] = {}
    hashes: dict[str, str] = {}
    for raw in manifest["documents"]:
        doc = validate_document(raw, frame)
        if doc["id"] in docs:
            raise ContractError("duplicate_document_id", doc["id"])
        if doc["text_sha256"] in hashes:
            raise ContractError("duplicate_content", f"{doc['id']} == {hashes[doc['text_sha256']]}")
        docs[doc["id"]] = doc
        hashes[doc["text_sha256"]] = doc["id"]
        if (doc["invariant_key"], doc["language"]) in excluded:
            raise ContractError("document_in_excluded_cell", doc["id"])

    validate_twins(docs)
    validate_counts(docs, excluded, frame)
    validate_domains(manifest, docs, excluded, frame)
    validate_contamination(docs, reference_texts, prereg["contamination_ngram"])
    return {"documents": len(docs), "holdout_commitment": holdout_commitment(docs)}


def validate_twins(docs: dict[str, dict[str, Any]]) -> None:
    twinned = set()
    for doc in docs.values():
        if doc["kind"] != "twin":
            continue
        source = docs.get(doc["twin_of"])
        if source is None or source["kind"] != "violating":
            raise ContractError("twin_without_violating", doc["id"])
        if doc["twin_of"] in twinned:
            raise ContractError("duplicate_twin", doc["id"])
        twinned.add(doc["twin_of"])
        for field in ("partition", "language", "invariant_key", "domain"):
            if doc[field] != source[field]:
                raise ContractError("twin_crosses_" + field, doc["id"])
        if doc["id"].rsplit("t", 1)[1] != source["id"].rsplit("v", 1)[1]:
            raise ContractError("twin_sequence_mismatch", doc["id"])
        if _fact_signature(doc) != _fact_signature(source):
            raise ContractError("twin_fact_mismatch", doc["id"])
        if Counter(NUMERIC_TOKEN.findall(doc["text"])) != Counter(NUMERIC_TOKEN.findall(source["text"])):
            raise ContractError("twin_numeric_mismatch", doc["id"])


def _fact_signature(doc: dict[str, Any]) -> list[tuple[str, tuple[str, ...]]]:
    return sorted((fact["id"], tuple(fact["numeric_tokens"])) for fact in doc["facts"])


def validate_counts(docs: dict[str, dict[str, Any]], excluded: set, frame: dict[str, Any]) -> None:
    cells: dict[tuple, dict[str, list[str]]] = {}
    for doc in docs.values():
        cell = cells.setdefault((doc["partition"], doc["invariant_key"], doc["language"]),
                                {"violating": [], "twin": []})
        cell[doc["kind"]].append(doc["id"])
    for partition in PARTITIONS:
        want_violating, want_twins = expected_cell_counts(frame["prereg"], partition)
        for key in frame["taxonomy"]:
            for language in LANGUAGES:
                if (key, language) in excluded:
                    continue
                cell = cells.get((partition, key, language), {"violating": [], "twin": []})
                if len(cell["violating"]) != want_violating or len(cell["twin"]) != want_twins:
                    raise ContractError(
                        "cell_count",
                        f"{partition}/{key}/{language}: {len(cell['violating'])}v {len(cell['twin'])}t "
                        f"(want {want_violating}v {want_twins}t)")
                first = sorted(cell["violating"])[:want_twins]
                if sorted(docs[t]["twin_of"] for t in cell["twin"]) != first:
                    raise ContractError("twin_not_first_by_id", f"{partition}/{key}/{language}")


def validate_domains(manifest: dict[str, Any], docs: dict[str, dict[str, Any]], excluded: set,
                     frame: dict[str, Any]) -> None:
    domains = manifest["domains"]
    if not isinstance(domains, dict):
        raise ContractError("not_an_object", "domains")
    owner_partition: dict[str, str] = {}
    for key in frame["taxonomy"]:
        for language in LANGUAGES:
            if (key, language) in excluded:
                continue
            cell = f"{key}/{language}"
            cell_domains = domains.get(cell)
            if not isinstance(cell_domains, list) or len(cell_domains) != DOMAINS_PER_CELL \
                    or len({normalize_text(d).casefold() for d in cell_domains}) != DOMAINS_PER_CELL:
                raise ContractError("cell_domains", cell)
            for domain, partition in assign_domains(manifest["partition_seed"], cell, cell_domains).items():
                folded = normalize_text(domain).casefold()
                if owner_partition.setdefault(folded, partition) != partition:
                    raise ContractError("domain_crosses_partitions", domain)
    extra = set(domains) - {f"{k}/{l}" for k in frame["taxonomy"] for l in LANGUAGES if (k, l) not in excluded}
    if extra:
        raise ContractError("unknown_domain_cell", repr(sorted(extra)))
    used: dict[tuple, str] = {}
    for doc in sorted(docs.values(), key=lambda d: d["id"]):
        folded = normalize_text(doc["domain"]).casefold()
        if owner_partition.get(folded) != doc["partition"]:
            raise ContractError("domain_partition_mismatch", doc["id"])
        if doc["kind"] == "violating":
            slot = (doc["invariant_key"], doc["language"], folded)
            if slot in used:
                raise ContractError("domain_reused_in_cell", f"{doc['id']} and {used[slot]}")
            used[slot] = doc["id"]


def ngrams(text: str, size: int) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", normalize_text(text).casefold())
    grams = set()
    for index in range(len(words) - size + 1):
        gram = tuple(words[index:index + size])
        if not all(word in STOPWORDS for word in gram):
            grams.add(gram)
    return grams


def validate_contamination(docs: dict[str, dict[str, Any]], reference_texts: list[str], size: int) -> None:
    owners: dict[tuple[str, ...], set[str]] = {}
    for doc in docs.values():
        for gram in ngrams(doc["text"], size):
            owners.setdefault(gram, set()).add(doc["partition"])
    for gram, partitions in owners.items():
        if len(partitions) > 1:
            raise ContractError("cross_partition_ngram", f"{sorted(partitions)}: {' '.join(gram)}")
    reference = set()
    for text in reference_texts:
        reference |= ngrams(text, size)
    for doc in docs.values():
        shared = ngrams(doc["text"], size) & reference
        if shared:
            raise ContractError("reference_ngram", f"{doc['id']}: {' '.join(min(shared))}")


def load_reference_texts(roots: list[Path]) -> list[str]:
    """Read every file under each reference root. A missing root is a refusal."""

    texts = []
    for root in roots:
        if not root.is_dir():
            raise ContractError("reference_root_missing", str(root))
        files = sorted(path for path in root.rglob("*") if path.is_file())
        if not files:
            raise ContractError("reference_root_empty", str(root))
        for path in files:
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as error:
                raise ContractError("unreadable", f"{path}: {error}") from None
            texts.extend(_json_strings(load_strict(path)) if path.suffix == ".json" else [text])
    return texts


def _json_strings(value: Any) -> list[str]:
    """Each JSON string is compared on its own, so n-grams never span field boundaries."""

    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [text for item in value for text in _json_strings(item)]
    return []


def holdout_commitment(docs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    holdout = {doc_id: doc["text_sha256"] for doc_id, doc in sorted(docs.items()) if doc["partition"] == "H"}
    bundle = json.dumps(holdout, sort_keys=True, separators=(",", ":")).encode()
    return {"documents": holdout, "bundle_sha256": sha256_bytes(bundle)}


def verify_unsealed(unsealed: list[dict[str, Any]], commitment: dict[str, Any]) -> None:
    """Stage-5 check: unsealed H must reproduce the stage-2 commitment exactly."""

    observed = {doc["id"]: content_sha256(doc["text"]) for doc in unsealed}
    if len(observed) != len(unsealed):
        raise ContractError("contaminated", "duplicate holdout id after unseal")
    bundle = sha256_bytes(json.dumps(observed, sort_keys=True, separators=(",", ":")).encode())
    if observed != commitment["documents"] or bundle != commitment["bundle_sha256"]:
        raise ContractError("contaminated", "unsealed holdout does not match commitment")


# --- blind human intake ---------------------------------------------------


def validate_roster(roster: Any, auth: dict[str, Any] | None, roster_bytes: bytes) -> dict[str, str]:
    closed(roster, {"schema", "labellers"}, set(), "roster")
    if roster["schema"] != "human-roster/1":
        raise ContractError("roster_identity", repr(roster["schema"]))
    if auth is None or auth["human_labelling"]["mode"] != "human":
        raise ContractError("roster_without_human_authorization", "no owner record selects human labelling")
    if sha256_bytes(roster_bytes) != auth["human_labelling"]["roster_sha256"]:
        raise ContractError("roster_not_owner_pinned", "roster bytes differ from the owner-pinned hash")
    roles = {}
    for entry in roster["labellers"]:
        closed(entry, {"id", "display_name", "role"}, set(), "roster entry")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,40}", entry["id"]) or entry["id"] in roles:
            raise ContractError("bad_labeller_id", repr(entry["id"]))
        if entry["role"] not in ("auditor", "adjudicator"):
            raise ContractError("unknown_role", repr(entry["role"]))
        roles[entry["id"]] = entry["role"]
    return roles


def build_packet(doc: dict[str, Any], labeller_id: str, frame: dict[str, Any], salt: str) -> dict[str, Any]:
    """A blind packet: text, taxonomy descriptions and schema only."""

    packet_id = sha256_bytes(f"{salt}|{doc['id']}|{labeller_id}".encode())[:20]
    return {
        "schema": "label-packet/1",
        "packet_id": packet_id,
        "labeller_id": labeller_id,
        "text": doc["text"],
        "invariants": {key: entry["description"] for key, entry in sorted(frame["taxonomy"].items())},
        "response_schema": "label-return/1",
    }


def packet_bytes(packet: dict[str, Any]) -> bytes:
    return (json.dumps(packet, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def check_packet_blind(packet: dict[str, Any], doc: dict[str, Any]) -> None:
    closed(packet, {"schema", "packet_id", "labeller_id", "text", "invariants", "response_schema"}, set(),
           "packet")
    serialized = json.dumps(packet, ensure_ascii=False)
    if doc["id"] in serialized:
        raise ContractError("packet_not_blind", packet["packet_id"])


def validate_return(record: Any, path: Path, packets: dict[str, dict[str, Any]], roles: dict[str, str],
                    frame: dict[str, Any]) -> dict[str, Any]:
    closed(record, {"schema", "packet_id", "packet_sha256", "labeller_id", "timestamp", "verdicts",
                    "evidence", "ambiguous"}, {"ambiguity_reason"}, str(path))
    if record["schema"] != "label-return/1":
        raise ContractError("return_identity", str(path))
    if record["labeller_id"] not in roles:
        raise ContractError("unknown_labeller", record["labeller_id"])
    if path.parent.name != record["labeller_id"]:
        raise ContractError("labeller_directory_mismatch", str(path))
    entry = packets.get(record["packet_id"])
    if entry is None or entry["labeller_id"] != record["labeller_id"] or path.stem != record["packet_id"]:
        raise ContractError("unknown_packet", record["packet_id"])
    if roles[record["labeller_id"]] != entry["role"]:
        raise ContractError("role_mismatch", f"{record['labeller_id']} is not {entry['role']}")
    if record["packet_sha256"] != entry["sha256"]:
        raise ContractError("packet_hash_mismatch", record["packet_id"])
    if not isinstance(record["timestamp"], str) or not ISO_TS.match(record["timestamp"]):
        raise ContractError("bad_timestamp", repr(record["timestamp"]))
    datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))
    verdicts = record["verdicts"]
    if not isinstance(verdicts, dict) or set(verdicts) != set(frame["taxonomy"]):
        raise ContractError("verdict_keys", record["packet_id"])
    if any(not isinstance(value, bool) for value in verdicts.values()):
        raise ContractError("verdict_not_boolean", record["packet_id"])
    evidence = record["evidence"]
    if not isinstance(evidence, dict) or set(evidence) != {k for k, v in verdicts.items() if v}:
        raise ContractError("evidence_keys", record["packet_id"])
    for key, span in evidence.items():
        if not isinstance(span, str) or not span.strip() or normalize_text(span) not in normalize_text(entry["text"]):
            raise ContractError("evidence_not_verbatim", f"{record['packet_id']}: {key}")
    if not isinstance(record["ambiguous"], bool):
        raise ContractError("bad_ambiguous_flag", record["packet_id"])
    reason = record.get("ambiguity_reason")
    has_reason = isinstance(reason, str) and bool(reason.strip())
    if ("ambiguity_reason" in record and not has_reason) or record["ambiguous"] != has_reason:
        raise ContractError("ambiguity_reason_mismatch", record["packet_id"])
    return record


def collect_returns(root: Path, packets: dict[str, dict[str, Any]], roles: dict[str, str],
                    frame: dict[str, Any]) -> dict[str, Any]:
    """Scan returns. Rejected files are kept and their slots count as missing."""

    accepted: dict[str, dict[str, Any]] = {}
    rejected = []
    returns_root = root / "labels" / "human" / "returns"
    for path in sorted(returns_root.glob("*/*.json")) if returns_root.is_dir() else []:
        try:
            record = validate_return(load_strict(path), path, packets, roles, frame)
        except (ContractError, ValueError) as error:
            rejected.append({"path": str(path.relative_to(root)), "error": str(error)})
            continue
        if record["packet_id"] in accepted:
            rejected.append({"path": str(path.relative_to(root)), "error": "duplicate_return"})
            continue
        accepted[record["packet_id"]] = record
    missing = sorted(set(packets) - set(accepted))
    return {"accepted": sorted(accepted), "rejected": rejected, "missing": missing,
            "status": "complete" if not missing else "blocked"}


# --- authorization record and ledger --------------------------------------

AUTH_ROLES = ("author", "labeller_L1", "labeller_L2", "fact_inventory")


def validate_auth(auth: Any, frame: dict[str, Any]) -> dict[str, Any]:
    prereg = frame["prereg"]
    closed(auth, {"schema", "task_id", "spec_sha256", "core_sha256", "taxonomy_sha256", "roles",
                  "excluded_families", "call_cap", "output_root", "human_labelling", "value_judgments",
                  "sealing", "approved_by", "approved_at"}, set(), "authorization")
    if auth["schema"] != "stage2-authorization/1" or auth["task_id"] != STAGE2_TASK_ID:
        raise ContractError("authorization_scope", f"{auth['schema']!r} {auth['task_id']!r}")
    if auth["spec_sha256"] != PREREG_JSON_SHA256:
        raise ContractError("authorization_spec_mismatch", auth["spec_sha256"])
    if auth["core_sha256"] != frame["hashes"]["CORE.md"] or auth["taxonomy_sha256"] != frame["hashes"]["taxonomy.json"]:
        raise ContractError("authorization_core_mismatch", "core or taxonomy hash")
    if not isinstance(auth["call_cap"], int) or isinstance(auth["call_cap"], bool) \
            or auth["call_cap"] != prereg["call_caps"]["stage2"]:
        raise ContractError("authorization_cap_mismatch", repr(auth["call_cap"]))
    roles = closed(auth["roles"], set(AUTH_ROLES), set(), "roles")
    for name in AUTH_ROLES:
        role = closed(roles[name], {"model_id", "family", "reasoning_effort", "credential_ref"}, set(), name)
        if not all(isinstance(role[f], str) and role[f].strip() for f in role):
            raise ContractError("authorization_role_incomplete", name)
        if SECRET_SHAPES.search(json.dumps(role)) or not CREDENTIAL_REF.match(role["credential_ref"]):
            raise ContractError("credential_value_not_reference", name)
    excluded = closed(auth["excluded_families"], {"oracle", "editor"}, set(), "excluded_families")
    l1, l2 = roles["labeller_L1"]["family"], roles["labeller_L2"]["family"]
    if l1 == l2:
        raise ContractError("labellers_not_independent", l1)
    if {l1, l2} & {excluded["oracle"], excluded["editor"]}:
        raise ContractError("labeller_family_collides", f"{l1}/{l2}")
    human = auth["human_labelling"]
    if not isinstance(human, dict) or human.get("mode") not in ("human", "model-consensus"):
        raise ContractError("human_labelling_decision_missing", repr(human))
    if human["mode"] == "human":
        closed(human, {"mode", "roster_sha256", "window_closes_at"}, set(), "human_labelling")
    else:
        closed(human, {"mode", "owner_acknowledges_label"}, set(), "human_labelling")
        if human["owner_acknowledges_label"] != "agreement with model consensus":
            raise ContractError("model_consensus_not_acknowledged", repr(human["owner_acknowledges_label"]))
    values = closed(auth["value_judgments"], {"practical_threshold", "delta_margin", "decision"}, set(),
                    "value_judgments")
    if values["decision"] != "accept" or values["practical_threshold"] != prereg["effect"]["practical_threshold"] \
            or values["delta_margin"] != prereg["harm"]["delta_margin"]:
        raise ContractError("value_judgments_not_accepted", repr(values))
    sealing = closed(auth["sealing"], {"method", "recipient_ref", "setup_verified_by_owner"}, set(), "sealing")
    if sealing["setup_verified_by_owner"] is not True or not CREDENTIAL_REF.match(sealing["recipient_ref"]):
        raise ContractError("sealing_not_ready", repr(sealing))
    if not isinstance(auth["approved_at"], str) or not ISO_TS.match(auth["approved_at"]):
        raise ContractError("bad_timestamp", repr(auth["approved_at"]))
    if auth["approved_by"] != "owner":
        raise ContractError("authorization_not_owner", repr(auth["approved_by"]))
    return auth


LEDGER_KINDS = ("authoring", "labeller", "fact_inventory")


def validate_ledger(lines: list[str], auth: dict[str, Any], prereg: dict[str, Any]) -> dict[str, Any]:
    """Finite append-only call ledger. Every attempt, retries included, counts."""

    cap = auth["call_cap"]
    roles_by_model = {role["model_id"]: name for name, role in auth["roles"].items()}
    entries: dict[str, dict[str, Any]] = {}
    retried = set()
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line, object_pairs_hook=_reject_duplicates)
        except json.JSONDecodeError as error:
            raise ContractError("malformed_json", f"ledger line {number}: {error.msg}") from None
        closed(entry, {"call_id", "kind", "role", "model_id", "slot", "outcome"}, {"retry_of"},
               f"ledger line {number}")
        if entry["call_id"] in entries:
            raise ContractError("duplicate_call_id", entry["call_id"])
        if entry["kind"] not in LEDGER_KINDS or entry["outcome"] not in ("ok", "transport_failure",
                                                                       "semantic_failure"):
            raise ContractError("unknown_ledger_value", f"line {number}")
        if roles_by_model.get(entry["model_id"]) != entry["role"]:
            raise ContractError("unauthorized_model", f"line {number}: {entry['model_id']}")
        if "retry_of" in entry:
            original = entries.get(entry["retry_of"])
            if original is None or original["outcome"] != "transport_failure" or "retry_of" in original:
                raise ContractError("retry_not_allowed", f"line {number}")
            if entry["retry_of"] in retried or original["slot"] != entry["slot"]:
                raise ContractError("retry_not_allowed", f"line {number}")
            retried.add(entry["retry_of"])
        entries[entry["call_id"]] = entry
        if len(entries) > cap:
            raise ContractError("call_cap_exceeded", f"line {number}: {len(entries)} > {cap}")
    return {"calls": len(entries), "cap": cap, "remaining": cap - len(entries)}


def preflight(auth_path: Path, frame: dict[str, Any], roster_path: Path | None) -> dict[str, Any]:
    if not auth_path.is_file():
        raise ContractError("authorization_missing", str(auth_path))
    auth = validate_auth(load_strict(auth_path), frame)
    if auth["human_labelling"]["mode"] == "human":
        if roster_path is None:
            raise ContractError("roster_missing", "human labelling selected")
        try:
            data = roster_path.read_bytes()
        except OSError as error:
            raise ContractError("unreadable", f"{roster_path}: {error.strerror}") from None
        validate_roster(load_strict(roster_path), auth, data)
    return {"task_id": auth["task_id"], "call_cap": auth["call_cap"], "mode": auth["human_labelling"]["mode"],
            "live_calls_made": 0}


# --- CLI ------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    materialize = commands.add_parser("materialize-frozen")
    materialize.add_argument("--out", type=Path, required=True)
    corpus = commands.add_parser("validate-corpus")
    corpus.add_argument("manifest", type=Path)
    corpus.add_argument("--frozen", type=Path, required=True)
    corpus.add_argument("--reference", type=Path, action="append", default=None)
    intake = commands.add_parser("validate-intake")
    intake.add_argument("root", type=Path)
    intake.add_argument("--frozen", type=Path, required=True)
    intake.add_argument("--auth", type=Path, required=True)
    intake.add_argument("--packets", type=Path, required=True)
    ledger = commands.add_parser("validate-ledger")
    ledger.add_argument("ledger", type=Path)
    ledger.add_argument("--frozen", type=Path, required=True)
    ledger.add_argument("--auth", type=Path, required=True)
    pre = commands.add_parser("preflight")
    pre.add_argument("--auth", type=Path, required=True)
    pre.add_argument("--frozen", type=Path, required=True)
    pre.add_argument("--roster", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "materialize-frozen":
            materialize_frozen(args.out)
            result: Any = {"materialized": str(args.out), "commit": FROZEN_COMMIT}
        else:
            frame = load_frozen(args.frozen)
            if args.command == "validate-corpus":
                roots = args.reference or [REPOSITORY_ROOT / r for r in REFERENCE_ROOTS] + [
                    args.frozen / "v26-survivors"]
                result = validate_corpus(load_strict(args.manifest), frame, load_reference_texts(roots))
            elif args.command == "preflight":
                result = preflight(args.auth, frame, args.roster)
            else:
                if not args.auth.is_file():
                    raise ContractError("authorization_missing", str(args.auth))
                auth = validate_auth(load_strict(args.auth), frame)
                if args.command == "validate-ledger":
                    try:
                        lines = args.ledger.read_text(encoding="utf-8").splitlines()
                    except OSError as error:
                        raise ContractError("unreadable", f"{args.ledger}: {error.strerror}") from None
                    result = validate_ledger(lines, auth, frame["prereg"])
                else:
                    roster_path = args.root / "labels" / "human" / "roster.json"
                    try:
                        roster_data = roster_path.read_bytes()
                    except OSError as error:
                        raise ContractError("unreadable", f"{roster_path}: {error.strerror}") from None
                    roles = validate_roster(load_strict(roster_path), auth, roster_data)
                    packets = load_strict(args.packets)
                    result = collect_returns(args.root, packets, roles, frame)
                    if result["status"] != "complete":
                        print(json.dumps(result, ensure_ascii=False, indent=2))
                        print(f"BLOCKED: missing returns: {', '.join(result['missing'])}", file=sys.stderr)
                        return 1
    except ContractError as error:
        print(f"REFUSE {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("OK", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
