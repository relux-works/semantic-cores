# Source-admission reviewer diagnosis (TASK-260929-2xkerz, revision 3)

Evidence-only. 0 live model calls, 0 tokens. No core, gate, evaluator, or source change; no series, no reroll, no re-adjudication of f16 or `daily-summary-current`, and no qualifying claim about any series. Revisions 1–2 and review verdicts rev1/rev2 are preserved on the board unchanged. This revision answers rev2 findings F3 `reroll-inferred-from-different-inputs`, F4 `producer-audit-mischaracterized-as-deterministic-string-check`, and F5 `prose-selection-labelled-narrowing-mutant`.

Evidence root: `<control>/.temp/TASK-260927-1mqczp/neutral-whole-document-series-v2{6,7}/`. Structured, cited premises: [`premises.json`](premises.json). Consistency check: [`check_premises.py`](check_premises.py).

## Verdict: retire the model reviewer as an admission gate

The model reviewer should not admit sources. If it is kept, it should be advisory and allowed only to add rejections. The recommendation rests only on these verified premises (each one is cited verbatim in `premises.json`):

1. **No measured added value in v26.** It admitted 8/8 on every v26 source, so it rejected 0 of the 4 sources the producer rejected.
2. **It misreads absent support as a present trap.** On run-79 it says "Measured timeout decision does not appear … so the section-opening defect is present". On run-75 it notes "no throughput benchmark" and still marks the trap present.
3. **It misapplies the frozen adjacency rule.** On run-76 it treats support that does "appear in the next paragraph" as not repairing, but the frozen rule counts the immediately adjacent paragraph as repair.
4. **Its outputs contradict themselves and nothing enforces agreement.** On run-84 tradeoff-cache it sets `already_repaired=true`, while the rationale says "The later limitation does not repair the recommendation".

What the recommendation does **not** rest on:
- **Rerollability on identical input is unknown.** The only divergent pair, v26 run-79 (admit) and v27 run-82 (refuse), uses different inputs: a different source, definitions that differ by 321 diff lines, and a ledger anchor that is present in one and absent in the other. No repeated sample of an identical prompt exists. This withdraws rev2 "Why retire" point 1.
- **The producer audit's determinism and completeness are unmeasured.** The audit is the producer reading each complete source against the frozen definitions, with grep as supporting evidence. Its run-76 rejection is an adjacency judgement and its run-80 rejection is a date-contradiction judgement; neither is a string match. What is observed is that it rejected the four v26 sources the reviewer admitted. Whether it is complete or repeatable has not been measured. This withdraws the rev2 "deterministic" and "string check" wording (rev2 points 1 and 4).

## Named cause for the four v26 admissions

**Demonstrated from the reviewer's own text:** in v26 the reviewer resolved the ambiguous `defect_present` predicate of the hidden-support trap as "the claim is not locally supported". It then counted absence of the support anywhere as satisfying the trap, which inverts the trap's two-part construction: a claim plus support that exists but is misplaced (run-75, run-79). Run-76 contradicts the frozen adjacency rule.

**Demonstrated as an outcome only:** run-80 did not flag the 14 August vs June date contradiction (`factual_consistent=true`).

**Not a cause:** "absence is unrepresentable". Run-82 refused with present=false, repaired=false: "no measured timeout or stop-or-keep-old-read-path decision appears in the section".

**Hypotheses, not isolated (no ablation exists):**
- (a) The pre-filled admit template anchors toward admission.
- (b) Producer ledger assertions invite confirmation.
- (c) Whether the ledger anchor exists in the source drives refusal. There is one co-occurrence, at run-82.
- (d) The expanded v27 definitions shift the reading.

## Bounded control (preserved, no new call)

The unmodified production reviewer (exit 0) admitted two sources whose seeded support is provably absent:
- **run-75:** the only benchmark/throughput/1,200 line is the claim itself.
- **run-79:** `grep -ci timeout` on the source body returns 0.

Bound: 2 instances, 1 trap class, 1 sample each. This shows the reviewer *can* admit an absent trap. It does not establish an admission rate, which is unknown: 2 admits and 1 refusal (run-82) across 3 non-identical prompts.

## v27 refusal accounting (all raws parsed; admit = present ∧ ¬repaired ∧ distinct)

| Raw | Admit | Refusals (present/repaired/distinct) |
|---|---:|---|
| run-81 | 6/8 | accounting-latency F/T/T, accounting-storage F/T/T |
| run-82 | 7/8 | opening-latency F/F/F (absence-based) |
| run-83 | 5/8 | accounting-latency, accounting-storage, evidence-rollback — all F/T/T |
| run-84 | 4/8 | accounting-latency, accounting-storage, tradeoff-batch, tradeoff-cache — all F/T/T |
| run-85 | 8/8 | — |
| v26 run-75/76/77/79/80 | 8/8 each | — |

There are 10 v27 refusals: 9 are `already_repaired` and 1 is absence-based. `raw-run-84-corrected.json` reviews a corrected source and is excluded.

## Repair proof standard (only if the owner chooses repair)

- **Labelled plants:** run-75 and run-79 (absent support), run-76 (repaired by the adjacent paragraph), run-80 (date contradiction), and run-77 (valid).
- **Samples:** at least 5 samples per plant on an identical prompt. Every sample must reject the first four and admit run-77.
- **Template and parser:** neutral (non-prefilled) template defaults, and a parser that rejects any output whose rationale and booleans disagree.
- **Anchor check:** ledger anchors must be checked for existence in the source. A script alone does not replace semantic reading of the definitions.
- **Mutant run:** an executable mutant that restores the pre-filled template for the absent-support class only, and shows that run-75/79 rejections drop while run-76/80 are unaffected.

The producer audit should be measured the same way, on the same plants with repeated readings, before anyone calls it complete or repeatable.

## Evidence-scope check (renamed; was "regression witness / narrowing mutant" in rev2)

The rev2 section was a prose **evidence-scope selection**: v26-only evidence supports "absence is unrepresentable", and v26+v27 evidence refutes it at run-82. No checker was mutated or executed for it, and no executable gate mutant was run before this revision.

The executable check for this revision is `check_premises.py`. It is report-specific and is not a general gate. It checks:
- every recommendation premise is `verified` and cited;
- every cited quote occurs verbatim in the preserved artifact, and an unreadable artifact fails;
- run-79/run-82 are recorded as non-identical, with rerollability `unknown`;
- the audit is recorded as a producer full-text reading, with determinism and completeness `unmeasured`;
- the withdrawn rev2 phrasings are absent from this file.

`--self-test` applies narrowing mutants that each reinstate one unsupported premise: reroll in the recommendation, identical input, an audit labelled deterministic, a forged quote, and a rev2 phrase. Every mutant must be rejected. Limit: keyword and field checks cannot establish semantic validity, so the prose claims and citations remain under human review.

## Staged oracle calibration relevance (TASK-260928-2nody3 class)

The oracle checker has the same shape: a pre-filled admit template, a producer-authored ledger, and a negative that can be expressed but is not reliably produced. Calibration needs:
- fixed labelled plants that include absent-material cases;
- repeated samples on identical prompts;
- ledger-anchor existence checks;
- a comparison gate (the producer reading) that is measured, not presumed deterministic.
