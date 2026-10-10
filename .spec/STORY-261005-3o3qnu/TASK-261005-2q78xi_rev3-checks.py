"""Rev3 offline checks for SC-DEVWRITER-STAGED-VALIDATION v1.2. No model calls.

Every threshold, harm rule, outcome rule, precedence and the stage-5 cancel set is
read from the contract JSON and evaluated; nothing about the rules is hardcoded.
Hardcoded values are only the check *inputs* and the expected labels, which come
from the Markdown spec (§6.6, §7, §9.4).

Run:
  python3 TASK-261005-2q78xi_rev3-checks.py                 # full suite incl. T6 simulation (~1 min)
  python3 TASK-261005-2q78xi_rev3-checks.py --fast          # skip T6
  python3 TASK-261005-2q78xi_rev3-checks.py --contract X.json [--fast]
  python3 TASK-261005-2q78xi_rev3-checks.py --mutants       # run the same suite on mutated JSON copies
Exit: 0 all checks hold; 1 a check failed; 2 the contract was refused at load.
"""
import copy, itertools, json, math, os, random, subprocess, sys, tempfile
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = os.path.join(HERE, "validation-preregistration.json")
TOP_KEYS = {"spec_id", "version", "core", "languages", "invariant_count", "partitions", "labels",
            "oracle", "effect", "harm", "call_caps", "transport_retries_per_call",
            "contamination_ngram", "live_calls_authorized", "outcome_precedence", "outcome_rules",
            "outcome_rules_meta", "stage5_cancelled_by_stage4_labels", "stage2_cap_slack",
            "stage2_replacements_consume_cap"}


def refuse(msg):
    print("REFUSE " + msg); sys.exit(2)


def no_dupes(pairs):
    keys = [k for k, _ in pairs]
    dup = {k for k in keys if keys.count(k) > 1}
    if dup: refuse("duplicate keys %s" % sorted(dup))
    return dict(pairs)


def load(path):
    try:
        with open(path) as f: c = json.load(f, object_pairs_hook=no_dupes)
    except (OSError, ValueError) as e:
        refuse("unreadable contract %s: %s" % (path, e))
    unknown = set(c) - TOP_KEYS; missing = TOP_KEYS - set(c)
    if unknown or missing: refuse("unknown keys %s / missing keys %s" % (sorted(unknown), sorted(missing)))
    if c["live_calls_authorized"] is not False: refuse("live_calls_authorized must be false in stage 1")
    order = c["outcome_precedence"]
    if len(order) != len(set(order)) or set(order) != set(c["outcome_rules"]):
        refuse("precedence and rule set differ")
    return c


def wilson_lb(k, n, z=1.96):
    if n == 0: return 0.0
    p = k / n; d = 1 + z * z / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d


class Contract:
    def __init__(self, c):
        self.c = c
        self.consts = {k: v for sec in ("effect", "harm") for k, v in c[sec].items()
                       if isinstance(v, (int, float)) and not isinstance(v, bool)}
        self.order = c["outcome_precedence"]
        self.rules = c["outcome_rules"]
        self.effect_labels = c["outcome_rules_meta"]["effect_labels"]
        self.cancel = set(c["stage5_cancelled_by_stage4_labels"])

    def ev(self, expr, env):
        return bool(eval(expr, {"__builtins__": {}}, {**self.consts, "wilson_lb": wilson_lb, **env}))

    def harm_status(self, dh, lb, ub, on_k, n):
        env = dict(delta_point=dh, delta_lb=lb, delta_ub=ub, on_k=on_k, n=n)
        if self.ev(self.c["harm"]["breach_rule"], env): return "harm-breach"
        if self.ev(self.c["harm"]["excluded_rule"], env): return "harm-excluded"
        return "harm-not-excluded"

    def conditions(self, s):
        env = dict(unreadable=s.get("unreadable", False), contaminated=s.get("contaminated", False),
                   oracle_invalid=s.get("oracle_invalid", False), interim_breach=s.get("interim_breach", False),
                   harm_status=s.get("harm"), missing_pairs_fraction=s.get("missing_frac", 0.0),
                   cap_reached=s.get("cap_hit", False), delta=s["d"], lb=s["lb"], ub=s["ub"])
        return {k: self.ev(e, env) for k, e in self.rules.items()}

    def label(self, s):
        c = self.conditions(s)
        for name in self.order:
            if c[name]:
                return name + ("/" + s["harm"] if name in self.effect_labels else "")
        raise AssertionError("non-exhaustive partition: %r" % s)

    def stage5_runs(self, stage4_label):
        return stage4_label.split("/")[0] not in self.cancel


def run_suite(K, fast):
    fails = []
    def check(name, ok):
        print(("PASS " if ok else "FAIL ") + name); ok or fails.append(name.split()[0])

    E = K.effect_labels
    # T1 reviewer rev1 overlap example
    s = dict(d=-0.1, lb=-0.2, ub=-0.02, harm="harm-excluded")
    check("T1 overlap example resolves to exactly one effect label",
          [k for k, v in K.conditions(s).items() if v and k in E] == ["negative"])
    check("T1b label(negative example)", K.label(s) == "negative/harm-excluded")
    # T2 effect labels disjoint + exhaustive on grid
    grid = [x / 100 for x in range(-60, 61)]; overlap = gap = 0
    for lb, ub in itertools.product(grid, grid):
        if lb > ub: continue
        for d in {lb, (lb + ub) / 2, ub}:
            n = sum(v for k, v in K.conditions(dict(d=d, lb=lb, ub=ub, harm="harm-excluded")).items() if k in E)
            overlap += n > 1; gap += n == 0
    check("T2 effect labels mutually exclusive on grid", overlap == 0)
    check("T2b effect labels exhaustive on grid", gap == 0)
    # T3 gating rows win over effect rows
    base = dict(d=0.3, lb=0.2, ub=0.4, harm="harm-excluded")
    for flag, exp in [("unreadable", "unknown"), ("contaminated", "contaminated"),
                      ("oracle_invalid", "oracle-invalid"), ("interim_breach", "harm-breach-interim"),
                      ("cap_hit", "underpowered")]:
        check("T3 %s overrides effect-practical" % flag, K.label({**base, flag: True}) == exp)
    check("T3b harm-breach overrides effect-practical", K.label({**base, "harm": "harm-breach"}) == "harm-breach")
    check("T3c unknown overrides contaminated", K.label({**base, "unreadable": True, "contaminated": True}) == "unknown")
    # T4 imprecision is not breach
    check("T4 imprecise null harm -> harm-not-excluded", K.harm_status(0.0, -0.04, 0.09, 12, 216) == "harm-not-excluded")
    check("T4b precise null harm -> harm-excluded", K.harm_status(0.0, -0.04, 0.05, 12, 216) == "harm-excluded")
    check("T4c demonstrated harm -> harm-breach", K.harm_status(0.10, 0.04, 0.16, 30, 216) == "harm-breach")
    check("T4d small significant harm below margin -> excluded", K.harm_status(0.04, 0.01, 0.07, 15, 216) == "harm-excluded")
    check("T4e absolute on-rate breach", K.harm_status(0.0, -0.03, 0.03, 40, 216) == "harm-breach")
    check("T4f effect-practical with imprecise harm keeps qualifier",
          K.label(dict(d=0.2, lb=0.1, ub=0.3, harm="harm-not-excluded")) == "effect-practical/harm-not-excluded")
    check("T4g imprecise harm alone does not cancel stage 5",
          K.stage5_runs(K.label(dict(d=0.0, lb=-0.1, ub=0.1, harm="harm-not-excluded"))))
    check("T10 delta 0.12 with LB > 0 is subpractical (Δ_min 0.15)",
          K.label(dict(d=0.12, lb=0.05, ub=0.19, harm="harm-excluded")) == "effect-detectable-subpractical/harm-excluded")
    check("T10b delta 0.15 with LB > 0 is practical",
          K.label(dict(d=0.15, lb=0.05, ub=0.25, harm="harm-excluded")) == "effect-practical/harm-excluded")
    # T9 rev2 F3: demonstrated breach survives missing pairs / cap and cancels stage 5
    hb = K.harm_status(0.20, 0.08, 0.32, 50, 144)
    check("T9 breach on available data is harm-breach", hb == "harm-breach")
    lm = K.label(dict(d=0.0, lb=-0.1, ub=0.1, harm=hb, missing_frac=0.11))
    check("T9a breach+missing -> harm-breach (got %s)" % lm, lm == "harm-breach")
    lc = K.label(dict(d=0.0, lb=-0.1, ub=0.1, harm=hb, cap_hit=True))
    check("T9b breach+cap -> harm-breach (got %s)" % lc, lc == "harm-breach")
    check("T9c breach+missing and breach+cap cancel stage 5", not K.stage5_runs(lm) and not K.stage5_runs(lc))
    lu = K.label(dict(d=0.0, lb=-0.1, ub=0.1, harm="harm-not-excluded", missing_frac=0.11))
    check("T9d underpowered without breach -> underpowered, stage 5 runs", lu == "underpowered" and K.stage5_runs(lu))
    for g in ("unknown", "contaminated", "oracle-invalid", "harm-breach-interim"):
        check("T9e %s cancels stage 5" % g, not K.stage5_runs(g))
    for g in ("negative/harm-excluded", "inconclusive/harm-excluded", "no-practical-effect/harm-not-excluded"):
        check("T9f %s does not cancel stage 5" % g, K.stage5_runs(g))
    # T8 budgets from JSON
    cc = K.c["call_caps"]; sl = K.c["stage2_cap_slack"]
    s2 = 552 + 552 + 2 * (552 + 552) + (552 + 552); s3 = 576 + 48 + 48 + 96 + 48
    check("T8 stage2 worst case %d <= cap %d, slack %d" % (s2, cc["stage2"], cc["stage2"] - s2),
          s2 == sl["worst_case_calls"] and s2 <= cc["stage2"] and cc["stage2"] - s2 == sl["slack"])
    check("T8b stage3 planned %d <= cap %d" % (s3, cc["stage3"]), s3 <= cc["stage3"])
    check("T8c caps sum to total", sum(cc[k] for k in ("stage2", "stage3", "stage4", "stage5")) == cc["total"])
    if not fast:
        # T6 null-harm simulation on the JSON harm rules
        def boot_ci(diff, rng, B=1000):
            n = len(diff); ms = sorted(sum(rng.choice(diff) for _ in range(n)) / n for _ in range(B))
            return ms[int(.025 * B)], ms[int(.975 * B) - 1]
        rng = random.Random(1); R = 300; worst = 0
        print("null-harm simulation (R=%d, ΔH=0): n p P(breach) P(not-excluded) P(excluded)" % R)
        for n in (144, 216):
            for p in (0.03, 0.05, 0.08):
                cnt = {"harm-breach": 0, "harm-not-excluded": 0, "harm-excluded": 0}
                for _ in range(R):
                    on = [rng.random() < p for _ in range(n)]; off = [rng.random() < p for _ in range(n)]
                    diff = [a - b for a, b in zip(on, off)]; lb, ub = boot_ci(diff, rng)
                    cnt[K.harm_status(sum(diff) / n, lb, ub, sum(on), n)] += 1
                worst = max(worst, cnt["harm-breach"] / R)
                print("  %d %.2f %.3f %.3f %.3f" % (n, p, cnt["harm-breach"] / R, cnt["harm-not-excluded"] / R, cnt["harm-excluded"] / R))
        check("T6 null-harm false breach <= 0.05 at base rates 0.03-0.08", worst <= 0.05)
        dm = K.c["harm"]["delta_margin"]
        for n in (144, 216):
            for p in (0.05, 0.08):
                se = math.sqrt(2 * p * (1 - p) / n)
                print("  T7 exclusion power n=%d p=%.2f P(UB<=%.3f|ΔH=0)=%.2f" % (n, p, dm, NormalDist().cdf(dm / se - 1.96)))
    return fails


# Mutants: each is a contract-breaking JSON edit; the suite above must reject it
# through the named check(s) listed, by actually running on the mutated file.
def _rev2_order(c): o = c["outcome_precedence"]; o.remove("underpowered"); o.insert(o.index("harm-breach"), "underpowered")
def _swap_effect(c): o = c["outcome_precedence"]; i, j = o.index("negative"), o.index("no-practical-effect"); o[i], o[j] = o[j], o[i]
MUTANTS = [
    ("margin-0.05", lambda c: c["harm"].__setitem__("delta_margin", 0.05), {"T4d"}),
    ("reversed-precedence", lambda c: c["outcome_precedence"].reverse(), {"T3", "T9a"}),
    ("rev1-overlapping-no-practical", lambda c: c["outcome_rules"].__setitem__("no-practical-effect", "lb <= 0 and ub < practical_threshold"), {"T1", "T2"}),
    ("rev1-overlap+swapped-order", lambda c: (c["outcome_rules"].__setitem__("no-practical-effect", "lb <= 0 and ub < practical_threshold"), _swap_effect(c)), {"T1", "T1b"}),
    ("narrowing-rev2-order-underpowered-above-breach", _rev2_order, {"T9a", "T9b", "T9c"}),
    ("imprecision-as-breach", lambda c: c["harm"].__setitem__("breach_rule", "delta_ub > delta_margin or wilson_lb(on_k, n) > absolute_on_rate_cap"), {"T4"}),
    ("breach-not-cancelling", lambda c: c["stage5_cancelled_by_stage4_labels"].remove("harm-breach"), {"T9c"}),
    ("practical-threshold-0.10", lambda c: c["effect"].__setitem__("practical_threshold", 0.10), {"T10"}),
]


def run_mutants(path):
    base = load(path); bad = []
    with tempfile.TemporaryDirectory() as td:
        for name, mut, expect in MUTANTS:
            c = copy.deepcopy(base); mut(c)
            mp = os.path.join(td, name + ".json"); json.dump(c, open(mp, "w"))
            r = subprocess.run([sys.executable, __file__, "--contract", mp, "--fast"], capture_output=True, text=True)
            failed = {l.split()[1] for l in r.stdout.splitlines() if l.startswith("FAIL ")}
            ok = r.returncode == 1 and expect <= failed and (expect or failed)
            print("%s mutant %-48s rc=%d failed=%s expected⊇%s" % ("KILLED" if ok else "SURVIVED", name, r.returncode, sorted(failed), sorted(expect)))
            ok or bad.append(name)
        for name, text in [("duplicate-key", open(path).read().replace('"version": "1.2",', '"version": "1.2", "version": "1.1",', 1)),
                           ("unknown-key", open(path).read().replace('{', '{"extra_rule": 1,', 1)),
                           ("live-calls-true", open(path).read().replace('"live_calls_authorized": false', '"live_calls_authorized": true'))]:
            mp = os.path.join(td, name + ".json"); open(mp, "w").write(text)
            r = subprocess.run([sys.executable, __file__, "--contract", mp, "--fast"], capture_output=True, text=True)
            ok = r.returncode == 2 and r.stdout.startswith("REFUSE")
            print("%s mutant %-48s rc=%d %s" % ("KILLED" if ok else "SURVIVED", name, r.returncode, r.stdout.strip()[:70]))
            ok or bad.append(name)
    print("mutants killed %d/%d" % (len(MUTANTS) + 3 - len(bad), len(MUTANTS) + 3))
    return bad


if __name__ == "__main__":
    a = sys.argv[1:]
    path = a[a.index("--contract") + 1] if "--contract" in a else DEFAULT
    if "--mutants" in a:
        sys.exit(1 if run_mutants(path) else 0)
    fails = run_suite(Contract(load(path)), "--fast" in a)
    sys.exit(1 if fails else 0)
