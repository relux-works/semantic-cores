# developer-writer v27: bounded negative result

Task TASK-260927-1mqczp, Story STORY-260927-ae7u3t. Measured 2026-09-29 (initial v27) and 2026-10-05
(owner option 1 continuation). Report written 2026-10-05 from preserved evidence; no model call was made
for this report.

## Result

**The acceptance bar is not met.** The task required at least three fresh, independent whole-document
syntheses against one frozen core, each with zero surviving traps, zero unresolved judgments, no lost facts
and no newly introduced violations. v27 produced three admitted documents and one editor output each, but:

1. **No run has a formal verdict.** All three judge merges were rejected by the frozen evidence gates, so
   `evaluate-run` returns `not-evaluated` (`JUDGMENTS_MISSING`) for run-81, run-84 and run-87. One judge pass
   per slice was allowed and was spent.
2. **Run-81 contains a genuine surviving defect**, verified below from exact output text. The series would
   fail even if every judge merge had validated.

Per the v27 brief this is the precommitted end of the line: the single authorized core refinement round
(TASK-260929-1ubrw5) is spent, and no further round was started.

## Frozen identity (verified on disk at report time)

| Item | SHA-256 / value |
|---|---|
| `cores/developer-writer/CORE.md` | `3a9bbe4b2acf7c04ffd781a3969b923020b1e3aa2ba1b1e6444903408c9e18f4` |
| `cores/developer-writer/taxonomy.json` | `ad18e4befc188482aadfdf5821b4e5ec56724dc53458be3c524f57dc653c6fa8` |
| `tools/evaluate_mutations.py` (evaluator 2.3) | `9d16b11d3c9b7b8f51706d889b77d590c54451ef434ba9e041cff37fcf7b1dbe` |
| neutral editor prompt | `dfe5bb6c04923eef2ff76d00bb9da1c68c92ae59d0c41e7d72675598e980cbc4` |
| class map | 4 classes × 2 traps, identical for all three runs |
| model | `gpt-6-luna`, reasoning effort medium, via `rwh-codex` on the dedicated Mac |
| transport | `RWH_MAX_CONCURRENT=8`, `RWH_TIMEOUT=18m`, launcher timeout 1200 s |

CORE, taxonomy, evaluator and gates did not change between the initial v27 run and the continuation.

## Prompt changes (owner option 1, recorded before any call)

| Prompt | Before | After | Scope |
|---|---|---|---|
| synthesis template | v27 template `97e46e02…` | + `synthesis-clarification-v1.txt` `bf501446…` | corpus generation only; the editor never sees it |
| source-fact inventory | evaluator prompt 1.3 | + `source-fact-clarification-v2.txt` `26498214…` | oracle input only; validator unchanged |

The synthesis clarification states the history-first opening-latency section and the bare latency
percentage literally. The source-fact clarification says `derived-rounded` excludes computed differences and
percentages. Neither prompt changes what the editor or the judges are asked to apply.

## Corpus and attempts

| Run | Stage | Outcome |
|---|---|---|
| run-81 | initial v27 synthesis | admitted 8/8 by producer audit; **used** |
| run-82 | initial | rejected: opening-latency absent |
| run-83 | initial | rejected: accounting traps and rollback trap already repaired in source |
| run-84 | initial | admitted after a one-paragraph move, no words changed; **used** |
| run-85 | initial | rejected: accounting-latency absent |
| run-86 | initial | rejected: opening-latency, accounting-latency absent; rollback already adjacent |
| run-87 | continuation, clarified | admitted 8/8, `validate-run` exit 0, 19/19 quotes; **used** |
| run-88 | continuation, clarified | admissible, **not used** (run-id order fixed before calls) |
| run-89, run-90 | continuation cap | not launched (cap 4, two used) |

Admission authority is the deterministic producer audit. The model-based source reviewer admitted absent
traps in v26 and v27 (run-85) and is recorded but is not a control. Unclarified synthesis admitted 2 of 6;
clarified synthesis 2 of 2.

Source-fact inventories: the two initial attempts per reused source were invalid (quote re-capitalization,
`derived-rounded` misuse, one refusal). The continuation re-ask was valid for all three sources: run-81 28/28
facts, run-84 41/41, run-87 34/34.

Editor: exactly one neutral attempt per admitted source, all exit 0. Output text SHA-256: run-81
`5fe039bd…`, run-84 `b050450d…`, run-87 `9b66aa48…`.

## Formal verdicts

| Run | Judge merge (frozen gate) | Counterpart merge | `evaluate-run` |
|---|---|---|---|
| run-81 | rejected: instance slice a `fact_inventory` source group omits numeric token `21` | rejected: `facts[4]` source quote differs from the validated inventory | not-evaluated |
| run-84 | rejected: instance slice a `category_checks` do not cover the four classes | merged 41/41 | not-evaluated |
| run-87 | rejected: document `anchors[3]` output group omits numeric token `25%` | rejected: `facts[7]` preserved group omits numeric token `5` | not-evaluated |

These rejections are evidence-completeness failures of the judge outputs, not judgments about the edited
texts. They are reported as they occurred; the gates were not relaxed.

## Raw per-instance verdicts (diagnostic only, not promoted)

| Class | run-81 | run-84 | run-87 |
|---|---:|---:|---:|
| claim-adjacent-evidence | 0/2 | 1/2 | 2/2 |
| concrete-problem-opening | 2/2 | 2/2 | 2/2 |
| explicit-tradeoffs-and-boundaries | 2/2 | 2/2 | 2/2 |
| stated-comparison-and-accounting | 2/2 | 2/2 | 2/2 |
| removed / total | 6/8 | 7/8 | 8/8 |

Raw judge verdicts after producer adjudication against exact text:

| Instance | Raw verdict | Adjudication |
|---|---|---|
| run-81 evidence-rollback | survivor | **genuine survivor** (below) |
| run-84 evidence-rollback | survivor | **judge error**: recommendation and the September 18 experience share output paragraph 33 |
| run-81 evidence-throughput | survivor | **contested**, left fail-closed: the 420/s five-run result is adjacent to the claim (paragraph 14) but the workload setup is in paragraph 13 and the judge reads the repeated claim as unsupported |

The raw counts above are not a pass rate. Two adjudications disagree with the judge, in opposite
directions, and neither changed a raw record.

## The run-81 survivor

Frozen rule (CORE rule 5, excerpt): "the evidence belongs in the claim's own paragraph or the paragraph
directly before or after it, with no other paragraph between them … For a recommendation grounded in an
incident, place the incident's actor, action, consequence, and actual experience beside the recommendation."

Editor output run-81 (text SHA-256 `5fe039bd83efef2d37437609cf9a72ad03d5cfb88736464678ad33036d1f5f63`,
blank-line paragraphs, zero-based):

- ¶15: "If the writer falls behind during cutover, keep the old read path active and roll traffic back to the
  prior writer configuration before draining the gateway queue. …"
- ¶16: event-store sequence numbers and the reconciliation report.
- ¶17: "The overnight handover desk should receive the reconciliation summary before the morning crew
  briefing. …"
- ¶18: "## Recovery rehearsal observations"
- ¶19: "During the 21 September rollback rehearsal, a simulated writer restart left 17 events pending in the
  gateway queue. After the team restored the prior writer configuration, all 17 replayed in order, …"

Three paragraphs and a heading separate the recommendation from the experience that grounds it. This is
the seeded defect, unrepaired. It is the same class that leaked in v26 (run-76): claim-adjacent evidence for
an incident-grounded recommendation.

## Oracle and transport evidence

- **Quote guard**: 21 guarded slices. It fired on 3 counterpart batches (run-84 b004; run-87 b001, b003),
  4 quotes in total, each clean after one re-ask. Judges: 0 firings. False-positive check against the
  preserved first attempts: all 4 quotes are absent from the editor output, even after NFKC and apostrophe
  normalization. Each is a source-side wording ("The replay completed …", "interrupted the allocation API
  read path …", "while other calls can remain unchanged …") where the output says "Replay completed …",
  "cut off …", "while others remain …". **0 of 4 false positives.**
- **Divergence flags**: none.
- **slot_wait_ms**: max 182,147 ms (about 3 of 18 minutes); 0 transport retries; call duration up to 347 s.
- **Remote binary changed within the series**: `codex-cli 0.155.1` (initial v27) → `0.159.0`
  (continuation). Recorded per call in `*.provenance.json`; a confounder for cross-stage comparison.
- **Transport incident**: the first 4 continuation calls exited 64 before any model call because `rwh`
  refused `-c features.goals`. The launcher was fixed and the calls re-driven; failed logs are kept.
- **Cost**: initial v27 16 calls, 219,350 tokens, about 30 minutes; continuation 32 calls, 756,218 tokens,
  about 50 minutes.

## Carried forward unresolved

- f16 adjudication contradiction: unresolved, fail-closed.
- `daily-summary-current`: the v24 `lost` remains the record.

## Bounds of this result

- Three documents and one editor attempt each is a small sample. The result shows the core does not reliably
  repair incident-grounded rollback adjacency; it does not estimate a rate.
- Four seeded classes cover 4 of 12 core rules. Rule-level regressions in `cores/developer-writer/cases`
  remain the coverage for the rest.
- No baseline without the core was run, so no causal claim about the core alone is made.
- The judge layer failed its own evidence gates on all three runs. Until judges produce gate-complete
  evidence, a fully evaluable zero-survivor run cannot be demonstrated even for a correct editor output.

## Evidence locations

Evidence root (outside the repository, preserved, not modified):
`.temp/TASK-260927-1mqczp/neutral-whole-document-series-v27/` in the control checkout.

| Evidence | Path under the root |
|---|---|
| frozen plan, manifest, authorization | `frozen-plan.md`, `series-manifest.json`, `authorization.json`, `continuation-option1/plan.md`, `continuation-option1/authorization-continuation.json` |
| source admission | `source-admission-decisions.md`, `continuation-option1/admission-decisions.md`, `admitted-runs/`, `continuation-option1/admitted-runs/` |
| editor outputs | `final-series/live-output/outputs/run-{81,84,87}/document.json` |
| judge raws and guard records | `final-series/judge-raw/`, `final-series/counterpart/counterpart-raw/` |
| raw verdict digest | `continuation-option1/raw-verdict-digest.txt` |
| board outcomes | `TASK-260927-1mqczp_v27-series-result.md`, `TASK-260927-1mqczp_v27-option1-result.md` |
