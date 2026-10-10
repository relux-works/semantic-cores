# Feasibility pilot for staged semantic-core validation (v1.3 proposal)

- **Spec ID:** `SC-DEVWRITER-FEASIBILITY-PILOT`
- **Version:** `1.3`. Revision history is in §12.
- **Status:** offline proposal, pending independent review (`TASK-261005-2v29y0`).
  No model output for this pilot or for the v1.2 study exists. No live call is
  authorized.
- **Story:** `STORY-261005-3o3qnu`.
- **Machine-readable contract:** `feasibility-pilot-v1.3.json`. The offline checks
  and cost ledger are in `TASK-261005-2v29y0_pilot-checks.py`. The JSON is the
  authoritative contract. Check P8 reads this file and binds exactly these
  statements to the JSON. Each must occur once, with the JSON value:
  - §5: the three ledger rows, the total row and cap, and the transport retry
    count.
  - §8 gates: the evidence-invalid maximum, the label agreement minimum, the
    ambiguous maximum, the per-tranche twin-valid and complete-unit counts,
    the preservation-control count gate, the token factor, the
    `rate_semantics` sentence, and `automatic_release: false`.
  - §8 unreliable triggers: the evidence-invalid and agreement triggers, and
    the preservation-control trigger.

  Any mismatch fails the checks, and the pilot must not start until a
  reviewed revision fixes it. Every frozen number in §5 and §8 is in this
  list. Other text, including the rest of the §8 prose and every number
  outside §5 and §8, is explanation and is not bound by P8.
- **Relation to v1.2:** `validation-preregistration.md` / `.json` (v1.2: 552
  documents, 12,350 calls) is **superseded as an execution proposal** and kept
  byte-for-byte. Its JSON SHA-256 `b2b0355…d8ed7f9` is pinned and checked (P7).
  Its review history stands. Its confirmatory design (§§5–7 there) remains the
  reference for a *future*, separately authorized confirmatory study.

## 1. Why this revision exists

On 2026-10-05 the owner rejected the v1.2 budget as premature: 12,350 calls
committed before anyone knows whether the measurement works, what it costs in
tokens, or how much operator time it takes. This revision does not ask whether
v27 works. It asks a narrower question first: **can this measurement be done
reliably and affordably?** It answers that with a small pilot whose cost is
fixed in advance and that grows only when the owner explicitly releases the
next step.

## 2. The pilot's question and what it cannot claim

The pilot answers four questions. Each one ends as *reliable*, *unreliable*
or *inconclusive*:

1. **Measurement feasibility.** Do the oracle and the preservation auditor
   return well-formed, evidence-bound verdicts on authored text and on edited
   text?
2. **Label and evidence validity.** Do two independent labellers agree on the
   target invariant? Are twins really compliant? Does the human intake work?
3. **Operational labor.** How many operator and human-labeller minutes does
   one unit take?
4. **Actual tokens.** What input, output and reasoning token usage do the
   providers actually report per role, and what does that project for a later
   study?

**What the pilot cannot claim.** It cannot validate the core, show an effect,
or show harm or its absence. There is one twin pair per cell and one editor
generation per condition. That supports no per-invariant or per-language
conclusion and no pooled efficacy inference. The pilot never computes `Δ`, a
bootstrap interval, a McNemar p-value, a per-invariant rate or a harm status
(JSON `forbidden_statistics`). Bootstrap replicates would not increase the
sample size in any case. The pilot archives the raw on/off verdicts only as
evidence that the pipeline works. A report that uses any term in
`forbidden_claim_terms` ("validated", "core-effective", "effect-practical",
"harm-excluded", "confirmatory") fails review.

The pilot is exploratory. Its texts are never eligible for any future holdout
(`pilot_texts_future_holdout_eligible: false`). A later confirmatory study needs
a new, reviewed protocol, newly authored held-out texts and its own owner
authorization.

## 3. Frozen inputs (unchanged from v1.2)

- Core v27 `CORE.md` SHA-256
  `3a9bbe4b2acf7c04ffd781a3969b923020b1e3aa2ba1b1e6444903408c9e18f4`, taxonomy
  `ad18e4befc188482aadfdf5821b4e5ec56724dc53458be3c524f57dc653c6fa8`, from commit `076f020`, evaluator 2.3. The pilot hashes the core
  before the first call and refuses on a mismatch (v1.2 §1 rules apply).
- No change to the runtime `CORE.md`, taxonomy, evaluator or gates, and no
  extra core-refinement round. The one spent refinement round
  (`TASK-260929-1ubrw5`) stays spent.
- The pilot reuses existing deterministic infrastructure and does not build a
  second framework: `tools/corpus_contract.py` (fail-closed parsing, blind
  packets, human-return validation, credential-reference shape, ledger
  validation), plus the evaluator 2.3 `build-source-fact-prompt`,
  `build-counterpart-audit-prompt` and the matching validators.

## 4. Unit of measurement

One **unit** is one **twin pair** in one invariant × language cell, measured
end to end. A unit includes every call it needs:

| Role | Calls / unit | What it does |
| --- | ---: | --- |
| author | 1 | Writes the violating text `v` and its compliant twin `t` in one context, exactly 1 call per unit (P3 binds `author == 1`). The author knows both texts, so this does not break independence. |
| labeller `L1` | 2 | One isolated context per text. All 12 invariants are judged in one call, with quoted evidence and an ambiguity flag. |
| labeller `L2` | 2 | Same as `L1`, from a different model family (v1.2 §4.4), in its own isolated contexts. JSON `labeller_independence` records this; which family is an owner decision in the authorization packet. |
| fact inventory | 2 | Source-only inventory per text (evaluator 2.3). |
| oracle on sources | 2 | Target invariant only, on `v` and on `t`. `t` is the known-negative control. |
| editor | 4 | `v` and `t` × `off` and `on` × 1 generation. |
| oracle on outputs | 4 | Target invariant only, once per edited output. |
| preservation audit | 4 | Once per edited output, against that output's own source inventory. |
| **Total** | **21** | |

The unit also includes the human work in §6: two source-label audits and one
blind edited-output label.

**Oracle multiplicity is resolved.** One oracle call judges one text against
one named invariant: the cell's target. There is no hidden 12× fan-out. The
labellers check the 11 off-target invariants inside their single 12-invariant
call. The oracle does not judge introduced off-target violations, as already
stated in v1.2 §12.

**Inventory sharing.** An inventory is a judgment about specific bytes. It is
reused only when two sources are byte-identical, checked by SHA-256 (P6). The
twins `v` and `t` differ, so each gets its own inventory. The legitimate reuse
case is the preservation controls: deliberately mutated outputs of a pilot
source are audited against that source's inventory, and the source bytes are
identical by construction. No judgment is ever reused across altered text.

**Multi-item requests** are forbidden for labels and the oracle. Each text gets
its own context, so one item's verdict or refusal cannot influence another's.
A refusal is recorded per item.

**Not replaced.** A unit that fails anywhere (an ambiguous label, an invalid
twin, malformed evidence, a refusal) stays in the data as failed
(`replacements_per_unit: 0`). The failure rate is one of the things the pilot
measures. Replacing failed units would turn the pilot into a reroll toward
favourable data.

## 5. Progressive ramp and exact call ledger

The pilot ramps through `n → 2n → 4n` units (factor 2, not *e*) with `n = 3`
and a maximum of 3 rungs. Each tranche adds only new, manifest-bound units in
cells no earlier tranche used. Transport retries are bounded by each
tranche's cap reserve (`retry_bound: tranche-cap-reserve`). The caps do
**not** guarantee one retry for every call: a T1 where every call retried once
would need 146 calls, but the cap stops it at 100.

| Tranche | Units | Unit calls (×21) | Fixed block | Planned | Cap | Retry reserve |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 63 | 10 | 73 | **100** | 27 |
| 2 | 6 | 126 | 0 | 126 | 138 | 12 |
| 3 | 12 | 252 | 0 | 252 | 262 | 10 |
| **Total** | **21** | 441 | 10 | 451 | **500** | 49 |

Tranche 1's fixed block has two parts:

- **Oracle repeat subset (6 calls):** one repeat oracle run on each of the 6
  source texts of tranche 1. This replaces the v1.2 triplicate-on-every-text
  design and gives an early, cheap look at repeat stability.
- **Preservation controls (4 calls):** 2 per language. Each is a hand-built
  output with one deleted fact or one altered numeric token, audited against
  the reused byte-identical source inventory.

**Why `n = 3`.**

- With 21 calls per unit, `n = 4` would need 28 units (588 planned calls),
  which exceeds 500 before any retry.
- `n = 3` fits tranche 1 at 73 planned calls (≤ 100), and the full ramp fits at
  451 planned calls (≤ 500).
- `n` was not inflated by hiding role calls: P3 checks that each role's count
  equals texts × conditions × generations.

**Infeasibility diagnosis (stated, not hidden).** The owner's starting proposal
was 12 invariants × EN/RU × 1 pair = 48 documents. That needs 24 × 21 + 10 =
**514 planned calls before any retry reserve**, which is over 500. The
smallest designs that would cover every cell are:

- **(a) Accept 21 of 24 cells (recommended).** This is the design above. Every
  invariant is covered at least once. 9 invariants are covered in both
  languages. `en-09`, `en-12` and `ru-10` are not covered.
- **(b) Cover all 24 cells at the same unit cost.** That needs a cap of about
  560 (514 planned plus about 10% reserve), which is a separate owner decision.
- **(c) Cut the unit.** Possible cuts are dropping twin editing or using one
  labeller. Both are rejected because they remove a paired control or label
  independence, which are gates the owner asked to keep.

**Cell schedule (frozen, disjoint; JSON `cell_schedule`).**

- **T1:** `en-01`, `ru-05`, `en-11`. Spans both languages and three
  invariants, including the two longest descriptions. It is *not*
  representative of all 24 cells.
- **T2:** `ru-02`, `en-03`, `ru-04`, `en-06`, `ru-07`, `en-08`. T1 + T2 cover
  9 invariants.
- **T3:** `ru-09`, `en-10`, `ru-12`, `ru-01`, `en-05`, `ru-11`, `en-02`,
  `ru-03`, `en-04`, `ru-06`, `en-07`, `ru-08`. After T3, all 12 invariants are
  covered (10 EN and 11 RU cells).

The schedule was fixed before any output and without reference to any result.
If a later tranche is not released, coverage stays partial, and the report
says so.

**Caps and retries.**

- At most 1 transport retry per call (`transport_retries_per_call: 1`), with
  the same frozen input, and only while the tranche's cap reserve lasts.
- Semantic failures are never retried.
- When a tranche reaches its cap, it stops. Units without all 21 valid calls
  count as incomplete, and the tranche reports `inconclusive` for any question
  it could not answer. The cap is never raised inside a tranche.
- A provider usage or quota stop is `blocked` (v1.2 §8).

## 6. Human work and labor accounting

- **Human audit.** For every unit, a human auditor reviews `L1`/`L2`
  disagreements and labels both source texts blind (v1.2 §4.3 packets,
  returns and validation, reused through `corpus_contract.py`). The auditor
  also labels one edited output for the target invariant, alternating `off`
  and `on` by unit order and blind to condition. That gives 21 edited-text
  labels in total.
- **Owner alternative.** The owner may choose `model-consensus` in the
  authorization packet. The pilot then reports "agreement with model
  consensus", and question 2 can at best be `inconclusive` for human validity.
- **Labor estimate (assumption, to be replaced by observed values).** About
  8–15 minutes per text label, so 24–45 minutes per unit, plus 1–2 operator
  hours per tranche for manifest, preflight and inspection.
  - T1: about 2.2–4.3 h.
  - Full pilot: about 11.4–21.8 h.
- Every tranche records actual wall-clock minutes per role from timestamps and
  operator logs. Those observed minutes are the labor evidence. The estimate
  above is not.

## 7. Token estimate (offline, character approximation)

No tokenizer is installed locally, and no network or model call was made.

- The figures below are **character approximations**: tokens fall between
  chars/4.5 and chars/2.5. The wide band covers EN and RU tokenization.
- Fixed components are **measured byte counts** from `076f020`:
  - `CORE.md`: 9,130 B
  - the 12 taxonomy descriptions: 9,048 B total, largest 1,979 B
  - `SOURCE_FACT_PROMPT`: 1,832 B
  - `COUNTERPART_AUDIT_PROMPT`: 4,148 B
- Prompt templates that are not written yet have frozen size budgets, which
  their authoring must respect:
  - author: 2,500 B
  - label instructions: 1,500 B
  - oracle rubric: 1,500 B
  - editor base prompt: 233 B (v1.2 §6.1)
- Documents are assumed to be 250–600 words.

| Role | Calls / unit | Input tokens | Visible output tokens |
| --- | ---: | ---: | ---: |
| author | 1 | 581–1,791 | 688–3,360 |
| labellers L1+L2 | 4 | 10,753–23,596 | 533–2,400 |
| fact inventory | 2 | 1,503–4,825 | 355–2,400 |
| oracle (sources + outputs) | 6 | 4,224–18,429 | 400–1,920 |
| editor (off/on average) | 4 | 5,642–14,396 | 1,377–6,720 |
| preservation audit | 4 | 7,153–24,876 | 1,333–6,400 |
| **Unit** | **21** | **29,859–87,917** | **4,688–23,200** |

- **Per-tranche projection, excluding reasoning tokens and the 10 fixed
  calls:**
  - T1: 90k–264k input / 14k–70k output.
  - T2: 179k–528k input / 28k–139k output.
  - T3: 358k–1,055k input / 56k–278k output.
- **Reasoning tokens cannot be observed offline** and are not estimated. They
  can dominate cost at higher effort settings.
- These are **ranges, not observations**. Tranche 1 must log the
  provider-reported input, output and reasoning (or `not_reported`) usage per
  call. From then on, the report shows estimated and observed values in
  separate columns.

## 8. Advancement and stop rules (frozen before the first call)

**What advancement may use.** Advancement from tranche *k* to *k+1* uses only
the JSON `advancement.inputs`:

- evidence validity
- label agreement
- ambiguity
- twin validity
- unit completeness
- observed tokens per unit
- operator minutes
- human-intake validity
- projected next-tranche calls
- an owner release record

**What advancement may never use.** Repair rates, on/off differences or any
significance test. P5 requires `advancement.inputs` to equal exactly the 10
inputs above, in that order, so any added input fails, whatever it is called.
The raw on/off verdicts are archived as descriptive records; no rate,
difference, interval or test is computed from them in the pilot. Repeated peeking at
effect data can neither validate the core nor release a tranche.

**Gates for the next tranche.** These are pilot screening gates, not
confirmatory thresholds. With 6–24 texts per tranche they are deliberately
coarse.

All rates are exact fractions of integer counts
(`rate_semantics: exact-fraction-of-integer-counts`), never rounded
decimals.

- Evidence-binding invalid rate ≤ 1/10 of the tranche's calls. Invalid means
  malformed, unparsable, a span not found verbatim, a missing span, or a
  refusal.
- `L1`/`L2` agree on the target invariant for ≥ 3/4 of texts, and the
  ambiguous rate is ≤ 1/4.
- Twins valid (compliant per both labellers or after adjudication), in
  units per tranche: T1 3/3, T2 5/6, T3 9/12 units.
- Complete units (all 21 calls valid): T1 3/3, T2 5/6, T3 9/12 units.
- These two unit gates are integer counts frozen per tranche. Each is the
  smallest count k with k/n ≥ 0.67, which is the bar rev 1 set with a decimal.
  Rev 2 replaced it with `2/3`. That was a **threshold change**, not a
  formatting fix: it relaxed T1 from 3 of 3 to 2 of 3 units. No rationale was
  preregistered for it, and making a gate easier before the first call is
  exactly the favourable loosening the pilot must avoid. Rev 3 therefore
  restores the rev-1 bar as explicit integers. T1 tolerates no failed unit.
  This is strict at n = 3: a single transient failure in T1 gives
  `inconclusive`, not a release. That is the intended cost of a small first
  tranche. Any later change to these counts needs a new reviewed revision
  before the first call, with its own rationale.
- All 4 preservation controls detected (T1).
- Observed tokens per unit ≤ 3/2 × the high estimate in §7, *or* the owner
  accepts the observed figure explicitly in the release record.
- Human returns valid under v1.2 §4.3, or `model-consensus` recorded by the
  owner.
- The next tranche's projected calls, recomputed from observed retry and
  failure rates, fit its cap.
- **A separate owner release record** for the next tranche. It cites the
  observed cost and labor evidence of the tranches so far. Nothing is released
  automatically (`automatic_release: false`). An agent cannot write it.

**Outcome labels.** The label is the first that applies, in JSON `outcomes`
order:

1. **`unknown`:** a required record is unreadable, or a fail-closed read failed.
   A failed read is never treated as "absent".
2. **`measurement-unreliable`:** any of the following.
   - The evidence-invalid rate is > 1/4.
   - `L1`/`L2` target agreement is < 1/2.
   - Any preservation control is missed.
   - A fail-closed parser bypass is found.
3. **`inconclusive`:** any of the following, without an unreliable trigger.
   - A gate above failed.
   - A cap or quota was reached before the scheduled units were complete.
   - The owner did not release the next tranche.
4. **`measurement-feasible`:** every gate held through the last released
   tranche.

Even then, "feasible" means *the measurement can be run and its evidence is
valid at the observed cost*. It never means the core works.

A failed tranche ends the pilot with that bounded negative or inconclusive
result. It is not rerun to get a better one. Rerunning would need a new,
reviewed protocol version.

## 9. Preconditions before tranche 1 (not done here)

- **Reviews.** This proposal passes independent review.
- **Frozen prompt templates.** The author, label and oracle prompt templates
  are written within the §7 byte budgets, then frozen and reviewed. This
  includes the oracle evidence-binding validator, with negative controls for
  missing, paraphrased and wrong-document spans (v1.2 §11 stage 3).
- **`tools/corpus_contract.py` extended for the pilot frame.** This is
  developer work in a separate task, because the doc-writer role does not
  change code. The current tool is pinned to the v1.2 JSON digest and the
  `C|M|H` document-ID shape. The extension needs:
  - a partition `P`;
  - pair-unit counts;
  - the ledger kinds `oracle`, `editor` and `audit`;
  - per-call usage fields; and
  - per-tranche caps.
  Each new check needs a known-violation negative control and a narrowing
  mutant. Until this exists, `preflight` refuses, which is the correct
  fail-closed state.
- **Authorization.** The owner signs the tranche-1 authorization packet
  (`TASK-261005-2v29y0_authorization-packet.md`).

## 10. Offline evidence delivered with this revision

`python3 TASK-261005-2v29y0_pilot-checks.py` → exit 0. It runs the following
checks:

- **P1:** ramp shape.
- **P2:** caps.
- **P3:** explicit role multiplicity, including oracle = 1 invariant per call.
- **P4:** disjoint, complete schedule.
- **P5:** feasibility-only outcomes, with no effect inputs, rerolls, holdout
  reuse or automatic release.
- **P6:** byte-identical inventory sharing, with a negative control.
- **P7:** v1.2 retained.

- **P8:** every frozen value, compared exactly. This covers the status, claim
  and statistic prohibitions, the unit call vector (including `author == 1`),
  the fixed blocks (6 oracle repeats and 4 preservation controls), the retry
  count and bound, `labeller_independence`, `sealing_required`, every
  advancement threshold, and every unreliable trigger. It also reads this
  Markdown and requires the §5 ledger rows and the §8 gate and trigger numbers
  to equal the JSON.

It also prints the ledger, the 24-cell diagnosis and the token table.

`--mutants` → exit 0: it kills 75/75 mutants. The 20 from revision 1 include:

- a tranche-1 cap of 101 and a total cap of 501;
- `n = 4` without new caps;
- factor-*e* rungs;
- a hidden 12× oracle;
- undercounted oracle calls and a single labeller;
- an effect-based advancement input;
- rerolls and overlapping or missing cells;
- a `core-validated` outcome;
- triplicate generations;
- holdout reuse and automatic release;
- a dropped `off` arm;
- inventories shared across twins;
- live-calls-true, duplicate-key and unknown-key contracts.

The 40 added in revision 2 answer the rev-1 review findings with narrowing
mutants, not only deletions:

- **`effect-filter-token-match`:** effect inputs named `on_minus_off_rate`,
  `improvement_rate`, or swapped in for an allowlisted input.
- **`advancement-gates-unchecked`:** each threshold loosened (for example
  `9/10`, `0/1`, `1/3`, `10/1`), a decimal `0.67` in place of an exact value, each
  unreliable trigger disabled or loosened, a forbidden claim term or statistic
  dropped, 10 retries, a guaranteed-per-call retry bound, `author` 0 or 2, a
  changed human item count, a changed fixed block, `sealing_required: true`,
  `status: authorized`, and weakened `L2` independence.
- **`md-json-consistency-unenforced`:** Markdown-only edits to §8 gates and
  triggers, a deleted gate statement, the §5 retry count, the tranche-1 cap,
  the total cap, and an emptied Markdown file. The JSON is unchanged in each.

Revision 3 adds 15 mutants and replaces 4 of the earlier ones (the scalar unit-gate and §8 twins mutants now target per-tranche counts):

- **`threshold-change-unrationalized`:** in the JSON, T1 3/3 → 2/3 for each
  unit gate, T2 5/6 → 4/6, T3 9/12 → 8/12, a wrong denominator, a missing
  tranche and a decimal. In the Markdown, T1 3/3 → 2/3 and T3 9/12 → 8/12.
- **`md-json-consistency-unenforced` (repeat):** Markdown-only narrowings
  that keep the searched tokens. "All 4" → "All 2" and "All" → "Some"
  preservation controls; "Any preservation control is missed" → "More than 2
  …"; "exact fractions" → "rounded decimals"; "never rounded" → "may be
  rounded"; and automatic release switched on.

The reviewer's `review-attack-rev1.py` (13 mutants, 13/13 survived on rev 1)
kills 13/13 on rev 2.

These checks prove that the contract is internally consistent. They do not
prove that any label, verdict or cost estimate is right.

## 11. Known limits

- 21 of 24 cells are covered, with n = 1 per cell. The pilot is not
  representative of document difficulty and makes no per-cell inference.
- Token figures are character approximations until tranche 1 reports usage.
  Reasoning tokens are unknown.
- The labor figures are assumptions until they are observed.
- A thin retry reserve in T2 and T3 (about 9% and 4%) can end a tranche early
  as `inconclusive`. That is the intended fail-closed outcome.
- The pilot is synthetic single-violation text. The v1.2 §12 limits still
  apply.

## 12. Revision history

- **1.0–1.2:** `validation-preregistration.md` (retained, superseded as an
  execution proposal by 1.3).
- **1.3** (`TASK-261005-2v29y0`, 2026-10-05). An offline feasibility pilot that
  replaces the 552-document, 12,350-call plan as the next executable step:
  - a 21-call pair unit;
  - an `n = 3` → 6 → 12 ramp with caps of 100/138/262 (500 total);
  - an explicit oracle multiplicity;
  - a repeat subset in place of triplicate runs;
  - an infeasibility diagnosis for 24/24 coverage;
  - feasibility-only outcomes; and
  - an authorization packet.

  No live call was made, and the runtime core, taxonomy, evaluator and gates
  were not changed.
- **1.3 revision 2** (`TASK-261005-2v29y0`, 2026-10-05). Answers the rev-1
  review (`changes_requested`, three findings). The ramp, unit, ledger,
  schedule and budget are unchanged.
  - The P5 effect blacklist is replaced by an exact allowlist of the 10
    advancement inputs.
  - P8 compares every frozen value exactly. It covers thresholds, triggers,
    prohibitions, the unit vector with `author == 1`, fixed blocks, retries,
    `labeller_independence`, `sealing_required` and status.
  - P8 reads this Markdown and binds the §5 and §8 numbers to the JSON. The
    header now states that the JSON is authoritative and names what P8 binds.
  - Thresholds are exact fractions (`2/3`, not `0.67`), so 2 of 3 T1 units
    pass.
  - The retry wording now says retries are bounded by the cap reserve. It no
    longer implies one guaranteed retry for every call.
  - `L2` independence is recorded in the JSON.
  - `tools/corpus_contract.py` is still v1.2. Extending it remains a separate,
    tracked developer prerequisite (§9). Pilot preflight does not work yet.
- **1.3 revision 3** (`TASK-261005-2v29y0`, 2026-10-05). Answers the rev-2
  review (`changes_requested`, two findings). The ramp, unit, ledger,
  schedule, budget and the 10-input allowlist are unchanged.
  - `threshold-change-unrationalized`: rev 2's `2/3` was a threshold change
    that relaxed T1 from 3/3 to 2/3, not a reading fix. Rev 3 restores the
    rev-1 bar as frozen integer counts per tranche (T1 3/3, T2 5/6, T3
    9/12, the smallest k with k/n ≥ 0.67). It records that rationale in §8.
    P8 requires k == ceil(0.67 n) and a denominator equal to the rung.
  - `md-json-consistency-unenforced` (repeat): P8 now also binds "All 4
    preservation controls detected", "Any preservation control is missed",
    the `rate_semantics` sentence and `automatic_release: false`. The header
    lists exactly what is bound. The named regressions are the `R3 md …`
    mutants in §10.
  - `tools/corpus_contract.py` is still v1.2. P1–P8 are a static contract
    check, not a running pilot gate. Pilot preflight does not work yet.
