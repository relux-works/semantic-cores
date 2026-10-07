# Validation pilot T1 — C1 continuation execution report

Date: 2026-10-07  
Task: `TASK-261007-1lt5x0`  
Story: `STORY-261005-3o3qnu`

## Disposition

**INCOMPLETE — permanent fail-closed stop after one new native start.** The
continuation retained the parent author bytes and charges, made exactly one
transport-repaired Gemini attempt, received no model response, and stopped on
unknown usage. No efficacy, accuracy, agreement, qualification, or semantic
core claim is made. The C1 output is pilot-ineligible for core qualification.

The authorized child root is immutable at this stop. No semantic reroll,
automatic C2, budget reset, subscription change, or new account/API-fee route
was used.

## Authority and pre-call freeze

The actual C1 release is the board precondition resource
`TASK-261007-1lt5x0_owner-c1-release-20261007.md` (SHA-256
`66a90cf59fc3ba5caec439fbd669eea2184441149c4610f276e037070aa70c01`). It
records the owner's actual replies and the Orchestrator's delegated choice; it
is conversation provenance, not a signature or externally trusted authority.
The original owner-only provenance is the authoritative board resource
`TASK-261007-2vuja3/owner-model-only-autonomous-20261007.md`, SHA-256
`4e96d9ac584577f2d9fd4482b3942c59b007a523fb11301f5a88b126e179eabe`, with
the preserved quote `ды херачь уже автономно и доделывай кор`.

The delegated technical marker was bound before dispatch:

`CONTINUATION-DECISION 31c77ffb1ac7b78c6f6e1f37e6ab5dd7e70ec570826032b5bb5791e2d4767008`

Its record SHA-256 is
`8ad839e49adf5283a72a6f03cafce0d742dd97730832e6e15319f8027d8f92e3`.

| Frozen item | Binding |
|---|---|
| C1 output root | `/Users/alexis/src/semantic-cores/.temp/PILOT-T1-TASK-261005-3avqf4-20261007-C1` |
| C1 manifest | `31c77ffb1ac7b78c6f6e1f37e6ab5dd7e70ec570826032b5bb5791e2d4767008` |
| Parent manifest | `3e6b0b59d85e5e82505f9a51ea49b4749e240012c1ae6d4d08ec9bddd1b0d0b5` |
| Parent final ledger | `8cfbe1efa4e862ffa1e0ba12711d08a7ecf3b6736a133798fb35ae256daed2cd` |
| Accepted code | `TASK-261007-12gkv6` rev2, checkpoint `RUN-261007-fd6b8d` |
| Reviewed executor | `tools/pilot_t1.py`, SHA-256 `f418db1f48e65e6009ef2e883f44e2116fa87ef26d78f1d38f98387852e44a8f` |
| Frozen CORE | `3a9bbe4b2acf7c04ffd781a3969b923020b1e3aa2ba1b1e6444903408c9e18f4` |
| Frozen taxonomy | `ad18e4befc188482aadfdf5821b4e5ec56724dc53458be3c524f57dc653c6fa8` |
| Frozen evaluator | `5fd5e906356360cf0e86a66d244ee222167fca5a9985762cdcc5c26be80f01a4` |

The pre-call manifest and receipt were attached before live dispatch. The
parent remained byte-unchanged.

## Frozen experimental roster

Credential entries below are references only; no credential contents were
read, printed, or attached.

| Role | Model | Effort | Transport | Credential reference | C1 result |
|---|---|---|---|---|---|
| author | `claude-sonnet-5-5` | medium | Claude CLI | `claude-cli-login:~/.claude` | `en-01` imported; no regeneration |
| fact_inventory | `claude-sonnet-5-5` | low | Claude CLI | `claude-cli-login:~/.claude` | not reached |
| preservation_auditor | `claude-sonnet-5-5` | medium | Claude CLI | `claude-cli-login:~/.claude` | not reached |
| oracle | `claude-opus-5-5` | medium | Claude CLI | `claude-cli-login:~/.claude` | not reached |
| editor | `gpt-6-luna` | medium | Codex CLI | `codex-chatgpt-login:~/.codex/auth.json` | not reached |
| labeller_L1 | `gemini-3.5-flash` | none | Gemini CLI 0.29.5 | `gemini-oauth-personal:~/.gemini` | one repaired no-output attempt; stopped |
| labeller_L2 | `muse-spark-1.3` | low, max 6 steps / 2m | rwh | `works.relux.rwh.muse-login` | not reached |

## Execution and accounting

The offline `prepare-continuation` command exited **0**. It imported the exact
`unit-en-01.json` bytes (SHA-256
`bf66b38a9ddfab62e37b7766d2e63a7ac42a7ac618c4ecf9b1de3b09bf0ae44a`) and
carried the parent stop and charges.

The approved executor command used the pinned root, frozen directory, original
owner provenance, C1 manifest digest, and separate continuation decision. It
used `--max-dispatch 3` as a bounded invocation and exited **1** with the
expected refusal:

`REFUSE unknown_usage: en-01.labeller_L1.v.c1: whole reservation consumed; further spend stops`

| Measure | Parent carried | C1 new / observed | Cumulative ledger |
|---|---:|---:|---:|
| Role-request attempts | 2 | 1 | 3 |
| Input tokens charged | 36,617 | 6,500 reservation, usage unknown | 43,117 |
| Billed output incl. reasoning | 5,082 | 2,000 reservation, usage unknown | 7,082 |
| Native process starts | 2 | 1 | 3 |
| Operator session seconds | 600 carried basis | 13 | 613 |
| Hidden retries | unknown | unknown | unknown |

The parent basis was `max(33s observed native session, 600s estimated operator
labor) = 600s`. The C1 ledger therefore has 97 remaining attempts, 456,883
input tokens, 192,918 billed output tokens including reasoning, and 6,587
operator seconds. These are cumulative values; no pool was reset.

The repaired Gemini native envelope has exit code `1`, empty stdout (SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`), and
unknown token usage. Stderr records cached-credential loading followed by
`IneligibleTierError`: the installed Gemini Code Assist client is no longer
supported for the individual tier and requests migration to Antigravity.
No provider response was evidenced; whether the client made a provider-side
request is unknown. The whole reservation is correctly charged under the
non-Muse unknown-usage rule. The original parent Gemini failure is retained,
and this was the only repaired attempt.

No additional metered fee was observed or enforced. The routes use existing
subscriptions; subscription quota and invoice usage are unknown. The parent's
Claude list-price telemetry is not an invoice fee and is not relabeled as one.

## Evaluated and not evaluated

- Imported author preservation: **held** byte-for-byte; no author reroll.
- New C1 model response: **not observed**; the Gemini process failed during
  client authentication/tier validation.
- Model agreement, human-reference accuracy, L1/L2 labels, fact inventory,
  oracle, editor, preservation audits/controls, Muse telemetry, and core
  on/off diagnostics: **not evaluated**.
- All outputs, if any, would remain model agreement only; none qualifies the
  semantic core.
- Invalid/stop outcomes persisted: `transport_failure` for the repaired
  attempt, then permanent `unknown_usage` at child ledger sequence 7. No slot
  was marked valid after the imported author.

## Evidence inventory

The task carries text resources for the C1 manifest, decision binding, freeze
receipt, ledger, imported unit, repaired Gemini prompt/stdout/stderr/exit
envelope, settings/isolation metadata, hash index, and this report. The
hash-index command exited **0** for all nine child-root files. No binary `.tgz`
is claimed or attached; the evidence is retained as individual text resources.

The child hash index is:

`TASK-261007-1lt5x0_c1-hash-index.txt` (all listed files verified).

## Validation evidence

These commands ran after the execution and report preparation:

| Command | Exit | Result |
|---|---:|---|
| `python3 -m unittest tests.test_pilot_t1 tests.test_pilot_t1_continuation` | 0 | 27 existing tests passed |
| `python3 -m compileall -q tools/pilot_t1.py tests/test_pilot_t1.py tests/test_pilot_t1_continuation.py` | 0 | compile validation passed |
| `ruff check tools/pilot_t1.py tests/test_pilot_t1.py tests/test_pilot_t1_continuation.py` | 0 | lint clean |
| `sha256sum -c TASK-261007-1lt5x0_c1-hash-index.txt` from the child root | 0 | all child evidence hashes verified |

The accepted rev2 source/test identity was unchanged by this execution; its
independent code review and checkpoint evidence remains linked from
`TASK-261007-12gkv6`. No core or executor source change was made in this leaf.

## Mutant evidence from the accepted continuation gate

The bounded continuation gate was independently reviewed before dispatch. The
following narrowing mutants were run against the committed behavioral suite.
`SURVIVED` rows are explicitly bounded; they are not claimed as killed.

| Mutant | Gate narrowed | Named test that fails | Result / survival bound |
|---|---|---|---|
| reset-prior-input | cumulative parent charge | `test_prepare_carries_parent_and_parent_stays_stopped` | KILLED |
| drop-unknown-charge | unknown reservation carry | `test_prepare_carries_parent_and_parent_stays_stopped` | KILLED |
| author-value-not-bytes | exact imported author bytes | `test_prepare_refuses_tamper_and_misuse` | KILLED |
| regenerate-imported-author | no author reroll | `test_child_progresses_without_author_reroll` | KILLED |
| parent-ledger-pin-sentinel-only | full parent ledger digest pin | `test_prepare_refuses_tamper_and_misuse` | KILLED |
| stopped-root-resume-unknown-usage | permanent parent stop | `test_prepare_carries_parent_and_parent_stays_stopped` | KILLED |
| decision-any-manifest | decision-to-manifest binding | `test_decision_required_distinct_and_bound` | KILLED |
| decision-optional | required separate decision | `test_decision_required_distinct_and_bound` | KILLED |
| second-repair-retry | one repaired attempt | `test_child_reuses_author_and_one_repaired_attempt` | KILLED |
| carry-check-attempts-only | carry all pool dimensions | `test_child_refuses_reset_and_changed_imports` | KILLED |
| prior-only-provenance-equality-dropped | redundant prior-provenance equality | no named failing test | SURVIVED: equivalent to marker binding here; a self-referential provenance hash would require a hash cycle, so this is not a detection failure |
| failed-slot-with-output-admitted | no-output-only redispatch | `test_prepare_refuses_failed_slot_with_output` | KILLED |
| reviewer-shape-gate-admits-invalid | unsupported parent shape | no named failing test | SURVIVED: invalid non-author output is also rejected by `_confirmed_no_output`; the synthetic parent shape is outside the committed fixture boundary |
| reviewer-sidechannel-ignored | side-channel output refusal | no named failing test | SURVIVED: the separate `attack_sidechannel.py` review attack refuses `last_message.txt`/`rwh`, but the committed suite has no regression for that side channel |

The committed continuation suite killed 10 of 11 initial narrowing mutants;
the focused rev2 review killed the failed-slot-with-output mutant. The two
review-only survivors retain the bounds above.

## Acceptance-criteria coverage

The execution brief carried **no surface table**. That is a stated brief gap,
not a silent coverage waiver; the prior accepted code review's surface table
is referenced above but is not reinterpreted as this brief's table.

**4 of 5 AC rows driven in this developer run.**

1. Owner release, reviewed code, parent digests, exact roster/references, and
   output root were bound by `prepare_continuation`, `Run.open_continuation`,
   and the pre-call manifest/decision resources.
2. Parent author bytes, prior charges, and cumulative stops were driven by
   `verify_parent`, the import ledger entry, `tally`, and the child hash index.
3. The one repaired no-output Gemini attempt was driven by `Run.run_slot`'s
   `retry_of` path and the production `dispatch` call.
4. Unknown telemetry, the invalid transport result, permanent stop, and the
   finite report were driven by `Run.stop`, the persisted native envelope and
   ledger, and this report.
5. Independent acceptance of this evidence is intentionally **pending** the
   reviewer handoff; it is not self-attested by the developer run.

The candidate is therefore handed to the independent review path with the
negative/incomplete result preserved.
