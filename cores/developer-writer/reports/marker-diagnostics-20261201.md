# Instruction-Marker Diagnostic Arm (`[DW-01..DW-12]`) — `developer-writer` (2026-12-01)

This report records a bounded, three-arm matched diagnostic study of `cores/developer-writer/CORE.md` following the protocol in [Instruction Markers as Diagnostics](https://relux.works/en/blog/instruction-markers-as-diagnostics/). Temporary IDs `[DW-01]`..`[DW-12]` were injected deterministically into a disposable evaluation copy only (`internal/markers`); production `cores/developer-writer/CORE.md` remained untagged (`3,904` bytes, SHA-256 `0672954ec840ec2ea5ca0cb50b67ca4315e6cf9fdbb711509d58e9065c9a4aa5`).

## Setup and three-arm control design

- **Frozen source core:** `cores/developer-writer/CORE.md` (`3,904` bytes, `12` numbered invariants, SHA-256 `0672954ec840`).
- **Disposable tagged copy:** generated deterministically by `semcore markers tag --prefix DW` (`4,000` bytes, `+96` bytes, SHA-256 `7a5ef503b52c`). `UntagCore` verifies byte-for-byte reversibility back to `0672954ec840` before any run executes.
- **Tasks (`cores/developer-writer/eval-suite.json`, `3` tasks):** `en-draft-cache` (EN draft with Go code), `ru-edit-token-study` (RU edit), `en-edit-modcon` (EN edit).
- **Writer roster (`2` frontier families, isolated bare profiles, `high` effort):** `claude/claude-opus-5-5` (`high`) and `codex/gpt-6.1-sol` (`high`).
- **Three matched arms (`18` isolated writer calls total):**
  1. `clean-prod` — untagged production `CORE.md`, standard Markdown output (no envelope, no markers).
  2. `clean-seg` — untagged `CORE.md` inside the v2 segmented JSON envelope (`{"segments":[{"text":"...","links":[]}]}`), controlling for JSON-envelope overhead alone.
  3. `tagged-seg` — disposable `[DW-01..DW-12]` eval copy inside the exact same segmented JSON envelope, permitting optional segment-attached `{"id":"DW-XX","source_quote":"<exact substring>"}` links (`links: []` explicitly allowed as valid abstention).
- **Three separate evidence layers:**
  1. **Layer 1 (deterministic structural check):** JSON validity, segment reconstruction, allowed arm ID universe, exact verbatim `source_quote` match against the cited rule, zero marker leakage into article prose. Calibrated offline via planted negative controls in `internal/markers/markers_test.go` (`PHANTOM_MARKER_ID`, `CROSS_ARM_LINK`, `SOURCE_QUOTE_MISMATCH`, `MARKER_LEAK_IN_PROSE`).
  2. **Layer 2 (deterministic answer & token telemetry):** exact API token usage (`input_tokens`, cache reads/writes, `output_tokens`, `thinking_tokens` / `reasoning_output_tokens`, wall latency, Claude USD cost), word/bullet counts, and Russian `semcore gate-word-choice`.
  3. **Layer 3 (independent cross-family review):** `claude-opus-5-5` (`high`) and `gpt-6.1-sol` (`high`) independently reviewed all `73` emitted links (`compatible` / `contradicted` / `insufficient-evidence`) and blindly scored `clean-prod` vs reconstructed `tagged-seg` articles across all `12` taxonomy invariants (`12` ballots).

## Layer 1 & Layer 2 results: exact marker reasoning, output, and latency tax

All **`18/18` cells passed Layer 1 structural verification** (`73/73` valid links across `6` `tagged-seg` cells, `43` segments total, `2` explicit abstentions, `0` phantom IDs, `0` quote mismatches, `0` cross-arm leaks, `0` prose marker leaks, and `0` Russian foreign-word violations across all three arms).

| Harness / Model (`high`, `n=3`) | Arm | Mean Thinking / Reasoning Tok | Mean Output Tok | Mean Wall Latency | Mean Cost (USD) | Mean Words | RU Foreign Viol |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `claude` / `claude-opus-5-5` | `clean-prod` | 2,168 | 3,989 | 38.5 s | $0.0937 | 751 | 0 |
| `claude` / `claude-opus-5-5` | `clean-seg` | 2,461 (`+13.5%`) | 4,260 (`+6.8%`) | 40.3 s (`+4.7%`) | $0.1007 (`+7.4%`) | 706 | 0 |
| `claude` / `claude-opus-5-5` | `tagged-seg` | **3,873 (`+78.6%` vs prod; `+57.4%` vs seg)** | **6,026 (`+51.1%` / `+41.5%`)** | **53.1 s (`+38.0%` / `+31.8%`)** | **$0.1378 (`+47.0%` / `+36.9%`)** | 671 | 0 |
| `codex` / `gpt-6.1-sol` | `clean-prod` | 584 | 1,450 | 45.3 s | n/a | 561 | 0 |
| `codex` / `gpt-6.1-sol` | `clean-seg` | 693 (`+18.7%`) | 1,591 (`+9.7%`) | 47.1 s (`+4.0%`) | n/a | 556 | 0 |
| `codex` / `gpt-6.1-sol` | `tagged-seg` | **826 (`+41.4%` vs prod; `+19.2%` vs seg)** | **1,920 (`+32.4%` / `+20.7%`)** | **53.7 s (`+18.4%` / `+13.9%`)** | n/a | 523 | 0 |

Both model families exhibited a strictly monotonic tax (`clean-prod < clean-seg < tagged-seg`) across thinking/reasoning tokens, output tokens, and wall latency. Stripping `[DW-01..DW-12]` and the segmented diagnostic envelope back to clean untagged `CORE.md` (`clean-prod`) recovered:
- **Claude Opus 5.5:** **`-44.0%`** thinking tokens, **`-33.8%`** output tokens, **`-27.6%`** wall latency, **`-32.0%`** per-call USD cost.
- **Codex `gpt-6.1-sol`:** **`-29.3%`** reasoning tokens, **`-24.5%`** output tokens, **`-15.6%`** wall latency.

## Per-rule `[DW-01..DW-12]` observability (`73` valid citations across `6` `tagged-seg` cells)

| Rule ID | Taxonomy Key | Total Links | Claude (`n=3`) | Codex (`n=3`) | Cells Citing | Diagnostic Pattern |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `DW-05` | `claim-adjacent-evidence` | 11 | 4 | 7 | 6/6 | Universal local anchor |
| `DW-12` | `stated-comparison-and-accounting` | 10 | 6 | 4 | 6/6 | Universal local anchor |
| `DW-06` | `explicit-tradeoffs-and-boundaries` | 9 | 5 | 4 | 6/6 | Universal local anchor |
| `DW-01` | `concrete-problem-opening` | 8 | 3 | 5 | 6/6 | Universal local anchor |
| `DW-11` | `named-actor-and-action` | 8 | 5 | 3 | 6/6 | Universal local anchor |
| `DW-04` | `baseline-improvement-edge-case` | 7 | 4 | 3 | 6/6 | Universal local anchor |
| `DW-02` | `bounded-question-and-scope` | 6 | 3 | 3 | 6/6 | Universal local anchor |
| `DW-08` | `consequence-close` | 6 | 3 | 3 | 6/6 | Universal local anchor |
| `DW-10` | `meaningful-domain-references` | 4 | 2 | 2 | 4/6 | Conditional local anchor |
| `DW-03` | `scenario-first-progressive-example` | 4 | 2 | 2 | 2/6 | Code-task only (`en-draft-cache`) |
| `DW-07` | `proportional-semantic-headings` | **0** | 0 | 0 | **0/6** | Global document-shape rule (silent to segment citations) |
| `DW-09` | `target-language-word-choice` | **0** | 0 | 0 | **0/6** | Global lexical-purity rule (silent to segment citations) |

### Why zero self-citations (`DW-07`, `DW-09`) does NOT mean dead rules

`DW-07` and `DW-09` received **`0/73` citations (`0/6` cells)**, yet both are empirically among the strongest mechanical drivers of the core:
- `DW-09` (`target-language-word-choice`) drove Russian gratuitous foreign-word violations from `7` (bare baselines in Round 3) to **`0`** across every RU core cell (`clean-prod`, `clean-seg`, and `tagged-seg`).
- `DW-07` (`proportional-semantic-headings`) reduced bullet-list soup `-78%` in Round 3 A/B (`+13` points) and held `tagged-seg` to `0` bullet lines on both edit tasks.
- `DW-03` fired exclusively on `en-draft-cache` (`2/6` cells) — the only task with a Go code sample — showing healthy task-conditional abstention on prose-only edits.

This directly validates the core epistemic warning of the marker method: segment-attached citations capture **paragraph-addressable inspectability**, not causal importance. Document-wide formatting (`DW-07`) and ambient negative constraints (`DW-09`) leave observable global effects without localizing onto individual paragraphs. Pruning rules solely because they receive `0` marker links would remove high-value invariants.

## Layer 3A: Independent cross-family semantic link review (`73` emitted links)

Counts below are reported strictly against the `73` emitted links (the negative candidate universe of unlinked `(segment, rule)` pairs is not exhaustively labeled, so precision and recall remain undefined):

| Reviewer (`high`) | Reviewed Links | `compatible` | `contradicted` | `insufficient-evidence` | Observable Omissions Noted |
| --- | ---: | ---: | ---: | ---: | ---: |
| `claude/claude-opus-5-5` | 73 | 72 | 1 | 0 | 9 |
| `codex/gpt-6.1-sol` | 73 | 68 | 5 | 0 | 0 |

- All `36/36` links emitted by `codex/gpt-6.1-sol` were judged `compatible` by both reviewers (`0` contradicted).
- All `6` contradicted judgments (`1` from Claude, `5` from Codex) landed on `claude/claude-opus-5-5` writer segments where the writer quoted `DW-02`, `DW-06`, or `DW-11` while subtly violating the exact clause it cited (for example citing `DW-02` *"instead of inventing untested history or missing datasets"* on a paragraph asserting *"We have not measured the split design yet"*, or expanding `"workload-dependent custom kernels"` into `"custom kernels whose benefit depends on the workload"` under `DW-11`).
- These contradicted links demonstrate the practical diagnostic payoff of markers: exposing reviewable rule-vs-prose tensions at the exact paragraph level without claiming causal provenance.

## Layer 3B: Blinded quality parity (`clean-prod` untagged vs `tagged-seg` reconstructed)

To test whether stripping markers back to clean untagged `CORE.md` preserves adherence while eliminating the reasoning/cost tax, both independent judges scored blinded pairs of `clean-prod` vs reconstructed `tagged-seg` articles (`6` pairs x `2` judges = `12` ballots, max `288` points):

| Judge (`high`) | `clean-prod` Score | `tagged-seg` Score | Diff (`tagged - clean`) | Slop (`clean -> tagged`) | Facts OK (`clean / tagged`) | Forced-Choice Wins (`clean / tagged / tie`) |
| --- | ---: | ---: | ---: | --- | --- | --- |
| `claude/claude-opus-5-5` | 135/144 | 137/144 | +2 | 25 -> 19 | 6/6 vs 6/6 | 1 / 5 / 0 |
| `codex/gpt-6.1-sol` | 130/144 | 133/144 | +3 | 12 -> 10 | 6/6 vs 6/6 | 1 / 5 / 0 |
| **Combined (`12` ballots)** | **265/288 (92.0%)** | **270/288 (93.8%)** | **+5 (+0.42/24)** | **37 -> 29** | **12/12 vs 12/12** | **2 / 10 / 0** |

### Candid interpretation: small observer-effect bump vs steep production tax

1. **Both arms achieved high absolute adherence and perfect factual/word-choice gates:** `clean-prod` scored **`92.0%`** (`265/288`), `12/12` `facts_preserved`, and `0` RU foreign-word violations (compared with `71.1%` for bare baselines without `CORE.md` in Round 3).
2. **Real instrumentation / self-check observer effect:** Requiring segment-by-segment citation auditing nudged judges toward `tagged-seg` on forced tie-breaks (`10` vs `2`, including `4` ballots with identical numeric scores) and shaved `+0.42/24` rubric points (`+1.7%`) and `0.67` slop items/ballot, while tightening length (`751 -> 671` words on Claude, `561 -> 523` on Codex).
3. **Why markers still belong ONLY in eval fixtures:** Paying **`+78.6%` thinking tokens / `+47.0%` USD cost / `+38.0%` latency on Claude Opus 5.5** (and **`+41.4%` reasoning tokens / `+18.4%` latency on Codex `gpt-6.1-sol`**) plus JSON envelope friction for a `+1.7%` marginal rubric bump is a poor production trade. Stripping markers back to untagged `CORE.md` retains ~95%+ of the core's lift over baseline while eliminating the instrumentation tax.

## Explicit limits

- Bounded sample: `3` EN/RU tasks x `2` frontier models x `1` repetition (`18` writer cells, `146` link judgments, `12` parity ballots).
- Compatible links establish inspectable consistency, never causal provenance or access to internal chain of thought.
- Codex CLI JSONL does not report USD cost, so USD cost delta is reported for Claude Opus 5.5 only.
