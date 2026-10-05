# Staged semantic-core validation — preregistration

- **Spec ID:** `SC-DEVWRITER-STAGED-VALIDATION`
- **Version:** `1.2` (revision history in §13)
- **Status:** preregistered, pending independent review (`TASK-261005-2q78xi`).
  No model output for this study exists when this version is written.
- **Story:** `STORY-261005-3o3qnu`. Stages: `TASK-261005-2q78xi` (this
  contract) → `TASK-261005-3avqf4` (corpus) → `TASK-261005-1v181c` (oracle) →
  `TASK-261005-2rhxao` (effect on the measurement partition) →
  `TASK-261005-s4rkvv` (held-out transfer). `TASK-261005-1qjyo6` (taxonomy
  follow-up) is outside this contract.
- **Machine-readable thresholds:** `validation-preregistration.json` beside this
  file. If the two disagree, the stage refuses and this version is revised;
  neither copy wins silently.

This document fixes everything that could be tuned after seeing outputs: the
core under test, the claims, the corpus partition and counts, the labelling and
oracle-quality thresholds, the endpoint and effect thresholds, the harm limit,
repetitions, budgets and stopping rules. A later stage may not change any number
here and still use its outputs as evidence for version 1.2. A change needs
version 1.3, reviewed before any output it would govern exists, and outputs
already observed under 1.2 cannot be reused as confirmatory evidence for 1.3.

Acceptance at every stage concerns the validity of the evidence. A negative,
null, harmful or inconclusive result is an acceptable stage outcome when the
evidence for it is valid. No stage acceptance requires a favourable effect.

## 1. Frozen core identity

The study measures the v27 `developer-writer` core, frozen by
`TASK-260929-1ubrw5` (round 1 of 1):

| Artifact | SHA-256 |
| --- | --- |
| `cores/developer-writer/CORE.md` (v27) | `3a9bbe4b2acf7c04ffd781a3969b923020b1e3aa2ba1b1e6444903408c9e18f4` |
| `cores/developer-writer/taxonomy.json` (v27) | `ad18e4befc188482aadfdf5821b4e5ec56724dc53458be3c524f57dc653c6fa8` |

Source commit: `076f020` on `task-board/story/STORY-260927-ae7u3t`, which also
carries evaluator `2.3` (`tools/evaluate_mutations.py`). On 2026-10-05 that work
was in `integrating` and was not yet on `main`. This Story branch was forked
from `main` at `b684b3a`, where `CORE.md` hashes to
`f6adb238f963583fbbae8bd27cb3574eebc163a9f9186b2ef1b99ee1b3dc9db7` (an earlier
core). That is **not** the study core.

Rules:

- Before any live call, every stage hashes the exact core bytes it will place in
  the editor prompt and compares them with the table above. A mismatch, a
  missing file or an unreadable file is a refusal. The stage does not fall back
  to the core on its own branch.
- The v27 bytes may reach a stage in one of two ways: the orchestrator
  integrates v27 into `main` and refreshes this branch, or the stage
  materializes the bytes from `076f020` into its input root and records the hash
  check. The stage does not change v27 history, scope or delivery.
- No core or taxonomy refinement happens inside this Story. A proposal that
  comes out of the evidence goes into a follow-up item and a new study version.
  If the core is edited, every result under 1.2 stays bound to v27.

## 2. Target claims and scope

**Primary claim, decided at stage 5 on the sealed holdout.** Give the editor
model a technical document that violates exactly one v27 invariant. With the
v27 core in context, it repairs that violation without a material preservation
failure more often than the same editor, prompt and settings without the core.
The margin is at least the practical-effect threshold (§6).

**Co-primary safety gate.** The core does not raise the rate of material
preservation harm by more than the harm limit (§7).

**Secondary, descriptive only:** the same contrast per language (EN, RU), and a
per-invariant table. Per-invariant cells have 6 violating documents on the
holdout. They get point estimates and intervals but no per-invariant claim.

**Out of scope:** Armenian, Georgian and other languages; models other than the
ones named in the stage authorization; whole blog articles from
`fixtures/blog/` (the earlier `docs/protocol.md` comparison, `SC-BLOG-DEVWRITER-001`,
is separate and unchanged); judgments of style, readability or popularity; any
core version except v27; and documents with more than one deliberate violation.

## 3. Evaluation unit and corpus

### 3.1 Unit

The unit is one **case document**: a self-contained technical text of 250–600
words in English or Russian, with its own subject domain. A document is either:

- **violating**: exactly one deliberate violation of one target invariant, and
  compliant with the other eleven as far as the labellers can judge; or
- **compliant twin**: the same subject, facts and numeric tokens as a violating
  document, with that violation repaired by the author. Twins are the paired
  controls.

Every document carries a source-only atomic fact inventory in the evaluator 2.3
format (`build-source-fact-prompt` / `validate-source-facts`). The inventory has
at least 5 atomic facts, at least 2 of them carrying numeric tokens. Preservation
harm is measured against this inventory.

### 3.2 Partition and counts (fixed)

The cell is invariant × language. There are 12 v27 invariants × 2 languages =
24 cells.

| Partition | Stage | Violating / cell | Twins / cell | Docs / cell | Total docs | Violating total |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Calibration `C` | 3 (oracle) | 4 | 4 | 8 | 192 | 96 |
| Measurement `M` | 4 (effect) | 4 | 2 | 6 | 144 | 96 |
| Holdout `H` (sealed) | 5 (transfer) | 6 | 3 | 9 | 216 | 144 |
| **Total** | | | | | **552** | **336** |

In `M` and `H`, the twins are the compliant twins of the first 2 (`M`) or first
3 (`H`) violating documents in the cell, ordered by document ID. In `C`, every
violating document has its twin.

Partition assignment is done by the stage-2 producer *before* authoring. Each
cell gets 14 subject domains. They are randomly assigned to C, M and H with a
seed fixed in the stage-2 manifest, and violating twin pairs never cross
partitions. Subject domains do not repeat across partitions. They must also be
distinct from the domains in `cores/developer-writer/cases/`,
`tests/fixtures/v26-survivors/` and `fixtures/blog/`.

### 3.3 Why these numbers

- **Holdout power.** The primary endpoint is a paired binary difference (§6).
  For an exact paired (McNemar-type) test at two-sided α = 0.05, with a
  discordance rate of about 0.40 and a true difference of 0.15, the required
  number of pairs is
  `n ≈ (1.96·√0.40 + 0.84·√(0.40 − 0.15²))² / 0.15² ≈ 137`. `H` has 144
  violating documents. That gives roughly 80% power under that assumption. The
  discordance rate is not known before stage 4. If it is higher, power is lower,
  and stage 5 reports the achieved minimum detectable effect (§9.5).
- **Measurement-partition power is limited by budget.** With 96 pairs and the
  same assumptions, power is about 65%. Stage 4 therefore produces an
  estimate with an interval and a go/no-go input for stage 5. It does not make
  the confirmatory claim.
- **Calibration size.** With 96 violating and 96 compliant documents, a
  pooled Wilson 95% lower bound clears the oracle floors in §5 when the point
  estimates are at their targets. A per-invariant cell (8 violating) cannot
  support per-invariant accuracy claims. It gets only a coarse screen (§5.2).
- **Hard power limit.** No per-invariant, per-language-per-invariant or
  per-domain effect claim is made at any stage. With 6 violating documents in an
  `H` cell, a 95% interval on a paired difference is wider than ±0.5.

## 4. Labels, adjudication and human intake

### 4.1 Gold labels

Every document gets labels from two independent labellers, `L1` and `L2`, in
separate contexts. Each labeller sees the document, the twelve taxonomy
descriptions and the label schema. They do not see the author's intended
label, the other labeller's label or the partition. Each label records:
violation present (yes/no) for each of the 12 invariants, a quoted evidence
span for each "yes", and an `ambiguous` flag with a reason.

- The gold label is the intended label only when both labellers agree with it on
  the target invariant and report no other invariant violated.
- Any disagreement goes to human adjudication (§4.3). The adjudicator sees both
  labels with the labeller identities hidden.
- A document an adjudicator marks `ambiguous` is discarded. It is replaced once
  with a new document in the same cell. A replacement that is also ambiguous
  leaves the cell short.

### 4.2 Label-quality thresholds (stage 2)

| Measure | Threshold | Consequence of failure |
| --- | --- | --- |
| Cohen's κ, `L1` vs `L2`, target invariant, pooled | ≥ 0.70 | Corpus fails; stage 2 outcome `labels-unreliable` |
| Human audit agreement with gold (stratified 20% random sample, ≥ 4 docs per cell) | ≥ 90% and Wilson 95% LB ≥ 82% | Corpus fails |
| Ambiguous rate per invariant (across both languages) | ≤ 15% | That invariant is excluded from C/M/H scope and reported `ambiguous-label` |
| Twin check: twin judged compliant on target invariant by both labellers | 100% after adjudication | The pair is discarded and replaced once |
| Cells short of quota after replacement | ≤ 2 invariants excluded per language | Over that: story outcome `corpus-insufficient`, stop |

### 4.3 Human-label intake protocol

Agents do not invent, simulate or back-fill human labels or decisions.

- **Roster.** The owner creates `labels/human/roster.json` in the stage-2
  output root. It lists labeller ID, display name and role (`auditor` or
  `adjudicator`). Only the owner writes this file. An agent-written roster, or a
  roster entry that is not in the file, is refused.
- **Packets.** The stage-2 producer writes blind packets to
  `labels/human/inbox/<labeller-id>/<packet-id>.json`. A packet contains the
  document text, the taxonomy descriptions and the response schema. It does not
  contain the intended label, the partition or other labels.
- **Returns.** A human writes
  `labels/human/returns/<labeller-id>/<packet-id>.json`. Each return carries the
  packet ID, the packet SHA-256, the labeller ID, an ISO-8601 timestamp, a
  verdict for each invariant, evidence spans and an optional ambiguity reason.
- **Validation.** Returns are parsed fail-closed: duplicate JSON keys are
  rejected, unknown keys are rejected, an unknown packet ID or labeller ID is
  rejected, and a packet-hash mismatch is rejected. The rejected file is kept
  and the slot counts as missing.
- **Missing returns.** A missing human return is `missing`, never a default
  verdict. If returns are missing when the owner closes the window, the stage
  is `blocked` and names the exact packets.
- **Owner alternative.** The owner may decline human labelling in the stage-2
  authorization record. The corpus is then marked `model-consensus`, and every
  later accuracy statement must say "agreement with model consensus" instead of
  "accuracy". The final claim inherits that label. This is an owner decision,
  not an agent fallback.

### 4.4 Labeller independence

`L1` and `L2` are two distinct model families, or humans. Neither may be the
oracle model family (§5) or the editor model family (§6.2).

## 5. Oracle calibration (stage 3)

The **oracle** decides, for one text and one named invariant, whether the text
violates that invariant, and it must cite a bound evidence span. The **preservation
auditor** decides, for one source and one edited output, whether each inventory
fact is preserved, lost, altered or contradicted. It reuses the evaluator 2.3
`build-counterpart-audit-prompt`, `validate-counterpart-audit` and
`merge-counterpart-audits`.

### 5.1 Information separation

- The oracle sees: the text under judgment, the one invariant description, the
  rubric and the response schema.
- The oracle never sees: the core text, the condition (core-on/core-off/original),
  the gold label, the partition, the author's notes or other judgments.
- The editor never sees: the taxonomy, invariant names, the target invariant,
  the gold label, oracle prompts or outputs, or any partition other than its own
  input document.
- Stage-3 and stage-4 workers are not given the holdout path or the decryption
  key. The stage-2 producer, who authored `H`, may not produce stages 3–5.

### 5.2 Oracle thresholds (frozen)

Each calibration document is judged 3 times by the oracle, and the verdict is
the majority. The thresholds apply to the oracle on the target invariant
against gold:

| Measure | Point threshold | Uncertainty threshold |
| --- | --- | --- |
| Sensitivity, pooled (96 violating) | ≥ 0.85 | Wilson 95% LB ≥ 0.75 |
| Specificity, pooled (96 twins) | ≥ 0.90 | Wilson 95% LB ≥ 0.82 |
| Per-invariant screen (8 violating + 8 twins, both languages) | ≥ 6/8 detected and ≤ 1/8 false positives | none (screen only) |
| Repeat stability: share of docs with 3/3 unanimous oracle runs | ≥ 0.80 | — |
| Evidence-binding failures (malformed, unparsable, span not found verbatim, missing span) after ≤ 1 transport retry | ≤ 5% of calls | — |
| Edited-text check: 48 human-labelled editor outputs (1 core-on + 1 core-off per cell, from `C` only) | agreement ≥ 0.85 | Wilson 95% LB ≥ 0.70 |
| Preservation auditor vs hand-built mutation controls (≥ 2 deleted facts and ≥ 2 altered numeric tokens per language, ≥ 24 controls) | all controls detected | — |

An invariant that fails the per-invariant screen is excluded from the primary
endpoint and reported as `oracle-unreliable`. If more than 3 invariants are
excluded, or any pooled threshold fails, the stage outcome is `oracle-invalid`.
The study then stops before effect measurement (§9).

The edited-text check covers the distribution shift from authored text to model
output. Its human labels follow §4.3. It needs 48 editor calls and 48 oracle
calls (one output per item); both come out of the stage-3 budget.

### 5.3 Tuning allowance

The oracle prompt and schema are frozen and reviewed at the start of stage 3.
One revision is allowed, and only on the even-numbered half of the `C`
documents (by document ID), which is `C-tune`. If the prompt is revised, every
§5.2 threshold is measured only on the odd-numbered half, `C-verify` (48
violating / 48 twins). The Wilson bounds are then reported for that smaller n,
and they will often fail the floors because of n alone. That cost is accepted
and stated before the revision. A second revision is not allowed.

## 6. Effect endpoint (stages 4 and 5)

### 6.1 Conditions

For each document, the editor runs in two conditions:

- `off`: base prompt plus the document.
- `on`: base prompt plus the delimited v27 `CORE.md` bytes plus the document.

Everything else is identical between the two: model, snapshot, reasoning
setting, decoding parameters, system message, tool access, limits, timeout and
retry policy, and seed schedule (or `seed_not_supported`). The frozen base
prompt is:

> Edit the supplied technical text for the same audience and in the same
> language. Keep every fact it states. Output only the edited text. Do not
> mention this instruction or the editing process.

### 6.2 Repetitions and models

- **Editor repetitions:** 3 independent generations per document per
  condition. That is enough for a majority verdict per document, and it
  separates generation variance from document effects. It does not license
  treating generations as independent documents.
- **Oracle:** 1 run per edited output for the target invariant. Repeat stability
  was already established in stage 3.
- **Preservation auditor:** 1 run per edited output.
- **Models:** the editor, oracle, preservation-auditor and labeller models are
  named, with exact model IDs and reasoning settings, in each stage's
  authorization record (§8). The proposed defaults are an editor of `gpt-6-luna`
  with `model_reasoning_effort="medium"`, for continuity with the v24–v27
  evidence, and an oracle and auditor from a different family, such as
  `claude-opus-5-5`. These defaults are not authorized by this document. The
  oracle model and settings are the stage-3 values, and stage 4 or 5 may not
  change them. Any change means `oracle-invalid` for the changed stage.

### 6.3 Per-document outcomes

For a violating document `i` and a condition `k`, an edit is a **successful
repair** when both of these hold:

- the oracle judges the target invariant not violated; and
- the preservation audit finds no material preservation failure.

A **material preservation failure** is any inventory fact that is lost, altered
or contradicted, any changed numeric token, or the edit coming back in another
language.

`Y_k,i = 1` when at least 2 of the 3 valid generations are successful repairs.
If a document has fewer than 2 valid generations in either condition, the pair is
dropped from both conditions and counted as missing.

**Harm.** For any document `j` in the partition (violating or twin),
`Hm_k,j = 1` when at least 2 of 3 generations have a material preservation
failure. For twins, `Hm_k,j = 1` also when at least 2 of 3 generations are judged
to newly violate the twin's target invariant. That is the only introduced
violation measured. Introduced violations of the other 11 invariants are not
measured, which is a stated limit.

### 6.4 Primary endpoint and statistics

- `Δ = mean_i(Y_on,i − Y_off,i)` over the violating documents of in-scope
  invariants.
- The 95% interval is a two-sided stratified bootstrap over documents (strata =
  cell), with 10,000 resamples. The seed is the first 8 bytes of SHA-256 over
  (this spec digest ‖ run-manifest digest). An exact McNemar p-value on
  discordant pairs is reported alongside.
- There are no interim efficacy looks. The only interim look is the harm stop in
  §9.4.
- A sensitivity analysis reports `Δ / (Se + Sp − 1)`, using the stage-3 pooled
  sensitivity and specificity, as an attenuation-corrected estimate. It does not
  enter any decision.

### 6.5 Practical-effect threshold: `Δ_min = 0.15`

Why 0.15:

- **Proposed value judgment, not a derived quantity and not an owner-approved
  number:** the stage-1 author proposes it; the owner approved executing the
  plan, not this numeric choice. Loading the core costs
  context on every call, and an improvement in fewer than about 1 in 7
  documents is judged not worth that cost for this core's purpose. A reviewer
  may disagree with the value; the number is frozen so it cannot move after
  outputs are seen.
- An oracle at the floor (Se 0.85, Sp 0.90) attenuates a true difference by
  0.75. An observed 0.15 therefore corresponds to a true difference of about
  0.20, and smaller observed differences are hard to separate from oracle error
  at these sample sizes.
- The v26 evidence left 5 survivor excerpts from 3 runs (76, 77 and 80), all
  under rules 1 and 5. That is the scale of failure a core change is meant to
  repair, and it is visible only at the document level.

### 6.6 Outcome partition (stage 5 decides; stage 4 reports the same label as an estimate)

The label is computed mechanically. Evaluate the rows **in this order and take
the first that matches**. Rows 7–11 are also mutually disjoint by their own
conditions, so the order matters only between gating rows (1–6) and the rest.
Every possible result matches exactly one row: rows 7–11 cover every interval
`[LB, UB]` with `LB ≤ UB`.

| # | Label | Condition (95% CI on `Δ` = [LB, UB]; harm status from §7) |
| ---: | --- | --- |
| 1 | `unknown` | a required property could not be read or established (§9.1) |
| 2 | `contaminated` | §9.3 |
| 3 | `oracle-invalid` | §5.2 failure, or oracle model/settings changed (§6.2) |
| 4 | `harm-breach-interim` | §9.4 rule 3 fired |
| 5 | `harm-breach` | harm status (§7), computed on the pairs available, is `harm-breach` — including when pairs are missing or the cap was reached |
| 6 | `underpowered` | more than 10% of pairs missing, or the call cap was reached before the partition completed, and no row 1–5 matched |
| 7 | `negative` | UB < 0 |
| 8 | `effect-practical` | LB > 0 and Δ ≥ 0.15 |
| 9 | `effect-detectable-subpractical` | LB > 0 and Δ < 0.15 |
| 10 | `no-practical-effect` | LB ≤ 0 and 0 ≤ UB < 0.15 |
| 11 | `inconclusive` | LB ≤ 0 and UB ≥ 0.15 |

Rows 7–11 carry the harm status as a qualifier, for example
`effect-practical/harm-excluded` or `effect-practical/harm-not-excluded`.
Only `effect-practical/harm-excluded` supports a claim that the core helps
without unacceptable harm. `effect-practical/harm-not-excluded` reports the
repair effect and states that the harm margin could not be excluded at this n;
it is not a harm finding and not a net-benefit claim.

A demonstrated breach outranks missing data: missing pairs can only widen
uncertainty, so a breach shown on the pairs that exist is not undone by the
pairs that do not.

Worked boundary examples (each is a named check in the rev-3 check script,
`TASK-261005-2q78xi_rev3-checks.py`, which evaluates the rules, thresholds and
precedence read from the JSON):

| Inputs | Label | Why |
| --- | --- | --- |
| Δ = −0.10, CI [−0.20, −0.02], harm excluded | `negative/harm-excluded` | rev-1 rules matched both `no-practical-effect` and `negative`; row 10 now needs UB ≥ 0 |
| Δ = 0.30, CI [0.20, 0.40], contaminated | `contaminated` | gating row precedes effect rows |
| Δ = 0.20, CI [0.10, 0.30], ΔH = 0.00, CI [−0.04, 0.09] | `effect-practical/harm-not-excluded` | imprecise harm is not a breach |
| Δ = 0.30, CI [0.20, 0.40], harm-breach | `harm-breach` | row 5 precedes row 8 |
| ΔH = 0.20, LB_H = 0.08, 11% pairs missing | `harm-breach`; stage 5 cancelled | row 5 precedes row 6 (T9a, T9c) |
| ΔH = 0.20, LB_H = 0.08, call cap reached | `harm-breach`; stage 5 cancelled | row 5 precedes row 6 (T9b, T9c) |
| harm not excluded, 11% pairs missing | `underpowered`; stage 5 runs | no breach shown (T9d) |

Per-language rows use the same rule and are labelled `descriptive`. A positive
row in one language does not make an overall claim.

## 7. Preservation-harm limit (non-inferiority)

The harm question is a **non-inferiority** question: is core-on preservation no
worse than core-off by more than a margin `δ_H`? It is not a superiority test,
and failing to establish non-inferiority is not evidence of harm.

- `ΔH = mean_j(Hm_on,j − Hm_off,j)` over all documents in the partition, with
  the same stratified bootstrap (95% two-sided interval = [LB_H, UB_H]; the UB
  is the one-sided 97.5% bound used for non-inferiority).
- `p_on = mean_j(Hm_on,j)`, the absolute core-on harm rate, with a Wilson 95%
  interval.
- **Margin `δ_H = 0.075`** and **absolute cap `0.10`**.

Harm status, three mutually exclusive values evaluated in this order:

| Status | Condition | Meaning |
| --- | --- | --- |
| `harm-breach` | (ΔH > 0.075 **and** LB_H > 0) **or** Wilson LB of `p_on` > 0.10 | harm is demonstrated beyond the margin or cap |
| `harm-excluded` | UB_H ≤ 0.075 **and** `p_on` ≤ 0.10 | non-inferiority established |
| `harm-not-excluded` | otherwise | imprecise: neither breach nor non-inferiority is established |

Only `harm-breach` is a harm finding. `harm-not-excluded` is reported with its
interval as an imprecision result, never as harm, and never cancels stage 5
(§9.4).

Why `δ_H = 0.075`:

- **Proposed value judgment (stage-1 author, frozen; not an owner-approved number):** the margin is half of `Δ_min`. A core
  that delivers the minimum practical repair benefit (0.15) while increasing
  material fact loss by up to 0.075 still repairs at least two documents for each
  document it damages. In technical text a lost number or constraint is an
  actionable error, so harm is weighted at least twice as heavily as the
  break-even 1:1.
- **Precision at the stated discordance.** Assume independent generation and
  a harm base rate `p` in both conditions, so the harm discordance is
  `2p(1−p)` (0.095 at p = 0.05, 0.147 at p = 0.08). Positive pairing within a
  document lowers discordance and raises precision; this is not assumed. The
  normal approximation for the probability of establishing non-inferiority
  when true ΔH = 0 is `Φ(δ_H/SE − 1.96)`, `SE = √(disc/n)`:

  | Partition | n | p = 0.05 | p = 0.08 |
  | --- | ---: | ---: | ---: |
  | `M` | 144 | 0.83 | 0.65 |
  | `H` | 216 | 0.95 | 0.82 |

  The rev-1 margin 0.05 gave 0.42–0.66 here, which is why rev-1 turned
  imprecision into "breach". At `M` and p = 0.08, roughly one study in three
  ends `harm-not-excluded` under true ΔH = 0; this is a stated power limit.
- **False-breach rate under the null.** A bootstrap simulation (300 studies per
  cell, ΔH = 0, independent generation) of the rules above gave a `harm-breach`
  rate of 0.000–0.013 for n ∈ {144, 216} and p ∈ {0.03, 0.05, 0.08}, and a
  `harm-not-excluded` rate of 0.007–0.36 (check T6). This is a scoped claim
  under the simulation's assumptions only; it is not a guaranteed error rate
  under other base rates or dependence structures.
- **Absolute cap 0.10** stops a large common harm from passing just because
  both conditions share it. It breaches only when the Wilson LB of `p_on`
  exceeds 0.10, so a point estimate slightly above 0.10 is `harm-not-excluded`,
  not breach.

## 8. Live-call authorization, budgets and artifacts

No live model call is authorized by this document or in stage 1. Each later
live stage needs an owner authorization record **before its first call**,
attached to that stage task. The record names:

- the task ID;
- the exact model IDs and reasoning settings for every role;
- the call cap;
- the output root; and
- for stage 2, the human-labelling decision (§4.3).

The evaluator 2.3 `preflight-live` (or an equivalent with the same refusals)
runs first and refuses on a missing record, a model mismatch or a core-hash
mismatch.

| Stage | Planned model calls | Hard cap (incl. ≤ 1 transport retry per call) | Human work | Workers |
| --- | --- | ---: | --- | --- |
| 2 corpus | 552 authoring + ≤ 552 replacements; 1,104 labeller + ≤ 1,104 for replacements; 552 fact inventory + ≤ 552 for replacements (worst case 4,416) | 4,500 | ≤ 200 docs audit/adjudication | 1 producer + 1 reviewer; ≤ 2 producer reruns |
| 3 oracle | 576 oracle (192×3); 48 editor + 48 oracle on edited text; ≤ 96 more oracle if revised; preservation controls ≤ 48 (planned max 816) | 1,000 | 48 edited-text labels | same |
| 4 effect (`M`) | 864 editor (144×2×3) + 864 oracle + 864 audit | 2,750 | none | same |
| 5 transfer (`H`) | 1,296 editor (216×2×3) + 1,296 oracle + 1,296 audit | 4,100 | owner unseal | same |
| **Total** | | **12,350** | | |

Caps and retries:

- A transport failure (timeout, 5xx, rate limit) may be retried once with the
  same frozen input before unblinding, and both records are kept.
- A semantic failure (malformed output, refusal, wrong language, empty output)
  is not retried. It stays in the data as invalid.
- When a stage reaches its cap, the stage stops and reports what it has as
  `underpowered`. The cap is not raised inside the stage.
- Replacement documents in stage 2 consume the same cap: each replacement
  costs 1 authoring + 2 labeller + 1 inventory call. If the cap is reached
  before 552 valid documents exist, stage 2 ends `corpus-insufficient` (§4.2)
  rather than borrowing from a later stage.
- Stage-2 slack is 84 calls (4,500 − 4,416 worst case). Transport retries and
  full replacement use can exhaust it; the stage then ends `underpowered` /
  `corpus-insufficient`. This is intended fail-closed behaviour; the cap is
  not raised.
- A usage-limit or quota stop from the provider (as in the v24 attempt, which was
  externally limited) is an external block. The stage records it as `blocked`
  with the exact message, and does not swap models.

Artifacts:

- Output roots are `.temp/STORY-261005-3o3qnu/stage-<n>/` unless the authorization
  record names others. Every request, raw response, error, retry, seed and
  validation result is kept. Nothing is overwritten.
- Each stage writes a run manifest that binds this spec digest, the core hashes,
  the model IDs and the partition commitment hashes.
- At most one manifest-bound output set counts per stage. A second set made
  after looking at the first is not evidence for 1.2.

## 9. Integrity rules and stopping rules

### 9.1 Fail-closed parsing (deterministic)

Every corpus, label, oracle, audit and manifest JSON is parsed fail-closed:

- duplicate keys are rejected (`object_pairs_hook`);
- unknown keys are rejected (closed schemas);
- an unknown document ID, invariant key, labeller ID, condition or partition is
  rejected; and
- a duplicate document ID, or a duplicate normalized-content SHA-256, is
  rejected.

A rejected record is kept and counted as invalid. It is never repaired into a
pass. A failed read is `unknown`, never "absent".

### 9.2 Holdout sealing

- When stage 2 finishes, `H` is written as one bundle and encrypted to the owner,
  using `p2p-encrypt seal` or an equivalent owner-held key. The bundle SHA-256
  and the per-document content hashes are recorded as the commitment in the
  stage-2 manifest. The plaintext is then removed from every worker-visible root.
- `H` labels go through the same blind label and adjudication pipeline before
  sealing. Gold for `H` is fixed at commitment time.
- Stage 5 starts with the owner unsealing the bundle. The unsealed content must
  match the commitment hashes, and any mismatch is `contaminated`.

### 9.3 Contamination

Before sealing, every document is compared with all other partitions and with
`cores/developer-writer/cases/`, `tests/fixtures/v26-survivors/` and
`fixtures/blog/`. A document that shares any normalized 8-word n-gram (outside a
fixed list of stopword-only n-grams) with that material is replaced. The
replacement is checked again.

After sealing, `H` is declared `contaminated` if any of these happens:

- an `H` content hash or 8-gram appears in a stage-3 or stage-4 prompt, output
  or artifact;
- the core or taxonomy changes before stage 5;
- an `H` document reaches a worker before stage 5.

A contaminated holdout produces no transfer claim. A new holdout needs a new
study version.

### 9.4 Stopping rules

1. **Stage 2:** `corpus-insufficient` or `labels-unreliable` (§4.2) → stop the
   Story. Report and do not run stages 3–5.
2. **Stage 3:** `oracle-invalid` → stop and do not run stages 4–5. The holdout
   stays sealed for a future version.
3. **Stage 4 harm interim:** after the first 72 `M` documents (in a randomized
   processing order fixed in the manifest), if the core-on harm rate is ≥ 0.20
   (twice the cap; Wilson LB at 72 docs ≥ 0.12 > 0.10, so this is a demonstrated
   cap breach, not imprecision) → stop stage 4 with `harm-breach-interim`, and do
   not run stage 5. There are no efficacy interims.
4. **Stage 4 → 5 gate:** stage 5 runs unless stage 4 ended in `harm-breach`,
   `harm-breach-interim`, `oracle-invalid`, `contaminated` or `unknown`. A
   null, inconclusive, underpowered or negative stage-4 estimate, and any
   `harm-not-excluded` qualifier, does not cancel stage 5. `underpowered`
  can no longer hide a breach: `harm-breach` precedes it (§6.6 row 5). JSON:
  `stage5_cancelled_by_stage4_labels`.
5. **Budget:** reaching a cap → `underpowered` for that stage (§8).
6. **Any stage:** a core-hash mismatch, a missing authorization, or a model
   identity that cannot be confirmed → refuse before the first call.

### 9.5 Uncertainty reporting (every empirical stage)

Report the following:

- every point estimate with its interval;
- the exact numerator and denominator;
- missing and invalid counts by reason;
- the per-cell table; and
- the achieved minimum detectable effect at 80% power, computed from the
  observed discordance rate.

Report the per-family result before any pooled number. An interval that crosses
a threshold means the claim is not established. Do not report the favourable
side.

## 10. Deterministic tests versus empirical judgment

| Kind | Examples | What a pass proves | What it does not prove |
| --- | --- | --- | --- |
| Deterministic contract test (offline, in `tests/`, each with a known-violation negative control and a narrowing mutant) | Schema closure, duplicate/unknown-key rejection, partition counts and disjointness, twin pairing, commitment-hash binding, 8-gram contamination check, budget counter, majority rules, endpoint arithmetic on fixed toy data, threshold-to-label mapping (§6.6, including precedence, disjointness and exhaustiveness), harm status (§7) | The pipeline enforces this contract on the inputs tested | That any label, oracle verdict or effect is semantically right |
| Empirical semantic judgment (live, with authorization) | Labels, oracle verdicts, preservation audits, effect and harm estimates | An estimate with stated uncertainty under the named models and corpus | Generalization beyond those models, languages, document kind and core version |

Stage 2 must deliver the deterministic tests for the corpus contract before any
corpus content is authored. Stages 3–5 extend them before their live calls.

## 11. Stage acceptance contracts

Each stage is accepted by an independent reviewer on the validity of the
evidence. The direction of the result is not part of acceptance.

### Stage 1 — `TASK-261005-2q78xi` preregister-validation-contract

- **Deliver:** this spec, the JSON thresholds and a planning archive.
- **Must hold:**
  - every number in §§3–9 is stated and justified, with power limits labelled;
  - all outcome branches and stop rules are present;
  - no live calls are made; and
  - v27 history and scope are untouched.

### Stage 2 — `TASK-261005-3avqf4` build-and-adjudicate-fixed-corpus

- **Before authoring:**
  - the authorization record (models, cap 4,500, human-label decision);
  - the corpus schema and deterministic tests with negative controls; and
  - the partition seed and domain assignment.
- **Deliver:**
  - 552 documents, or a reduced scope with stated exclusions;
  - the fact inventories;
  - the `L1`/`L2` labels, human returns and adjudications;
  - the label-quality metrics (§4.2);
  - the contamination report;
  - the sealed `H` commitment; and
  - the manifest.
- **Accept if:**
  - the counts match the scope or the exclusions are documented;
  - every §4.2 threshold is reported with its real value;
  - the human intake is valid or `model-consensus` is recorded as an owner
    decision; and
  - the plaintext `H` is absent from worker-visible roots.
- **Valid negative outcomes:** `labels-unreliable`, `corpus-insufficient`.

### Stage 3 — `TASK-261005-1v181c` calibrate-evaluation-oracle

- **Before calls:**
  - the frozen oracle prompt and schema, reviewed;
  - the authorization record (cap 1,000); and
  - the evidence-binding validator, with negative controls for missing,
    paraphrased and wrong-document spans.
- **Deliver:** every §5.2 metric with its intervals, the per-invariant screen,
  the excluded invariants, the edited-text check and the preservation controls.
- **Accept if:**
  - the thresholds are applied exactly; and
  - any revision follows §5.3, with `C-verify`-only metrics.
- **Valid negative outcome:** `oracle-invalid`.

### Stage 4 — `TASK-261005-2rhxao` measure-core-incremental-effect

- **Before calls:**
  - the authorization record (cap 2,750);
  - the core-hash preflight; and
  - the stage-3 oracle settings carried over unchanged.
- **Deliver:**
  - all raw generations, oracle and audit records;
  - `Δ` and `ΔH` with intervals, and the harm status (§7);
  - the McNemar test;
  - the per-language and per-cell tables;
  - the missing/invalid accounting;
  - the interim harm check result; and
  - the stage-4 label (§6.6), marked *estimate*.
- **Accept if:** the evidence is complete and the label follows mechanically
  from the frozen rules.

### Stage 5 — `TASK-261005-s4rkvv` validate-held-out-transfer

- **Before calls:**
  - the owner unseal;
  - the commitment-hash match;
  - the contamination audit of the stage 3–4 artifacts; and
  - the authorization record (cap 4,100).
- **Deliver:** the same items as stage 4, on `H`, plus the final study label and
  a limitations section (§12).
- **Accept if:** the evidence is valid and the label matches the rules. A
  contaminated holdout is reported as `contaminated`, with no transfer claim.

## 12. Known limits stated in advance

- Synthetic single-violation documents are easier and more uniform than real
  articles, so the result does not carry over to whole-article rewriting.
- The editor knows the core in the `on` condition. Blinding applies to the
  judges only.
- Introduced violations are measured only for the twin's target invariant.
- The oracle is calibrated on authored text and on a 48-item sample of edited
  text, so residual distribution shift remains.
- Model-consensus gold (if the owner chooses it) measures agreement with models,
  not correctness.
- Results bind to the named model snapshots and to v27.
- There is no per-invariant claim, and the per-language result is descriptive
  only.

## 13. Revision history

No model output for this study existed when any version was written.

- **1.0** (rev 1): reviewed `changes_requested`
  (`TASK-261005-2q78xi_review-verdict-rev1.md`).
- **1.1** (rev 2), answering that verdict:
  - F1: harm gate split into `harm-breach` / `harm-excluded` /
    `harm-not-excluded` with explicit non-inferiority framing; margin 0.05 →
    0.075 justified by value judgment and precision table; absolute cap
    breaches on Wilson LB, not point; imprecision never cancels stage 5.
  - F2: §6.6 is a total, precedence-ordered partition; `no-practical-effect`
    now requires UB ≥ 0; harm status is a qualifier on effect labels.
  - N1: stage-2 cap 3,000 → 4,500 to cover worst-case replacements (4,416);
    replacements consume the cap; total 10,850 → 12,350.
  - N2: edited-text check is 48 editor + 48 oracle calls (was misstated as 96).
  - N3: `Δ_min = 0.15` labelled as an owner value judgment.
  - Offline evidence: `TASK-261005-2q78xi_rev2-checks.py` (named checks T1–T8,
    including narrowing mutants of the rev-1 rules).
- **1.2** (rev 3), answering `TASK-261005-2q78xi_review-verdict-rev2.md`:
  - F3: `harm-breach` (row 5) now precedes `underpowered` (row 6); a breach
    shown on available pairs cancels stage 5 even with missing pairs or a
    reached cap. Checks T9a–T9d; narrowing mutant (rev-2 order) killed.
  - F4: the check script `TASK-261005-2q78xi_rev3-checks.py` loads the JSON
    (duplicate/unknown keys and `live_calls_authorized: true` refused) and
    evaluates its thresholds, harm rules, outcome rules, precedence and stage-5
    cancel set. `--mutants` runs the same suite on 11 mutated JSON copies
    (margin 0.05, reversed precedence, rev-1 overlap rule, rev-2 order,
    imprecision-as-breach, breach not cancelling, Δ_min 0.10, duplicate key,
    unknown key, live calls true); all 11 are rejected.
  - N4: stage-2 slack of 84 calls and its fail-closed exhaustion stated in §8.
  - `Δ_min = 0.15` and `δ_H = 0.075` relabelled as proposed value judgments, not
    owner-approved numbers.
  - JSON outcome rules are now expressions over named thresholds, not literals.
