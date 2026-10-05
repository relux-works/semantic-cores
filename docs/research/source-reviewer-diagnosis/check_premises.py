#!/usr/bin/env python3
"""Report-specific consistency check for the source-reviewer diagnosis (TASK-260929-2xkerz rev3).

Checks the structured premises in premises.json, not the semantic truth of the prose:
  R1 every recommendation premise exists, is status=verified, and carries a citation;
  R2 every cited quote occurs verbatim in the cited preserved artifact (a missing or
     unreadable artifact is a failure, never an absence);
  R3 the run-79/run-82 pair is recorded as non-identical and identical-input
     rerollability as unknown, and no verified premise asserts rerollability;
  R4 the producer audit is classified as a full-text reading with determinism and
     completeness unmeasured;
  R5 report.md contains none of the withdrawn rev2 phrasings.
A keyword scan cannot prove the prose valid; claims and citations stay under human review.

Usage: check_premises.py [--evidence-root DIR] [--self-test]
"""
import argparse, copy, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
BANNED = [r"deterministic (producer )?audit", r"can be rerolled", r"narrowing mutant of", r"string-level check"]


def check(doc, report, root):
    errs = []
    by_id = {p["id"]: p for p in doc["premises"]}
    for pid in doc["recommendation"]["premises"]:
        p = by_id.get(pid)
        if p is None:
            errs.append(f"R1 recommendation premise {pid} undefined")
        elif p["status"] != "verified" or not p.get("citation"):
            errs.append(f"R1 recommendation premise {pid} is {p['status']} / uncited")
    for p in doc["premises"]:
        c = p.get("citation")
        if not c:
            continue
        path = root / c["file"]
        try:
            text = path.read_text()
        except OSError as e:
            errs.append(f"R2 {p['id']} cannot read {path}: {e}")
            continue
        if c["quote"] not in text:
            errs.append(f"R2 {p['id']} quote not found in {c['file']}")
    ident = doc["source_input_identity"]
    if ident["identical"] is not False or ident["identical_input_rerollability"] != "unknown":
        errs.append("R3 run-79/run-82 identity or rerollability overstated")
    for p in doc["premises"]:
        if p["status"] == "verified" and re.search(r"rerol|varies between samples", p["claim"], re.I):
            errs.append(f"R3 verified premise {p['id']} asserts rerollability")
    a = doc["audit_classification"]
    if a["kind"] != "producer-full-text-reading" or a["determinism"] != "unmeasured" or a["completeness"] != "unmeasured":
        errs.append("R4 producer audit classification overstated")
    for pat in BANNED:
        if re.search(pat, report, re.I):
            errs.append(f"R5 report contains withdrawn phrasing /{pat}/")
    return errs


def mutants(doc, report):
    """Narrowing mutants: each reinstates exactly one unsupported rev2 premise."""
    m1 = copy.deepcopy(doc)
    next(p for p in m1["premises"] if p["id"] == "H-identical-input-reroll")["status"] = "verified"
    m1["recommendation"]["premises"].append("H-identical-input-reroll")
    m2 = copy.deepcopy(doc); m2["source_input_identity"]["identical"] = True
    m3 = copy.deepcopy(doc); m3["audit_classification"]["determinism"] = "deterministic"
    m4 = copy.deepcopy(doc); m4["premises"][1]["citation"]["quote"] = "Measured timeout decision appears"
    return [
        ("reroll-premise-in-recommendation", m1, report),
        ("run79-run82-identical-input", m2, report),
        ("audit-called-deterministic", m3, report),
        ("forged-quote", m4, report),
        ("rev2-phrase-in-report", doc, report + "\nA deterministic audit cannot be rerolled.\n"),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence-root", type=pathlib.Path)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    doc = json.loads((HERE / "premises.json").read_text())
    report = (HERE / "report.md").read_text()
    root = a.evidence_root or (HERE.parents[5] / doc["evidence_root_relative"])
    if not root.is_dir():
        print(f"FAIL evidence root unreadable: {root}"); return 2
    errs = check(doc, report, root)
    for e in errs:
        print("FAIL", e)
    print(f"baseline: {'PASS' if not errs else 'FAIL'} ({len(doc['premises'])} premises, root={root})")
    if errs:
        return 1
    if a.self_test:
        bad = 0
        for name, d, r in mutants(doc, report):
            got = check(d, r, root)
            print(f"mutant {name}: {'rejected' if got else 'ADMITTED'} {got[:1]}")
            bad += not got
        if bad:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
