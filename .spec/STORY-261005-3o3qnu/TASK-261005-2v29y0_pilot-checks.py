"""Offline checks and cost ledger for SC-DEVWRITER-FEASIBILITY-PILOT v1.3. No model or network calls.

Every ledger number, cap, rung and schedule cell is read from
feasibility-pilot-v1.3.json and recomputed (P1-P4). The frozen values (status,
prohibitions, unit call vector, fixed blocks, retries, independence, advancement
allowlist and thresholds, unreliable triggers) are hardcoded in FROZEN below and
compared exactly (P5, P8). P8 also parses feasibility-pilot-v1.3.md and requires
the numbers it states in sections 5 and 8 to equal the JSON.

Run:
  python3 TASK-261005-2v29y0_pilot-checks.py               # checks + ledger + token table
  python3 TASK-261005-2v29y0_pilot-checks.py --contract X.json
  python3 TASK-261005-2v29y0_pilot-checks.py --mutants     # same checks on mutated copies; each must fail
Exit: 0 every check holds; 1 a check failed; 2 the contract was refused at load.

Token figures are CHARACTER APPROXIMATIONS (no tokenizer is installed locally):
tokens in [chars/4.5, chars/2.5]. Prompt byte counts for fixed components are
measured from commit 076f020 when git is available; otherwise they are refused.
"""
import copy, hashlib, json, os, re, subprocess, sys, tempfile
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = os.path.join(HERE, "feasibility-pilot-v1.3.json")
V12 = os.path.join(HERE, "validation-preregistration.json")
SPEC_MD = os.path.join(HERE, "feasibility-pilot-v1.3.md")
TOP_KEYS = {"spec_id", "version", "status", "supersedes_as_execution_proposal", "core", "live_calls_authorized",
            "claim_scope", "outcomes", "forbidden_claim_terms", "forbidden_statistics", "languages",
            "invariant_count", "unit", "oracle", "inventory_sharing", "multi_item_requests", "labeller_independence",
            "fixed_blocks", "ramp", "transport_retries_per_call", "retry_bound", "replacements_per_unit", "cell_schedule", "advancement",
            "unreliable_triggers", "pilot_texts_future_holdout_eligible", "sealing_required"}
OUTCOMES = ["unknown", "measurement-unreliable", "inconclusive", "measurement-feasible"]
ADVANCEMENT_INPUTS = ["evidence_invalid_rate", "label_target_agreement_rate", "ambiguous_rate", "twin_valid_rate",
                      "complete_unit_rate", "observed_tokens_per_unit", "operator_minutes_per_unit",
                      "human_intake_valid", "projected_next_tranche_calls", "owner_release_record"]
# Frozen before the first call. A change here is a protocol revision and needs review.
# Per-tranche integer unit minimums, preregistered in rev3: the smallest count k with k/n >= 0.67 for
# n = 3, 6, 12 units. This is the bar the rev1 0.67 decimal set; rev3 keeps it rather than loosening T1 to 2/3.
PER_TRANCHE_UNITS_MIN = {"1": "3/3", "2": "5/6", "3": "9/12"}
FROZEN = {
    "status": "proposal-pending-independent-review",
    "forbidden_claim_terms": ["validated", "core-effective", "effect-practical", "harm-excluded", "confirmatory"],
    "forbidden_statistics": ["delta", "bootstrap_ci", "mcnemar_p", "per_invariant_rate", "harm_status"],
    "unit": {"name": "twin-pair", "texts": 2, "conditions": ["off", "on"], "editor_generations_per_condition": 1,
             "calls": {"author": 1, "label_L1": 2, "label_L2": 2, "fact_inventory": 2, "oracle_source": 2,
                       "editor": 4, "oracle_output": 4, "preservation_audit": 4},
             "human_items": {"source_label_audit": 2, "edited_output_label": 1}},
    "labeller_independence": {"L1_L2_contexts": "isolated", "L2_model_family": "different-from-L1",
                              "family_choice": "owner-decision-in-authorization-packet"},
    "fixed_blocks": {"1": {"oracle_repeat_source": 6, "preservation_controls": 4}, "2": {}, "3": {}},
    "transport_retries_per_call": 1,
    "retry_bound": "tranche-cap-reserve",
    "sealing_required": False,
    "advancement": {"inputs": ADVANCEMENT_INPUTS, "evidence_invalid_rate_max": "1/10",
                    "label_target_agreement_rate_min": "3/4", "ambiguous_rate_max": "1/4",
                    "twin_valid_units_min_per_tranche": PER_TRANCHE_UNITS_MIN,
                    "complete_units_min_per_tranche": PER_TRANCHE_UNITS_MIN,
                    "observed_tokens_per_unit_max_factor_of_high_estimate": "3/2",
                    "preservation_controls_detected": "all", "rate_semantics": "exact-fraction-of-integer-counts"},
    "unreliable_triggers": {"evidence_invalid_rate_gt": "1/4", "label_target_agreement_rate_lt": "1/2",
                            "preservation_control_missed": True, "fail_closed_parser_bypass": True},
}
# Markdown statements bound to JSON values: (regex, JSON path or function of the contract).
# A tuple of groups is compared with a tuple of values. Each statement must occur exactly once.
_per = lambda key: lambda c: tuple(c["advancement"][key][str(k)] for k in range(1, len(c["ramp"]["rungs"]) + 1))
MD_BINDINGS = [
    (r"Evidence-binding invalid rate ≤ (\S+) of", ("advancement", "evidence_invalid_rate_max")),
    (r"target invariant for ≥ (\S+) of texts", ("advancement", "label_target_agreement_rate_min")),
    (r"ambiguous rate is ≤ (\S+?)\.", ("advancement", "ambiguous_rate_max")),
    (r"Twins valid [^:]*: T1 (\S+), T2 (\S+), T3 (\S+) units\.", _per("twin_valid_units_min_per_tranche")),
    (r"Complete units \(all 21 calls valid\): T1 (\S+), T2 (\S+), T3 (\S+) units\.",
     _per("complete_units_min_per_tranche")),
    (r"- (All) (\d+) preservation controls detected \(T1\)\.",
     lambda c: ("All" if c["advancement"]["preservation_controls_detected"] == "all" else None,
                str(c["fixed_blocks"]["1"]["preservation_controls"]))),
    (r"- (Any) preservation control is missed\.",
     lambda c: "Any" if c["unreliable_triggers"]["preservation_control_missed"] is True else None),
    (r"All rates are exact fractions of integer counts\s+\(`rate_semantics: (\S+?)`\), never rounded\s+decimals\.",
     ("advancement", "rate_semantics")),
    (r"Nothing is released\s+automatically \(`automatic_release: (\w+)`\)",
     lambda c: json.dumps(c["ramp"]["automatic_release"])),
    (r"Observed tokens per unit ≤ (\S+) ×", ("advancement", "observed_tokens_per_unit_max_factor_of_high_estimate")),
    (r"evidence-invalid rate is > (\S+?)\.", ("unreliable_triggers", "evidence_invalid_rate_gt")),
    (r"target agreement is < (\S+?)\.", ("unreliable_triggers", "label_target_agreement_rate_lt")),
    (r"At most (\d+) transport retry per call", ("transport_retries_per_call",)),
]


class Refused(Exception):
    pass


def no_dupes(pairs):
    keys = [k for k, _ in pairs]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        raise Refused("duplicate keys %s" % dup)
    return dict(pairs)


def load(path):
    try:
        with open(path) as f:
            c = json.load(f, object_pairs_hook=no_dupes)
    except (OSError, ValueError) as e:
        raise Refused("unreadable contract %s: %s" % (path, e))
    unknown, missing = set(c) - TOP_KEYS, TOP_KEYS - set(c)
    if unknown or missing:
        raise Refused("unknown keys %s / missing keys %s" % (sorted(unknown), sorted(missing)))
    if c["live_calls_authorized"] is not False:
        raise Refused("live_calls_authorized must be false in a proposal")
    if c["claim_scope"] != "measurement-feasibility":
        raise Refused("claim_scope must be measurement-feasibility")
    return c


def unit_calls(c):
    return sum(c["unit"]["calls"].values())


def ledger(c):
    """Rows (tranche, units, unit calls, fixed calls, planned, cap, reserve)."""
    rows, per = [], unit_calls(c)
    for k, (n, cap) in enumerate(zip(c["ramp"]["rungs"], c["ramp"]["tranche_caps"]), start=1):
        fixed = sum(c["fixed_blocks"].get(str(k), {}).values())
        planned = n * per + fixed
        rows.append((k, n, n * per, fixed, planned, cap, cap - planned))
    return rows


def share_inventory_allowed(source_a, source_b):
    """Inventory reuse is legal only for byte-identical sources."""
    return hashlib.sha256(source_a.encode()).digest() == hashlib.sha256(source_b.encode()).digest()


def frac(v):
    """Exact fraction from a 'p/q' string; anything else (floats, decimals) is refused."""
    if not isinstance(v, str) or not re.fullmatch(r"\d+/[1-9]\d*", v):
        raise ValueError("not an exact fraction: %r" % (v,))
    return Fraction(v)


def md_checks(c, md):
    """Mismatches between the Markdown's section 5/8 numbers and the JSON. A missing statement is a mismatch."""
    bad = []
    for pat, path in MD_BINDINGS:
        try:
            if callable(path):
                want = path(c)
            else:
                want = c
                for k in path:
                    want = want[k]
        except (KeyError, TypeError, IndexError):  # a malformed contract is a mismatch, never a crash or a pass
            bad.append("%s: json value unreadable" % pat[:40])
            continue
        found = re.findall(pat, md)
        if len(found) != 1 or (found[0] != want if isinstance(want, tuple) else str(found[0]) != str(want)):
            bad.append("%s: md %s vs json %r" % (pat[:40], found, want))
    for k, n, per, fixed, planned, cap, reserve in ledger(c):
        row = "| %d | %d | %d | %d | %d | %s | %d |" % (k, n, per, fixed, planned, "**%d**" % cap if k == 1 else cap, reserve)
        if md.count(row) != 1:
            bad.append("ledger row %d %r not in md" % (k, row))
    total = "**%d**" % c["ramp"]["total_cap"]
    if not re.search(r"\| \*\*Total\*\* \| \*\*%d\*\* \|.*\| %s \|" % (sum(c["ramp"]["rungs"]), re.escape(total)), md):
        bad.append("ledger total row / total cap mismatch")
    return bad


def run_checks(c, quiet=False, md=None):
    fails = []
    if md is None:
        try:
            with open(SPEC_MD, encoding="utf-8") as f:
                md = f.read()
        except OSError as e:
            md = None
            md_err = str(e)

    def check(name, ok):
        if not quiet:
            print(("PASS " if ok else "FAIL ") + name)
        if not ok:
            fails.append(name)

    u, r = c["unit"], c["ramp"]
    rows = ledger(c)
    # P1 ramp shape: factor 2 from base n, finite max rung, no automatic release.
    check("P1 rungs == base_n * 2^k, factor 2, max_rung == len(rungs), manual release",
          r["factor"] == 2 and r["rungs"] == [r["base_n"] * 2 ** k for k in range(len(r["rungs"]))]
          and r["max_rung"] == len(r["rungs"]) == len(r["tranche_caps"]) and r["automatic_release"] is False)
    # P2 budget: every tranche fits its cap, tranche 1 <= 100, sum of caps <= 500.
    check("P2 tranche-1 cap <= 100", r["tranche_caps"][0] <= 100)
    check("P2 sum(tranche caps) == total_cap <= 500", sum(r["tranche_caps"]) == r["total_cap"] <= 500)
    check("P2 every tranche planned <= cap (reserve >= 0)", all(row[6] >= 0 for row in rows))
    # P3 role multiplicity is explicit: oracle judges one invariant per call; no hidden 12x.
    check("P3 oracle invariants_per_call == 1, target-only",
          c["oracle"]["invariants_per_call"] == 1 and c["oracle"]["scope"] == "target-invariant-only")
    outputs = u["texts"] * len(u["conditions"]) * u["editor_generations_per_condition"]
    check("P3 editor == oracle_output == preservation_audit == texts*conditions*generations",
          u["calls"]["editor"] == u["calls"]["oracle_output"] == u["calls"]["preservation_audit"] == outputs)
    check("P3 each labeller, inventory and source oracle cover every text once",
          all(u["calls"][k] == u["texts"] for k in ("label_L1", "label_L2", "fact_inventory", "oracle_source")))
    check("P3 multi-item label/oracle requests forbidden", c["multi_item_requests"] == "forbidden-for-labels-and-oracle")
    # P4 coverage schedule: disjoint, sized by rungs, valid cells, all invariants, both languages.
    sched = [c["cell_schedule"][str(k)] for k in range(1, len(r["rungs"]) + 1)]
    flat = [x for t in sched for x in t]
    valid = {"%s-%02d" % (l, i) for l in c["languages"] for i in range(1, c["invariant_count"] + 1)}
    check("P4 schedule tranche sizes == rungs", [len(t) for t in sched] == r["rungs"]
          and set(c["cell_schedule"]) == {str(k) for k in range(1, len(r["rungs"]) + 1)})
    check("P4 cells valid and disjoint across tranches", set(flat) <= valid and len(flat) == len(set(flat)))
    check("P4 every invariant covered >= 1 cell", {x[-2:] for x in flat} == {"%02d" % i for i in range(1, 13)})
    check("P4 tranche 1 spans both languages", {x[:2] for x in sched[0]} == set(c["languages"]))
    # P5 claims: three-valued feasibility outcome, no effect inputs, no inference, no rerolls.
    check("P5 outcomes exactly %s" % OUTCOMES, c["outcomes"] == OUTCOMES)
    adv = c["advancement"]["inputs"]
    check("P5 advancement inputs == exact allowlist of 10 (no added input of any name)", adv == ADVANCEMENT_INPUTS)
    check("P5 no replacements (failed units stay failed)", c["replacements_per_unit"] == 0)
    check("P5 one editor generation per condition", u["editor_generations_per_condition"] == 1)
    check("P5 pilot texts never future holdout", c["pilot_texts_future_holdout_eligible"] is False)
    check("P5 paired off/on control kept", u["conditions"] == ["off", "on"])
    check("P5 owner release record is an advancement input", "owner_release_record" in adv)
    # P6 inventory sharing: positive control identical bytes, negative control one-char change.
    src = "Latency fell from 120 ms to 80 ms after the cache change."
    check("P6 inventory share allowed only on identical bytes",
          c["inventory_sharing"] == "only-when-source-sha256-equal"
          and share_inventory_allowed(src, src) and not share_inventory_allowed(src, src.replace("80", "81")))
    # P7 v1.2 is retained byte-for-byte.
    try:
        with open(V12, "rb") as f:
            v12 = hashlib.sha256(f.read()).hexdigest()
    except OSError:
        v12 = None
    check("P7 v1.2 JSON retained unchanged", v12 == c["supersedes_as_execution_proposal"]["json_sha256"])
    # P8 frozen values: exact equality, then exact-fraction parse, then Markdown agreement.
    for key, want in FROZEN.items():
        check("P8 frozen %s == spec" % key, c.get(key) == want)
    try:
        a, t = c["advancement"], c["unreliable_triggers"]
        ok = (frac(t["evidence_invalid_rate_gt"]) > frac(a["evidence_invalid_rate_max"])
              and frac(t["label_target_agreement_rate_lt"]) < frac(a["label_target_agreement_rate_min"])
              and all(0 < frac(a[k]) <= 1 for k in ("evidence_invalid_rate_max", "label_target_agreement_rate_min",
                                                   "ambiguous_rate_max")))
        # Unit gates: integer k of n units per tranche, n == rung, k == smallest count with k/n >= 0.67.
        for key in ("twin_valid_units_min_per_tranche", "complete_units_min_per_tranche"):
            per = a[key]
            ok = ok and set(per) == {str(k) for k in range(1, len(r["rungs"]) + 1)}
            for k, n in enumerate(r["rungs"], 1):
                f = per[str(k)]
                frac(f)
                num, den = (int(x) for x in f.split("/"))
                ok = ok and den == n and num == -(-67 * n // 100)
    except (KeyError, ValueError, AttributeError, TypeError):
        ok = False
    check("P8 thresholds are exact fractions; unreliable triggers stricter than gates; "
          "unit gates are integer k/n per tranche with k == ceil(0.67 n) (T1 3/3)", ok)
    if md is None:
        check("P8 spec Markdown readable (%s)" % md_err, False)
    else:
        bad = md_checks(c, md)
        check("P8 Markdown sections 5/8 numbers == JSON%s" % ("" if not bad else " %s" % bad), not bad)
    return fails


def measured_bytes():
    """Fixed prompt components measured from commit 076f020. Refuses instead of guessing."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, check=True, cwd=HERE, text=True).stdout.strip()
        core = subprocess.run(["git", "show", "076f020:cores/developer-writer/CORE.md"], capture_output=True, check=True, cwd=top).stdout
        tax = json.loads(subprocess.run(["git", "show", "076f020:cores/developer-writer/taxonomy.json"], capture_output=True, check=True, cwd=top).stdout)
        with tempfile.TemporaryDirectory() as d:
            arch = subprocess.run(["git", "archive", "076f020", "tools"], capture_output=True, check=True, cwd=top).stdout
            subprocess.run(["tar", "-x", "-C", d], input=arch, check=True)
            out = subprocess.run([sys.executable, "-c", "import json,tools.evaluate_mutations as m;print(json.dumps("
                                  "{k:len(getattr(m,k).encode()) for k in ('SOURCE_FACT_PROMPT','COUNTERPART_AUDIT_PROMPT')}))"],
                                 capture_output=True, check=True, cwd=d, text=True).stdout
    except (OSError, subprocess.CalledProcessError, ValueError) as e:
        raise Refused("cannot measure fixed prompt bytes from 076f020: %s" % e)
    if hashlib.sha256(core).hexdigest() != "3a9bbe4b2acf7c04ffd781a3969b923020b1e3aa2ba1b1e6444903408c9e18f4":
        raise Refused("core hash mismatch")
    p = json.loads(out)
    descs = [len(x["description"].encode()) for x in tax]
    return {"core": len(core), "taxonomy_desc_total": sum(descs), "desc_max": max(descs),
            "source_fact": p["SOURCE_FACT_PROMPT"], "audit": p["COUNTERPART_AUDIT_PROMPT"]}


def token_table(c, m):
    # Document size bounds (chars, not bytes): 250-600 words; EN ~6.2 chars/word, RU ~7.0 chars/word.
    doc = (250 * 6.2, 600 * 7.0)
    inv = (800, 3000)            # source-only inventory JSON, chars (assumed range)
    # Unwritten prompt templates get a frozen byte budget the authoring task must not exceed.
    budget = {"author": 2500, "label": 1500, "oracle": 1500, "editor_base": 233}
    k = c["unit"]["calls"]
    roles = {  # role: (calls/unit, input chars lo/hi, visible output chars lo/hi)
        "author": (k["author"], (budget["author"] + 118, budget["author"] + m["desc_max"]), (2 * doc[0], 2 * doc[1])),
        "label_L1+L2": (k["label_L1"] + k["label_L2"], (budget["label"] + m["taxonomy_desc_total"] + doc[0],) * 1 + (budget["label"] + m["taxonomy_desc_total"] + doc[1],), (600, 1500)),
        "fact_inventory": (k["fact_inventory"], (m["source_fact"] + doc[0], m["source_fact"] + doc[1]), inv),
        "oracle_source+output": (k["oracle_source"] + k["oracle_output"], (budget["oracle"] + 118 + doc[0], budget["oracle"] + m["desc_max"] + doc[1]), (300, 800)),
        "editor (off/on avg)": (k["editor"], (budget["editor_base"] + doc[0] + m["core"] / 2, budget["editor_base"] + doc[1] + m["core"] / 2), doc),
        "preservation_audit": (k["preservation_audit"], (m["audit"] + 2 * doc[0] + inv[0], m["audit"] + 2 * doc[1] + inv[1]), (1500, 4000)),
    }
    print("\nPer-unit token estimate (CHARACTER APPROXIMATION, reasoning tokens excluded/unobserved):")
    print("| Role | Calls/unit | Input tok lo-hi | Output tok lo-hi |")
    print("| --- | ---: | ---: | ---: |")
    ti, to = [0, 0], [0, 0]
    for name, (n, ii, oo) in roles.items():
        ilo, ihi = n * ii[0] / 4.5, n * ii[1] / 2.5
        olo, ohi = n * oo[0] / 4.5, n * oo[1] / 2.5
        ti[0] += ilo; ti[1] += ihi; to[0] += olo; to[1] += ohi
        print("| %s | %d | %d-%d | %d-%d |" % (name, n, ilo, ihi, olo, ohi))
    print("| unit total | %d | %d-%d | %d-%d |" % (unit_calls(c), ti[0], ti[1], to[0], to[1]))
    return ti, to


def main(argv):
    path = DEFAULT
    if "--contract" in argv:
        path = argv[argv.index("--contract") + 1]
    if "--mutants" in argv:
        return run_mutants(path)
    try:
        c = load(path)
    except Refused as e:
        print("REFUSE " + str(e)); return 2
    fails = run_checks(c)
    print("\n| Tranche | Units | Unit calls | Fixed | Planned | Cap | Reserve |")
    print("| ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in ledger(c):
        print("| %d | %d | %d | %d | %d | %d | %d |" % row)
    rows = ledger(c)
    print("| total | %d | %d | %d | %d | %d | %d |" % tuple(sum(r[i] for r in rows) for i in range(1, 7)))
    per = unit_calls(c)
    full = 24 * per + sum(sum(b.values()) for b in c["fixed_blocks"].values())
    print("\nDiagnosis: all 24 cells x 1 pair needs %d planned calls before any retry reserve; cap 500 -> %s"
          % (full, "infeasible" if full > c["ramp"]["total_cap"] else "feasible"))
    try:
        ti, to = token_table(c, measured_bytes())
        for (k, n, *_rest) in rows:
            print("tranche %d tokens (approx, excl. reasoning): input %d-%d, output %d-%d" % (k, n * ti[0], n * ti[1], n * to[0], n * to[1]))
    except Refused as e:
        print("TOKEN TABLE UNAVAILABLE: " + str(e)); fails.append("token-table")
    print("\nRESULT: %s" % ("all checks hold" if not fails else "FAILED %s" % fails))
    return 1 if fails else 0


def run_mutants(path):
    base = load(path)

    def m(name, fn, raw=None, md=None):
        return name, fn, raw, md
    adv, trig = (lambda k, v: lambda c: c["advancement"].__setitem__(k, v)), \
        (lambda k, v: lambda c: c["unreliable_triggers"].__setitem__(k, v))
    mutants = [
        m("tranche-1 cap 101", lambda c: c["ramp"]["tranche_caps"].__setitem__(0, 101)),
        m("total cap 501", lambda c: (c["ramp"]["tranche_caps"].__setitem__(2, 263), c["ramp"].__setitem__("total_cap", 501))),
        m("base n 4 without new caps", lambda c: c["ramp"].update(base_n=4, rungs=[4, 8, 16])),
        m("factor e-like rungs 3,8,22", lambda c: c["ramp"].update(rungs=[3, 8, 22])),
        m("hidden 12x oracle per call", lambda c: c["oracle"].__setitem__("invariants_per_call", 12)),
        m("oracle on outputs undercounted", lambda c: c["unit"]["calls"].__setitem__("oracle_output", 2)),
        m("only one labeller per text", lambda c: c["unit"]["calls"].__setitem__("label_L2", 1)),
        m("advancement uses repair delta", lambda c: c["advancement"]["inputs"].append("repair_delta")),
        m("favourable rerolls (replacements 1)", lambda c: c.__setitem__("replacements_per_unit", 1)),
        m("overlapping schedule cell", lambda c: c["cell_schedule"]["3"].__setitem__(0, "en-01")),
        m("invariant 12 never scheduled", lambda c: c["cell_schedule"]["3"].__setitem__(2, "en-09")),
        m("outcome core-validated added", lambda c: c["outcomes"].append("core-validated")),
        m("triplicate editor generations", lambda c: c["unit"].__setitem__("editor_generations_per_condition", 3)),
        m("pilot texts reusable as holdout", lambda c: c.__setitem__("pilot_texts_future_holdout_eligible", True)),
        m("automatic release", lambda c: c["ramp"].__setitem__("automatic_release", True)),
        m("drop off condition", lambda c: c["unit"].__setitem__("conditions", ["on"])),
        m("inventory shared across twins", lambda c: c.__setitem__("inventory_sharing", "always-across-twins")),
        m("live calls true", None, lambda s: s.replace('"live_calls_authorized": false', '"live_calls_authorized": true')),
        m("duplicate key", None, lambda s: s.replace('"version": "1.3",', '"version": "1.3",\n  "version": "1.3",')),
        m("unknown key", None, lambda s: s.replace('"version": "1.3",', '"version": "1.3",\n  "extra": 1,')),
        # rev2, finding effect-filter-token-match: effect inputs whose names avoid any searched token.
        m("F2 advancement input on_minus_off_rate", lambda c: c["advancement"]["inputs"].append("on_minus_off_rate")),
        m("F2 advancement input improvement_rate", lambda c: c["advancement"]["inputs"].append("improvement_rate")),
        m("F2 allowlist input swapped for effect", lambda c: c["advancement"]["inputs"].__setitem__(2, "on_off_gap")),
        # rev2, finding advancement-gates-unchecked: narrowed (not deleted) thresholds and fields.
        m("F1 evidence_invalid_rate_max 9/10", adv("evidence_invalid_rate_max", "9/10")),
        m("F1 evidence_invalid_rate_max 0.10 float", adv("evidence_invalid_rate_max", 0.10)),
        m("F1 agreement_min 0/1", adv("label_target_agreement_rate_min", "0/1")),
        m("F1 ambiguous_rate_max 1/2", adv("ambiguous_rate_max", "1/2")),
        m("F1 twin units all tranches 1/3-shaped", adv("twin_valid_units_min_per_tranche", {"1": "1/3", "2": "2/6", "3": "4/12"})),
        m("F1 twin units scalar 0.67", adv("twin_valid_units_min_per_tranche", 0.67)),
        m("F1 complete units all tranches 1/3-shaped", adv("complete_units_min_per_tranche", {"1": "1/3", "2": "2/6", "3": "4/12"})),
        m("F1 token factor 10/1", adv("observed_tokens_per_unit_max_factor_of_high_estimate", "10/1")),
        m("F1 preservation_controls_detected none", adv("preservation_controls_detected", "none")),
        m("F1 rate_semantics rounded", adv("rate_semantics", "rounded-decimal")),
        m("F1 unreliable evidence trigger 1/1", trig("evidence_invalid_rate_gt", "1/1")),
        m("F1 unreliable agreement trigger 0/1", trig("label_target_agreement_rate_lt", "0/1")),
        m("F1 preservation_control_missed false", trig("preservation_control_missed", False)),
        m("F1 fail_closed_parser_bypass false", trig("fail_closed_parser_bypass", False)),
        m("F1 forbidden_claim_terms emptied", lambda c: c.__setitem__("forbidden_claim_terms", [])),
        m("F1 forbidden 'confirmatory' dropped", lambda c: c["forbidden_claim_terms"].remove("confirmatory")),
        m("F1 forbidden per_invariant_rate/harm_status dropped",
          lambda c: c.__setitem__("forbidden_statistics", ["delta", "bootstrap_ci", "mcnemar_p"])),
        m("F1 transport retries 10", lambda c: c.__setitem__("transport_retries_per_call", 10)),
        m("F1 retry bound guaranteed-per-call", lambda c: c.__setitem__("retry_bound", "one-per-call-guaranteed")),
        m("F1 author 0 calls", lambda c: c["unit"]["calls"].__setitem__("author", 0)),
        m("F1 author 2 calls", lambda c: c["unit"]["calls"].__setitem__("author", 2)),
        m("F1 human source audit 1", lambda c: c["unit"]["human_items"].__setitem__("source_label_audit", 1)),
        m("F1 preservation controls 0", lambda c: c["fixed_blocks"]["1"].__setitem__("preservation_controls", 0)),
        m("F1 oracle repeat 3", lambda c: c["fixed_blocks"]["1"].__setitem__("oracle_repeat_source", 3)),
        m("F1 sealing_required true", lambda c: c.__setitem__("sealing_required", True)),
        m("F1 status authorized", lambda c: c.__setitem__("status", "authorized")),
        m("F1 L2 same family as L1", lambda c: c["labeller_independence"].__setitem__("L2_model_family", "any")),
        m("F1 L1/L2 shared context", lambda c: c["labeller_independence"].__setitem__("L1_L2_contexts", "shared")),
        # rev3, finding threshold-change-unrationalized: per-tranche unit gates narrowed below ceil(0.67 n).
        m("R3 twin T1 3/3 -> 2/3", lambda c: c["advancement"]["twin_valid_units_min_per_tranche"].__setitem__("1", "2/3")),
        m("R3 complete T1 3/3 -> 2/3", lambda c: c["advancement"]["complete_units_min_per_tranche"].__setitem__("1", "2/3")),
        m("R3 twin T2 5/6 -> 4/6", lambda c: c["advancement"]["twin_valid_units_min_per_tranche"].__setitem__("2", "4/6")),
        m("R3 complete T3 9/12 -> 8/12", lambda c: c["advancement"]["complete_units_min_per_tranche"].__setitem__("3", "8/12")),
        m("R3 twin T3 denominator 6 (3/6)", lambda c: c["advancement"]["twin_valid_units_min_per_tranche"].__setitem__("3", "3/6")),
        m("R3 twin T2 missing", lambda c: c["advancement"]["twin_valid_units_min_per_tranche"].pop("2")),
        m("R3 complete T1 decimal 1.0", lambda c: c["advancement"]["complete_units_min_per_tranche"].__setitem__("1", 1.0)),
        m("R3 md twin T1 3/3 -> 2/3", None, md=lambda t: t.replace(": T1 3/3, T2 5/6, T3 9/12 units.", ": T1 2/3, T2 5/6, T3 9/12 units.", 1)),
        m("R3 md complete T3 9/12 -> 8/12", None, md=lambda t: t.replace("valid): T1 3/3, T2 5/6, T3 9/12", "valid): T1 3/3, T2 5/6, T3 8/12")),
        # rev3, repeat of md-json-consistency-unenforced: narrow section 8 prose while keeping searched tokens.
        m("R3 md preservation controls All 4 -> All 2", None, md=lambda t: t.replace("- All 4 preservation controls", "- All 2 preservation controls")),
        m("R3 md preservation All -> Some", None, md=lambda t: t.replace("- All 4 preservation controls", "- Some 4 preservation controls")),
        m("R3 md trigger Any -> More than 2 missed", None, md=lambda t: t.replace("- Any preservation control is missed.", "- More than 2 preservation control is missed.")),
        m("R3 md exact fractions -> rounded decimals", None, md=lambda t: t.replace("All rates are exact fractions", "All rates are rounded decimals")),
        m("R3 md never rounded -> may be rounded", None, md=lambda t: t.replace("never rounded", "may be rounded")),
        m("R3 md nothing released automatically -> tranches released", None, md=lambda t: t.replace("Nothing is released\n  automatically (`automatic_release: false`)", "Tranches are released\n  automatically (`automatic_release: true`)")),
        # rev2, finding md-json-consistency-unenforced: edit only the Markdown.
        m("F3 md 8 evidence gate 1/10 -> 1/2", None, md=lambda t: t.replace("invalid rate ≤ 1/10", "invalid rate ≤ 1/2")),
        m("F3 md 8 agreement 3/4 -> 1/2", None, md=lambda t: t.replace("for ≥ 3/4 of texts", "for ≥ 1/2 of texts")),
        m("F3 md 8 twins T2 5/6 -> 1/3", None, md=lambda t: t.replace("per tranche: T1 3/3, T2 5/6", "per tranche: T1 3/3, T2 1/3")),
        m("F3 md 8 unreliable 1/4 -> 1/2", None, md=lambda t: t.replace("rate is > 1/4.", "rate is > 1/2.")),
        m("F3 md 8 gate statement deleted", None, md=lambda t: t.replace("Evidence-binding invalid rate", "Evidence rate")),
        m("F3 md 5 retry count 2", None, md=lambda t: t.replace("At most 1 transport retry", "At most 2 transport retry")),
        m("F3 md 5 tranche-1 cap 120", None, md=lambda t: t.replace("| 73 | **100** | 27 |", "| 73 | **120** | 47 |")),
        m("F3 md 5 total cap 600", None, md=lambda t: t.replace("| 451 | **500** |", "| 451 | **600** |")),
        m("F3 md emptied", None, md=lambda t: None),
    ]
    raw = open(path).read()
    survived = []
    md_text = open(SPEC_MD, encoding="utf-8").read()
    for name, fn, rawfn, mdfn in mutants:
        if mdfn:
            new = mdfn(md_text)
            if new == md_text:
                print("NOT-APPLIED " + name); survived.append(name); continue
            killed = bool(run_checks(copy.deepcopy(base), quiet=True, md=new if new is not None else ""))
        elif rawfn:
            d = tempfile.mkdtemp(); p = os.path.join(d, "c.json")
            open(p, "w").write(rawfn(raw))
            try:
                load(p); killed = False
            except Refused:
                killed = True
        else:
            c = copy.deepcopy(base); fn(c)
            killed = bool(run_checks(c, quiet=True))
        print(("KILLED   " if killed else "SURVIVED ") + name)
        if not killed:
            survived.append(name)
    print("RESULT: %d/%d mutants killed" % (len(mutants) - len(survived), len(mutants)))
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
