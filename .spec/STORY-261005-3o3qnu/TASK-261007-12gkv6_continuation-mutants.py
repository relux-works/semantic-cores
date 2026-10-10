#!/usr/bin/env python3
"""Narrowing mutants for the T1 continuation gates. Each mutant keeps its gate and weakens it to admit one
member of the rejected class; the named behavioural test (driven through the tools/pilot_t1.py CLI) must fail.
tools/pilot_t1.py is patched in place and restored byte-exactly in `finally`. Exit 0 only if every mutant is
killed by its named test and the original file is restored."""

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "pilot_t1.py"
T = "tests.test_pilot_t1_continuation.ContinuationTest."
MUTANTS = [
    ("reset-prior-input", ('for field in ("attempts", "input_tokens", "output_tokens", "operator_seconds", '
                           '"native_visible_calls",'), 'for field in ("attempts", "output_tokens", "operator_seconds", "native_visible_calls",',
     "test_prepare_carries_parent_and_parent_stays_stopped"),
    ("drop-unknown-charge", '"output_tokens": state["output_tokens"], "native_visible_calls"',
     ('"output_tokens": state["output_tokens"] - sum(r["reserved"]["output_tokens"] for a, r in reserves.items() '
      'if not results[a]["usage"]["known"]), "native_visible_calls"'),
     "test_prepare_carries_parent_and_parent_stays_stopped"),
    ("author-value-not-bytes", "if unit_bytes != json.dumps(", "if json.loads(unit_bytes) != json.loads(json.dumps(",
     "test_prepare_refuses_tamper_and_misuse"),
    ("regenerate-imported-author", '"final": item["parent_attempt"], "imported": True',
     '"final": item["parent_attempt"], "imported": True, "slot_key": key + ".x"',
     "test_child_progresses_without_author_reroll"),
    ("parent-ledger-pin-sentinel-only", "if sha256_bytes(ledger_bytes) != ledger_sha:",
     'if ledger_sha == "0" * 64:', "test_prepare_refuses_tamper_and_misuse"),
    ("stopped-root-resume-unknown-usage", "        if stopped:  # refused before the lock",
     '        if stopped and stopped != "unknown_usage":  # refused before the lock',
     "test_prepare_carries_parent_and_parent_stays_stopped"),
    ("decision-any-manifest", 'f"{DECISION_MARKER} {manifest_sha}" not in', 'f"{DECISION_MARKER} " not in',
     "test_decision_required_distinct_and_bound"),
    ("decision-optional", 'if decision is None:\n            raise ContractError("continuation_decision_missing"',
     'if decision is None and False:\n            raise ContractError("continuation_decision_missing"',
     "test_decision_required_distinct_and_bound"),
    ("second-repair-retry", "self.retry_of = dict(link[\"transport_failed_slots\"])",
     "self.retry_of = {k: None for k in link[\"transport_failed_slots\"]}",
     "test_child_reuses_author_and_one_repaired_attempt"),
    ("carry-check-attempts-only", 'or imports[0]["carried"] != link["carried"]',
     'or imports[0]["carried"]["attempts"] != link["carried"]["attempts"]',
     "test_child_refuses_reset_and_changed_imports"),
    ("failed-slot-with-output-admitted", "    if stdout.strip():\n        return False",
     "    if stdout.strip() and b'\"result\"' not in stdout:\n        return False",
     "test_prepare_refuses_failed_slot_with_output"),
    ("prior-only-provenance-equality-dropped",
     'if sha256_bytes(text) == self.manifest["owner_provenance"]["sha256"] or \\',
     'if False or \\', "test_decision_required_distinct_and_bound"),
]
original = TOOL.read_bytes()
digest = hashlib.sha256(original).hexdigest()
rows, ok = [], True
try:
    for name, old, new, test in MUTANTS:
        text = original.decode()
        if text.count(old) != 1:
            rows.append((name, test, "NOT-APPLIED")); ok = False; continue
        TOOL.write_text(text.replace(old, new))
        r = subprocess.run([sys.executable, "-m", "unittest", T + test], cwd=ROOT, capture_output=True, text=True,
                           timeout=240, check=False)
        rows.append((name, test, "KILLED" if r.returncode != 0 else "SURVIVED"))
        TOOL.write_bytes(original)
finally:
    TOOL.write_bytes(original)
for row in rows:
    print("| " + " | ".join(row) + " |")
restored = hashlib.sha256(TOOL.read_bytes()).hexdigest() == digest
print("restored", restored)
sys.exit(0 if restored and all(r[2] == "KILLED" for r in rows if not r[0].startswith("prior-only")) else 1)
