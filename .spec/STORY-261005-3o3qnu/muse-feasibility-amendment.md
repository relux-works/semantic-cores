# Muse L2 binding and soft-accounting amendment (pilot v1.3, tranche 1)

- **Task:** `TASK-261006-2wt5ug` (Story `STORY-261005-3o3qnu`), 2026-10-06.
- **Kind:** additive amendment. It changes nothing in pilot v1.3, the
  tranche-1 budget selection, CORE, the taxonomy, the evaluator, or the gates.
  The JSON mirror is `muse-feasibility-amendment.json`.
- **State:** pending independent review. No governed outputs exist yet. This
  file does not release any call.

## 1. Provenance

- Owner, 2026-10-06: "если с полпыра мьюз не получится подрядить, тогда
  упрощем"; later "ну давай попробуем поюзать его" and "без жесткого учета".
- These quotes record scope approval. They are not a signed live release.
  The general conditional T1 consent and the delegated budget choices still
  apply.
- Transport evidence: `TASK-261006-159h60` smoke, review verdict rev1
  ACCEPTED (scoped transport only). It ran once with zero retries, exit 0, and
  produced an exact JSON reply. It is not semantic data.

## 2. L2 binding (replaces `blocked` for L2 only)

| Field | Value |
| --- | --- |
| Provider | Meta / Muse |
| Model | `muse-spark-1.3` (not a board spawn name; never `contributor`) |
| Effort | low |
| Transport | existing `rwh run --provider muse`, binary 1.4.3 as smoke-accepted |
| Per role turn | `--max-model-steps 6 --timeout 2m --backend seatbelt --bash-network=false` |
| Credential | reference `works.relux.rwh.muse-login` only; no secret is read or stored |
| Output | a dedicated T1 output root, separate from the smoke root |
| Price | subscription; the quota is unknown and separate from the USD10 fee cap |

Vendor or family diversity does not prove independent human truth. The
amendment adds no new platform and no new calls. Board runtime ceilings are
unchanged.

## 3. Units of accounting (kept separate)

| Unit | T1 L2 value | Status |
| --- | --- | --- |
| Planned role requests (turns) | 6 | planned, unchanged |
| Visible observed model calls | none yet | recorded if rwh exposes them; never invented |
| Bounded model steps | ≤ 6 × 6 = 36 | bound for this transport only |
| Hidden provider retries | unknown | not logged by Muse |

Plan and caps are kept as written: 3 → 6 → 12 new twin pairs, 21 role
requests per pair plus fixed controls and repeats, planned 73 / 126 / 252
requests, historical caps 100 / 138 / 262. The caps are not recast as role
turns. Because one Muse turn can involve several steps or hidden retries, the
historical call cap cannot be certified for Muse. That gap is listed as
unresolved readiness (R5). It does not permit exceeding the cap.

Forbidden: semantic re-asks, favorable rerolls, replacement samples, a T2 or
T3 release, and sample changes.

## 4. Owner soft-accounting exception (Muse only)

- Muse output and reasoning telemetry is a conservative **lower bound**.
  Muse has no max-output cap. Unlogged retries and quota use are unknown.
- The 500k input / 200k billed-output budget is **not** advertised as a hard
  limit for Muse. For this exception, those thresholds become monitored stop
  thresholds. Any overshoot and any unknown usage are recorded.
- Stop on a visible threshold breach or on a transport failure. Retries are
  never unbounded. Missing telemetry is recorded as unknown, not zero.
- Other providers keep their existing policy. The USD10 extra-metered-fee
  stop and the 2-operator-hour stop are retained.

## 5. Unresolved readiness (not cleared by the smoke or this file)

- **R1.** Human audit/intake, or an explicit owner decision for model
  consensus. Model consensus measures agreement, not accuracy. No human
  roster, labels, or signature are fabricated.
- **R2.** Calibration of valid oracle and preservation evidence.
- **R3.** A real executor and role routes. The first consumer is the existing
  corpus task `3avqf4` with a minimal existing-tool executor.
- **R4.** Exact ledger continuity.
- **R5.** Reconciling Muse steps and hidden retries with the historical call
  cap.

The pilot never qualifies the core. A future held-out run needs a separate
reviewed contract. Independent review of this amendment is required before
any governed call.

## 6. Evidence

SHA-256 digests of the inputs:

- `feasibility-pilot-v1.3.md` `c7a4b4b4…2e6e`
- `feasibility-pilot-v1.3.json` `37c14f4e…43f9`
- `tranche-1-budget-selection.md` `e56a2a63…2ee4`
- `tranche-1-budget-selection.json` `0a78e075…bab87`
- `TASK-261006-159h60_smoke-evidence.md` `6cb3eced…2e2`
- `TASK-261006-159h60_review-verdict-rev1.md` `ec48e8a0…0e3`

The smoke's usage was 29,603 input and 746 output + 488 reasoning tokens.
These are lower-bound figures.
