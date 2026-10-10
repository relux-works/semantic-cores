# Validation pilot T1 — C2 bounded outcome

Date: 2026-10-10  
Task: `TASK-261010-38ju8j`  
Story: `STORY-261005-3o3qnu`

## Disposition

**C2 is a bounded, non-qualifying outcome.** This record covers the single
owner-approved C2 continuation and its accepted fixed-executor recheck. It is
not a semantic-core qualification report.

Two facts must remain separate:

1. **Historical accounting:** the historical C2 executor recorded a known
   result that took cumulative input above the hard cap and returned success.
   That execution crossed the cap, is not cap-compliant, and cannot qualify
   the experiment. The historical bytes are retained as evidence; this report
   does not retroactively validate C2.
2. **Fixed-executor refusal:** at the accepted signed Story checkpoint, the
   public C2 entry with `--max-dispatch 0` exited `1` before dispatch with:

   ```text
   REFUSE c2_cumulative_pool_exhausted: input_tokens: 579178 > 500000
   ```

   The C2 manifest and ledger remained byte-identical, and the recheck added
   zero provider calls. This demonstrates refusal of the already over-cap
   state on re-entry; it does not repair or retroactively validate the
   historical execution.

## Accepted identity and evidence

The accepted source identity is signed Story checkpoint
`631d119bc5319b386d75354473ef82ee7f36bd2f`. The accepted independent review
is `TASK-261009-3frjc4_review-verdict-c2-final-r2.md` from
`RUN-261010-1f0743`, with `findings: []`.

The C2 evidence identities are:

| Artifact | SHA-256 / identity |
| --- | --- |
| C2 manifest | `795da5e3293ce27888023c18bce81ee9070e8d2bdc9fa82c86a1e70ab1627e9d` |
| Separate C2 decision record | `55a97c05720a29f79ac4cee20962ce233deaff1cc3c2f17229eec05cce17f191` |
| Reviewed C2 amendment binding | `16752b211b3075ada445da1a7948c159b7a8e6ce4689ea264452352122cbd0f1` |
| C2 ledger | `81f40cd1f67c26fcaf78a7e3e9844d3421828e23542bd9fbeb329bc420df62d5` (97 lines) |

These identities refer to accepted task-board evidence resources. Private
runtime paths, credentials, and raw provider logs are intentionally not
reproduced here.

## Accepted accounting

The C2 ledger carries the previous totals exactly once. The historical
cumulative accounting is:

| Measure | Carried | C2 local | Cumulative | Hard cap | Disposition |
| --- | ---: | ---: | ---: | ---: | --- |
| Attempts / native-visible calls | 3 / 3 | 23 / 23 | **26 / 26** | 100 attempts | Within attempt cap |
| Input tokens | 43117 | 536061 | **579178** | **500000** | Exceeded by 79178; stop |
| Billed output tokens, including reasoning | 7082 | 134754 | **141836** | 200000 | Within output cap |
| Operator seconds | 613 | 1014 | **1627** | 7200 | Within time cap |

The fixed-executor recheck preserved the same `26` attempts, `579178` input
tokens, `141836` billed output tokens, `1627` operator seconds, and `26`
native-visible calls. It did not append a ledger line, create a lock, or make
a provider call.

Muse accounting remains a lower bound: two Muse requests are recorded, hidden
retries remain `unknown`, and subscription USD was **not observed**. It is not
reported as zero.

## Frozen capability boundary

The editor and `labeller_L1` routes used `gpt-6-luna/max`. All other frozen
roles were unchanged. Behavior below `gpt-6-luna/max` is out of scope for this
record and is not evidence of an engine or semantic-core defect.

## Stages not run

No C3, T2/T3, reroll, replacement, fallback, core refinement, fixed-corpus
qualification, oracle calibration, incremental-effect measurement, or
held-out transfer followed this bounded stop. The fixed controls were not
completed after the cap boundary.

## Claims boundary

This report claims only the historical over-cap accounting and the corrected
public-entry refusal described above. No corpus, oracle, incremental-effect,
held-out-transfer, better/not-worse, or semantic-core qualification conclusion
follows. It also makes no claim about human-reference accuracy, model quality,
or behavior below the owner-set capability threshold.

## Accepted validation evidence

- The corrected public C2 entry refused before dispatch with exit `1` and the
  exact `c2_cumulative_pool_exhausted` message.
- The independent reviewer ran five targeted public-entry boundary/regression
  tests with isolated fake transports: `5/5`, exit `0`.
- The accepted source evidence records the continuation suite as `47` tests,
  exit `0`, and `python3 -m compileall -q tools tests` as exit `0`.
- The independent review found no additional blocking mechanism and accepted
  the exact evidence tree with `findings: []`.

The recheck was offline with respect to providers. Its zero-call result is a
state-preservation/refusal observation, not a model-quality measurement.

