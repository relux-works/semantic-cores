# T1 continuation C1 — offline decision packet (TASK-261007-12gkv6)

Status: **PREPARED OFFLINE, NOT AUTHORIZED.** No owner decision exists for this continuation. Nothing in
this file, its tests, or its synthetic fixtures is authority. A live continuation needs an actual owner
decision recorded by the Orchestrator first, then independent review, a checkpoint, and a readiness check.
This packet supports a readiness decision only. It is not semantic validation and not live consent.

## 1. What stays fixed

- The parent root `/Users/alexis/src/semantic-cores/.temp/PILOT-T1-TASK-261005-3avqf4-20261007` stays
  permanently stopped (`unknown_usage` at ledger seq 7). `prepare-continuation` only reads it.
  `run` on the parent refuses with `run_stopped` before the lock is taken, so it writes no bytes. Before
  this task, a refused run still appended a `session` line; that defect is now fixed.
- The operative amendment's "permanent stops cannot be reset" still holds. The child is a separate root,
  and its ledger starts with an `import` entry that carries every parent charge against the **same**
  historical pools (100 attempts / 500000 in / 200000 out / 2 h). No pool is reset or increased, and
  nothing releases T2/T3.
- These stay frozen: CORE, taxonomy, evaluator, gates, pilot spec, selection, Muse amendment, all prompts,
  models, efforts, sampling, the core-refinement round (already spent), and all historical artifacts.
  `verify_parent` refuses any digest, pool, plan or route drift.

## 2. Linked parent evidence (verified by `verify_parent`, offline)

| Item | SHA-256 |
| --- | --- |
| parent manifest | `3e6b0b59d85e5e82505f9a51ea49b4749e240012c1ae6d4d08ec9bddd1b0d0b5` |
| parent final ledger (matches engkzz hash index) | `8cfbe1efa4e862ffa1e0ba12711d08a7ecf3b6736a133798fb35ae256daed2cd` |
| parent ledger chain head | `2faf2e52ebad74fc96991e12381ef8343c6474a74fa26c3bc85fe95d6de9e286` |
| imported `unit-en-01.json` (exact bytes) | `bf66b38a9ddfab62e37b7766d2e63a7ac42a7ac618c4ecf9b1de3b09bf0ae44a` |
| author native stdout | `3ed5db699f0a734dbafec44e3f4871410922a39256b56794cf3b9b51cd8de26b` |
| author prompt (= ledger `prompt_sha256`) | `507a1f1d2a8b1c1f774dbcb76d22942e52b8d4aa1aab4f7b48252bdd1cffa27a` |
| author exit / stderr | `9f967f69…5eb1` / `e3b0c442…b855` (empty) |
| executor `tools/pilot_t1.py` at preparation | `0bf4a8b58ffb9a42a7263d353c5fde595d921638e8337be29c66d4839f255c1d` |

The author unit is accepted only when all of these hold:
- its bytes equal what `Run.save` writes from the re-parsed native stdout;
- that stdout's usage equals the ledger result;
- the prompt file matches the reserved prompt digest.

## 3. Cumulative accounting (derived offline, independent of the projection)

The parent made 2 native process attempts. These are not two proved provider model calls.

| Charge | Author (known) | Gemini L1 (unknown, whole reservation) | Carried |
| ---: | ---: | ---: | ---: |
| attempts | 1 | 1 | 2 |
| input tokens | 30117 | 6500 | 36617 |
| output tokens incl. reasoning | 3082 (1521 thinking) | 2000 | 5082 |

Remaining headroom: 98 attempts, 463383 input, 194918 output.

Plan: 73 slots. The en-01 author is imported, which leaves 72 slots to observe. Their frozen reservations
total 455500 − 2500 = **453000 input** and 192000 − 6000 = **186000 output**, with 72 attempts. That leaves
10383 input, 8918 output and 26 attempts of slack. The child Gemini en-01 attempt reserves 6500/2000 again;
the parent charge is not released. The single remaining slack covers only a few retries. Muse overhead
(already seen in smoke) is charged from observed lower bounds and can exhaust the pools. **A valid incomplete
feasibility stop is an acceptable outcome; there is no pool expansion.** Budget never resets across child
retries.

Operator time is tracked separately:
- **Observed session time:** 33 s.
- **Estimated operator labor:** about 10 min. Neither number is exact human labor.

The carry charges `max(33 s, 600 s) = 600 s`. The child therefore hard-stops at **6600 s** of further session
time (cumulative 7200 s = the original 2 h), not after a fresh 2 h. USD: subscription routes, so nothing is
observed or enforced here. Invoice usage is unknown, and the USD10 extra-fee cap stays an operator stop.

## 4. Imported vs newly observed slots

- Imported (never re-dispatched): `en-01/author/author`, ledger `slot` entry with `imported: true` and
  code `imported_from_parent`.
- The failed `en-01/labeller_L1/v` (Gemini) produced no semantic response. Its original charged attempt stays
  in the parent evidence and is not erased. If an owner decision is given, it gets exactly **one**
  transport-repaired attempt, `en-01.labeller_L1.v.c1`, with `retry_of = en-01.labeller_L1.v`. There is no
  further retry and no semantic re-ask or replacement.
- The other 71 slots are observed fresh, in frozen order, under the unchanged validators.

## 5. Remaining roster (from the accepted manifest; credential references only, no secrets)

| Role | Model | Effort | Credential reference |
| --- | --- | --- | --- |
| fact_inventory | claude-sonnet-5-5 | low | claude-cli-login:~/.claude |
| oracle | claude-opus-5-5 | medium | claude-cli-login:~/.claude |
| preservation_auditor | claude-sonnet-5-5 | medium | claude-cli-login:~/.claude |
| editor | gpt-6-luna | medium | codex-chatgpt-login:~/.codex/auth.json |
| labeller_L1 | gemini-3.5-flash | (none) | gemini-oauth-personal:~/.gemini |
| labeller_L2 | muse-spark-1.3 | low | works.relux.rwh.muse-login |
| author | claude-sonnet-5-5 | medium | claude-cli-login:~/.claude (only for cells after en-01) |

Accepted review bounds:
- Gemini plan mode writes only into its CLI plan directory. There is no absolute no-write claim.
- The Claude token reduction is still UNMEASURED.
- All labels are model agreement, not human-reference accuracy, and the result is pilot-ineligible for core
  qualification.

## 6. Procedure after an actual owner decision (not before)

1. `python3 tools/pilot_t1.py prepare-continuation --root /Users/alexis/src/semantic-cores/.temp/PILOT-T1-TASK-261005-3avqf4-20261007-C1 --parent-root /Users/alexis/src/semantic-cores/.temp/PILOT-T1-TASK-261005-3avqf4-20261007 --parent-manifest-sha256 3e6b0b59d85e5e82505f9a51ea49b4749e240012c1ae6d4d08ec9bddd1b0d0b5 --parent-ledger-sha256 8cfbe1efa4e862ffa1e0ba12711d08a7ecf3b6736a133798fb35ae256daed2cd --frozen <frozen>`
   This step is offline. It prints the C1 manifest digest. The C1 path has **not** been created by this task.
2. The Orchestrator records the owner's actual decision in a file. That file must contain
   `CONTINUATION-DECISION <C1 manifest sha256>` and must not be the original owner-provenance file. The run
   refuses the parent provenance, a decision bound to any other manifest, and a decision that changes after
   being recorded in the C1 ledger.
3. Independent review, checkpoint and readiness come next. Only after that:
   `run --root …-C1 --frozen <frozen> --owner-provenance <original> --manifest-sha256 <C1> --continuation-decision <file>`.

**The one owner decision still needed:** whether to run continuation C1 of T1, under the cumulative original
pools above, with one transport-repaired Gemini attempt and no budget increase.

## 7. Bounds

- The offline decision gate checks only that the decision is distinct and bound to the C1 manifest. It cannot
  tell whether the decision is genuine; that is the Orchestrator's recording duty. The provenance-equality
  check is redundant with marker binding. The decision must contain `CONTINUATION-DECISION <C1 manifest sha>`,
  and the C1 manifest embeds the provenance sha256. A provenance file that contains its own child's digest
  would need a hash cycle. So equality never admits a file that the marker check would also admit. Its mutant
  survives for that reason. This is an argued EQUIVALENT survivor, not a detection failure, and not every
  mutant is killed.
- The ledger is hash-chained, which gives practical integrity, not cryptographic trust. The final parent line
  is pinned only by the externally supplied ledger digest.
- Admitted parent shape (rev2): every parent attempt is either the final attempt of a validated author unit
  (imported byte-exactly) or a transport_failure/interrupted attempt whose native stdout is readable and empty,
  with no side-channel response file. Such an attempt gets one repaired attempt. Prepare refuses everything
  else. `parent_failed_slot_has_output` covers any non-empty stdout, including partial JSON or framing
  without usage, and a missing or unreadable stdout. `parent_shape_unsupported` covers any other completed
  outcome, such as an extra validated inventory or editor output. As a result, no slot that produced output
  is observed again. Stated bound: `parent_shape_unsupported` has no synthetic-parent regression, because no
  fake mode yields a stopped parent with an extra ok non-author slot. It is covered by code reading only.
