# Tranche-1 budget selection (TASK-261006-1ix0a8)

Status: **selected under owner budget delegation (2026-10-06)**. This is not
signed live permission, no model call was made, and nothing is live-ready.
Machine-readable ledger: `tranche-1-budget-selection.json`. Frozen v1.2/v1.3,
core, taxonomy, evaluator and gates are unchanged.

## Calls (T1 only; T2 and T3 get no new allocation)

| Role | Model / effort | Unit | Fixed | Planned | $/MTok in/out |
| --- | --- | ---: | ---: | ---: | --- |
| author | claude-sonnet-5-5 / medium | 3 | 0 | 3 | 2 / 10 |
| fact_inventory | claude-sonnet-5-5 / low | 6 | 0 | 6 | 2 / 10 |
| preservation_auditor | claude-sonnet-5-5 / medium | 12 | 4 | 16 | 2 / 10 |
| oracle | claude-opus-5-5 / medium | 18 | 6 | 24 | 4 / 20 |
| editor | gpt-6-luna / medium | 12 | 0 | 12 | 0.10 / 0.50 |
| L1 | gemini-3.5-flash / no effort axis (thinking bound needs provider docs) | 6 | 0 | 6 | 1.50 / 9.00 |
| L2 | **blocked**: fourth-family access unknown/unverified | 6 | 0 | 6 | unknown |
| **Total** | | 63 | 10 | **73** | |

Cap 100 attempts including transport retries, so the reserve is 27.

## Tokens (per-role reservations, rev 2)

Each attempt reserves its role's input and billed output before it is sent.
Billed output counts every generated token once, reasoning included
(visible + reasoning allowance). Input is sized from the feasibility-pilot-v1.3
§7 T1 per-call high band. The 105k–471k prepared-input total uses a different
base and is not used here. Reasoning allowances are proposals. They are not
observed values and not provider guarantees.

| Role | Calls | Input/call (§7 high) | Visible + reasoning = output/call | Input | Output |
| --- | ---: | ---: | ---: | ---: | ---: |
| author | 3 | 2,500 (1,791) | 3,360 + 2,640 = 6,000 | 7,500 | 18,000 |
| fact_inventory | 6 | 3,000 (2,413) | 1,200 + 800 = 2,000 | 18,000 | 12,000 |
| preservation_auditor | 16 | 7,000 (6,219) | 1,600 + 1,400 = 3,000 | 112,000 | 48,000 |
| oracle | 24 | 3,500 (3,072) | 320 + 1,180 = 1,500 | 84,000 | 36,000 |
| editor | 12 | 4,000 (3,599) | 1,680 + 1,320 = 3,000 | 48,000 | 36,000 |
| L1 | 6 | 6,500 (5,899) | 600 + 1,400 = 2,000 | 39,000 | 12,000 |
| L2 | 6 | 6,500 (5,899) | 600 + 1,400 = 2,000 | 39,000 | 12,000 |
| **Planned 73** | | | | **347,500** | **174,000** |

The remaining pool is 152,500 input and 26,000 output. The 27-attempt reserve
is a cap, not a promise. Each retry reserves its role's full amount from the
pool, so 26,000 output covers about 8 auditor retries or 4 author retries. A
send happens only if its reservation fits the remaining token and USD pools.
An unused reservation is released only after its usage is confirmed. If usage
is unknown or lost, the whole reservation counts as consumed and further spend
stops. A prompt over its role's reservation stops the run before sending. A
truncated output counts as a failed attempt.

## Money (USD, pre-tax, standard tier, no cache, Batch or free-tier discounts)

- Known planned roles at their reservations: author 0.195 + fact 0.156 +
  auditor 0.704 + oracle 1.056 + editor 0.0228 + L1 0.1665 = **2.3003**.
- Remaining pool at the highest known rate (4/20): 0.61 + 0.52 = **1.13**.
  Known total without L2: **3.4303**.
- L2's planned calls cost ≤ **0.396** if its rate is at most 4/20. Under the
  same condition the whole envelope is 0.5M × 4 + 0.2M × 20 = **6.00** ≤ 10.
  This bound depends on L2's price and route, both unknown. It covers the
  experimental API only, not worker, subscription or human costs. The current
  executor does not enforce the $10 cap.

## Stops

The run stops at whichever comes first: 100 calls, 500k input tokens, 200k
output tokens, $10, or 2 hours of operator labor. It also stops on unknown
usage, because lost usage is never treated as zero. Human labor is unknown, and
no free human labor is assumed.

## Blockers (real, not budget decisions)

- L2: fourth-family access and price are unknown/unverified. The `qwen`
  CLI is not on the primary PATH and there is no key in the primary env, but
  that does not prove access is absent. No new subscription is taken out.
- Credentials and billing route are unverified. A CLI quota is not an API price.
- There is no human labeller intake or roster.
- The trusted live anchor and transport are missing.
- The owner's exact live authorization is missing.
- Model-consensus labels are only a recommended triage aid for human audit.
  They show agreement, not accuracy. They need the owner's audit-only
  acknowledgment and do not waive four-family independence.
- The ledger's separate reasoning metric needs a future scoped normalization.

Negative examples that must **not** be declared live-ready: unknown L2 price,
unknown usage, truncated output, double-counted reasoning, no human roster.

Regression check (task outcome, not repo code):
`python3 -I budget_check.py tranche-1-budget-selection.json`. It passes this
ledger and rejects the rev 1 uniform 5,000/2,000 ceilings, a narrowed auditor
input, an invented L2 price, `live_ready: true`, omitted or double-counted
reasoning, guaranteed retries, and L2 access reported as absent.
