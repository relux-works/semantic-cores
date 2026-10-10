# T1 operative amendment: model-only agreement and soft Muse accounting

Task TASK-261007-2vuja3, 2026-10-07. Additive to feasibility-pilot-v1.3,
tranche-1-budget-selection and muse-feasibility-amendment; none of them is
edited. CORE, taxonomy, evaluator and gates are unchanged. State: pending
independent review (rework rev2). No governed call has been made.

## Owner provenance

On 2026-10-07 the owner answered the model-only recommendation with
"ды херачь уже автономно и доделывай кор, сколько можно уже)". This is
recorded as provenance (file path and sha256 frozen in the T1 manifest), not
as a signature. It does not authorize T2/T3, confirmatory qualification,
favorable rerolls, new subscriptions or further core refinement.

## Label meaning

Every T1 label (Gemini L1, Muse L2, oracle) measures model agreement. It is
never human-reference accuracy and the T1 root is ineligible for core
qualification. The manifest and every validated slot entry carry this claim.

## Executable units

| Unit | Meaning | Bound |
| --- | --- | --- |
| planned role request | one of the 73 frozen slots | 73 |
| attempt | one reservation + one native process start | 100 (historical cap, not relabeled) |
| native-visible call | one process the executor started | counted |
| Muse model step | rwh `--max-model-steps 6` per request | 6 x 6 L2 requests = 36 |
| hidden provider retry | retries inside a CLI/provider | unknown, never certified |

## Accounting

- Reservation before dispatch: per-role reservation from the selection is
  appended to the ledger before the native process starts; a reservation
  that does not fit the 500k input / 200k billed output (reasoning
  included) pools refuses. Prepared input is estimated as UTF-8 bytes / 3
  (heuristic, not a tokenizer count); above the role input reservation the
  run stops without sending.
- Known usage releases the reservation and charges the observed usage.
- Non-Muse unknown usage (timeout, crash, unparseable report) and an open
  reservation found on resume consume the whole reservation and stop spend.
  A stopped ledger refuses later runs; a used output root cannot be
  re-frozen; missing/corrupt ledgers refuse.
- Muse (owner soft exception): telemetry is a lower bound; missing telemetry
  is recorded unknown, not zero; the reservation stays charged unless the
  lower bound exceeds it. Muse transport failure stops after the single
  spec retry.
- USD: subscription routes; the executor observes no invoice USD and does
  not claim to enforce the USD10 fee cap (Claude list-price figures are
  telemetry only). The 2 operator-hour stop is enforced from session
  wall time.
- Ledger safety is practical (hash chain, fsync, exclusive lock file), not
  cryptographically trusted external accounting.

## Preservation audit and controls (rev2)

All 16 preservation slots are dispatched like every other slot (reserve,
native call, persisted response, validation). The prompt and validator are
the frozen evaluator 2.3 `build_counterpart_audit_prompt` and
`validate_counterpart_audit`, unchanged, over a trap-free pilot frame. The
frame has no seeded traps, so its trap-count and source-admission checks are
vacuous by construction. The audit checks are not vacuous: run, source and
output hashes, exact quotes, inventory identity and fact coverage all apply.

- Unit audit `out-<edit>`: the source is the twin text that was edited, the
  output is the persisted editor text, and the inventory is that twin's
  validated fact inventory. If any of these is missing, the slot is
  `dependency_failed` (no reservation, no call). It is not rerolled.
- Control `control-<lang>-<n>`: a hand-built damaged copy of the first
  `<lang>` pilot source that has a validated inventory. `-1` deletes the first
  quote that occurs once. `-2` adds 1 to the first numeric token of the first
  quote that has one. The damage, the source cell and the damaged fact IDs are
  persisted before dispatch. Outcome: `detected` (a damaged fact is
  lost/unresolved or bound as a contradiction), `missed` (a bound audit calls
  it preserved; detector failure), `invalid` (unbound audit) or `unbuildable`
  (no admissible inventory).
- The gate passes only at 4/4 detected. It is reported apart from label
  agreement and core effect.

## Allocation revision (rev2, delegated cost choice)

The pools are unchanged: 500k input, 200k billed output including reasoning,
100 attempts, USD10 extra fees, 2 operator hours. The selection file and its
history are unedited. Per-request reservations are frozen per slot and
language in the manifest. Sizes come from the bytes/3 estimate of in-contract
maximum texts (250 EN words or 600 RU words). The estimate is a heuristic,
not a tokenizer count.

| Role | EN in / out | RU in / out | T1 slots EN+RU | Input sum | Output sum |
| --- | ---: | ---: | ---: | ---: | ---: |
| author | 2500 / 6000 | same | 3 | 7,500 | 18,000 |
| fact_inventory | 3000 / 2000 | 4000 / 2000 | 4+2 | 20,000 | 12,000 |
| oracle (src, out, repeat) | 3500 / 1500 | 4000 / 1500 | 16+8 | 88,000 | 36,000 |
| editor (orchestrator: 7000) | 7000 / 3000 | same | 8+4 | 84,000 | 36,000 |
| L1 Gemini | 6500 / 2000 | same | 4+2 | 39,000 | 12,000 |
| L2 Muse (soft) | 6500 / 2000 | same | 4+2 | 39,000 | 12,000 |
| preservation_auditor | 7000 / 3000 | 18000 / 6000 | 10+6 | 178,000 | 66,000 |
| **Total (73 slots, no retry)** | | | 73 | **455,500** | **192,000** |

Freeze refuses a plan above either pool (`planned_reservation_over_pool`).
The rev1 estimate gap: for a 600-word RU text, the core-on editor prompt
estimates about 5.9k, which exceeds the old 4.0k reservation. The RU fact
inventory (about 3.6k) and RU oracle (about 3.7k) prompts also exceed their
selected figures. The RU audit estimates about 17.5k, assuming an inventory
of roughly twice the source bytes.

## Native route check (offline, no model call)

- `rwh` on PATH (`~/.local/bin/rwh`, `dev+bb765a2c3dff`) has no `run`
  subcommand. The accepted smoke used `~/.local/share/rwh/bin/rwh`. The
  executor binds that binary, and at freeze and run it checks offline that
  `run --help` lists every frozen flag. Otherwise it refuses with
  `transport_route_unsupported`.
- claude 2.1.292 help lists `--effort`, `--tools`, `--no-session-persistence`,
  `--strict-mcp-config` and `--output-format`. codex help lists `--sandbox`,
  `--skip-git-repo-check`, `--ephemeral`, `--json` and `-o`. gemini help lists
  `-m`, `-p`, `-o json` and `--approval-mode plan`. Response framing was not
  re-observed. Parsers follow the accepted evidence field names.
- No per-call output cap is passed to any CLI. Output overruns are charged as
  observed, and the next reservation refuses on a pool breach. A single call
  can therefore overshoot by at most its own overrun.

## Stated stop boundary (rev2)

Hidden native overhead is not part of the prompt-sized reservations. The
accepted Muse smoke used 29,603 input tokens for a trivial bundle, so the
harness overhead is about 23k or more per turn. Under the owner's soft
exception it is charged as a lower bound, and a pool breach stops the run.
Claude/Codex/Gemini CLI system-prompt overhead is unknown offline. The run
therefore never overspends beyond one call, but it can stop before the 73rd
slot. A stopped T1 counts as incomplete and is never extended by a reset. If
it stops, the narrow decision is to raise the input pool for this T1 (a new
budget figure) or accept the incomplete T1. This executor makes neither
choice.
