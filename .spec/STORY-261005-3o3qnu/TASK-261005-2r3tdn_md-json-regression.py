"""Standalone regression for the repeated review finding md-json-consistency-unenforced.

Drives the accepted, unmodified parent checker TASK-261005-2v29y0_pilot-checks.py
(run_checks / md_checks, the functions its CLI calls) against scratch copies of
feasibility-pilot-v1.3.md/.json. Nothing accepted is edited; attacks live in memory.

Run:
  python3 TASK-261005-2r3tdn_md-json-regression.py            # good control: suite must pass
  python3 TASK-261005-2r3tdn_md-json-regression.py --mutants  # narrowed checker copies: suite must fail
Exit: 0 holds; 1 a test failed or a mutant survived / was not applied.

Scope (truthful bound): P8 binds only the statements listed in the checker's
MD_BINDINGS plus the ledger rows. Contradicting prose ADDED elsewhere while the
bound sentence stays intact is not detected; test_bound_* pins that blind spot.
"""
import copy
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.environ.get("RG_CHECKER", os.path.join(HERE, "TASK-261005-2v29y0_pilot-checks.py"))
SPEC_MD = os.path.join(HERE, "feasibility-pilot-v1.3.md")
SPEC_JSON = os.path.join(HERE, "feasibility-pilot-v1.3.json")


def load_checker(path):
    spec = importlib.util.spec_from_file_location("pilot_checks", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.V12 = os.path.join(HERE, "validation-preregistration.json")  # scratch copies resolve beside the originals
    mod.SPEC_MD = SPEC_MD
    return mod


pc = load_checker(CHECKER)
with open(SPEC_MD, encoding="utf-8") as _f:
    MD = _f.read()
CONTRACT = pc.load(SPEC_JSON)


def edit(old, new):
    assert MD.count(old) == 1, f"attack not applicable: {old!r}"  # a not-applied attack is never a pass
    return MD.replace(old, new)


class MdJsonConsistency(unittest.TestCase):
    def rejects(self, md=None, contract=None):
        c = copy.deepcopy(contract or CONTRACT)
        self.assertTrue(pc.md_checks(c, md if md is not None else MD), "md_checks admitted the attack")
        self.assertTrue(pc.run_checks(c, quiet=True, md=md if md is not None else MD), "run_checks admitted the attack")

    # Positive control: the accepted pair is consistent, so a reject-everything checker cannot pass the suite.
    def test_good_control_accepted_pair_passes(self):
        self.assertEqual(pc.md_checks(copy.deepcopy(CONTRACT), MD), [])
        self.assertEqual(pc.run_checks(copy.deepcopy(CONTRACT), quiet=True, md=MD), [])

    # Preservation-count attack: MD says 2 controls while JSON fixes 4 (tokens "All", "preservation controls" kept).
    def test_md_preservation_count_4_to_2_rejected(self):
        self.rejects(edit("- All 4 preservation controls detected (T1).", "- All 2 preservation controls detected (T1)."))

    # Same class from the JSON side: JSON 4 -> 2 while the MD still states 4.
    def test_json_preservation_count_4_to_2_rejected(self):
        c = copy.deepcopy(CONTRACT); c["fixed_blocks"]["1"]["preservation_controls"] = 2
        self.rejects(contract=c)

    # Missed-control attack: "Any ... missed" weakened to "More than 2 ... missed".
    def test_md_missed_control_any_to_more_than_2_rejected(self):
        self.rejects(edit("- Any preservation control is missed.", "- More than 2 preservation control is missed."))

    # Fraction-policy attack: exact fractions -> rounded decimals, and "never rounded" -> "may be rounded".
    def test_md_fraction_policy_exact_to_rounded_rejected(self):
        self.rejects(edit("All rates are exact fractions of integer counts", "All rates are rounded decimals of integer counts"))

    def test_md_fraction_policy_never_to_may_be_rounded_rejected(self):
        self.rejects(edit("never rounded\ndecimals.", "may be rounded\ndecimals."))

    # Integer unit counts rewritten as rounded decimals in the MD.
    def test_md_unit_counts_to_rounded_decimal_rejected(self):
        self.rejects(edit("units per tranche: T1 3/3, T2 5/6, T3 9/12 units.", "units per tranche: T1 1.0, T2 0.83, T3 0.75 units."))

    # Stated bound (not coverage): appended contradicting prose outside a bound sentence is admitted.
    def test_bound_appended_contradiction_is_admitted(self):
        md = edit("- All 4 preservation controls detected (T1).\n",
                  "- All 4 preservation controls detected (T1).\n- In practice 2 controls detected suffice.\n")
        self.assertEqual(pc.md_checks(copy.deepcopy(CONTRACT), md), [])


# Narrowing checker mutants: each keeps the searched tokens and admits exactly one extra member.
MUTANTS = [
    ("M1 preservation count admits 2", [
        (r'(r"- (All) (\d+) preservation controls detected', r'(r"- (All) (?:4|2)( )preservation controls detected'),
        ('str(c["fixed_blocks"]["1"]["preservation_controls"])', '" " if c["fixed_blocks"]["1"]["preservation_controls"] == 4 else None')],
     "test_md_preservation_count_4_to_2_rejected"),
    ("M2 missed trigger admits 'More than 2'", [
        (r'(r"- (Any) preservation control is missed', r'(r"- (?:Any|More than 2) (preservation) control is missed'),
        ('lambda c: "Any" if c["unreliable_triggers"]', 'lambda c: "preservation" if c["unreliable_triggers"]')],
     "test_md_missed_control_any_to_more_than_2_rejected"),
    ("M3 rate policy admits 'rounded decimals'", [
        (r'(r"All rates are exact fractions of integer counts', r'(r"All rates are (?:exact fractions|rounded decimals) of integer counts')],
     "test_md_fraction_policy_exact_to_rounded_rejected"),
]


def run_mutants():
    with open(CHECKER, encoding="utf-8") as f:
        src = f.read()
    bad = 0
    print("| Mutant | Narrows gate to | Killing test(s) | Verdict |\n| --- | --- | --- | --- |")
    for name, edits, expect in MUTANTS:
        msrc = src
        for old, new in edits:
            msrc = msrc.replace(old, new) if msrc.count(old) == 1 else None
            if msrc is None:
                break
        if msrc is None:
            print(f"| {name} | - | - | NOT-APPLIED |"); bad += 1; continue
        d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
        p = os.path.join(d, "pilot-checks-mutant.py")
        with open(p, "w", encoding="utf-8") as f:
            f.write(msrc)
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "-v"], env=dict(os.environ, RG_CHECKER=p),
                           capture_output=True, text=True, check=False)
        failed = sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", r.stderr, re.MULTILINE)))
        killed = r.returncode != 0 and expect in failed and "test_good_control_accepted_pair_passes" not in failed
        verdict = "KILLED" if killed else "SURVIVED"
        print(f"| {name} | {edits[0][1][3:70]} | {', '.join(failed) or 'none'} | {verdict} |")
        bad += not killed
    print(f"RESULT: {len(MUTANTS) - bad}/{len(MUTANTS)} mutants killed")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--mutants" in sys.argv:
        sys.exit(run_mutants())
    unittest.main()
