# Full 8-Model Bare-Profile A/B Roster Sweep — `developer-writer` (2026-12-01)

This report records a single, unified, linear `O(N)` bare-profile blinded A/B sweep of `cores/developer-writer/CORE.md` (`3,904` bytes, SHA-256 `0672954ec840ec2ea5ca0cb50b67ca4315e6cf9fdbb711509d58e9065c9a4aa5`) across all **8 locally enabled current-generation models** at `high` effort using `semcore eval run --roster full --live`.

## Setup

- **Core under test:** `cores/developer-writer/CORE.md` (`3,904 / 4,096` bytes, `12` plain-language invariants, zero IDs).
- **Tasks (`cores/developer-writer/eval-suite.json`, `3` tasks):** `en-draft-cache` (EN Go cache draft), `ru-edit-token-study` (RU MCP token-accounting edit), `en-edit-modcon` (EN Qualcomm Cloud AI 100 summary).
- **Roster (`8` models, all at `high` effort, `48` isolated writer calls = `24` blinded pairs, `0` harness errors):**
  - Claude Code: `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-fable-5-2`
  - Codex CLI: `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-luna`, `gpt-6-astra`
  - Antigravity CLI: `gemini-4-argon-high`
- **Blinded dual cross-family judging (`48` total ballots, `0` parse errors):** every pair received an independent `crypto/rand` A/B assignment and was scored blindly by both `claude/claude-opus-5-5` (`high`) and `codex/gpt-6.1-sol` (`high`) across all `12` taxonomy invariants (`0–2` each, max `24`), slop defects, and factual preservation.

## Overall results (`48` ballots = `24` pairs x `2` judges)

- **Combined:** **`47` core wins, `1` baseline win, `0` ties** (`97.9%` win rate); total score `822/1,152 (71.4%) -> 1,109/1,152 (96.3%)` (**`+287`**, mean `+5.98/24` per ballot); judged slop `209 -> 103` (**`-50.7%`**); bullet lines `158 -> 48` (**`-69.6%`**); Russian foreign-word violations `8 -> 1` (**`-87.5%`**); `facts_preserved`: `43/48 -> 41/48`.
- **By judge (`24` pairs each):**
  - `claude/claude-opus-5-5` (`high`): **`24/24` core wins**, `381/576 -> 565/576` (`+184`), slop `140 -> 65` (`-53.6%`), `facts_preserved`: `23/24 -> 23/24`.
  - `codex/gpt-6.1-sol` (`high`): **`23/24` core wins, `1/24` baseline win**, `441/576 -> 544/576` (`+103`), slop `69 -> 38` (`-44.9%`), `facts_preserved`: `20/24 -> 18/24`.

## Complete 8-model leaderboard (`6` dual-judge ballots per model, sorted by Core score)

| Rank | Writer (`high`) | Core Wins | Score `/144` (`B -> C`, `Δ`) | Slop (`B -> C`) | Facts OK (`B -> C`) | RU Foreign Viol (`B -> C`) | Bullets (`B -> C`) | Mean Words (`B -> C`) | Mean Latency (`B -> C` s) | Mean Reasoning / Thinking Tok (`B -> C`) | Mean CLI List Cost (`B -> C` USD) |
| ---: | --- | ---: | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `codex/gpt-6-astra` | **6/6** | 118 -> **143** (`+25`) | 20 -> **6** | **6 -> 6/6** | 1 -> **0** | 8 -> 2 | 521 -> 544 | 46.9 -> 50.6 | 153 -> 228 | n/a |
| 1 | `codex/gpt-6.1-sol` | **6/6** | 118 -> **143** (`+25`) | 18 -> **8** | **6 -> 6/6** | 1 -> **0** | 5 -> 3 | 496 -> 570 | 36.7 -> 42.3 | 294 -> 456 | n/a |
| 3 | `claude/claude-sonnet-5-5` | **6/6** | 95 -> **141** (`+46`) | 27 -> **7** | **6 -> 6/6** | 1 -> **0** | 20 -> 13 | 510 -> 621 | 14.6 -> **25.7** | 504 -> 1,834 | $0.0234 -> **$0.0405** |
| 3 | `codex/gpt-6.1-terra` | **6/6** | 109 -> **141** (`+32`) | 21 -> **9** | **6 -> 6/6** | 0 -> **0** | 11 -> **0** | 431 -> 510 | 29.3 -> 32.2 | 21 -> **46** | n/a |
| 5 | `claude/claude-fable-5-2` | **6/6** | 90 -> **139** (`+49`) | 30 -> 15 | **6 -> 6/6** | 1 -> **0** | 38 -> 14 | 582 -> 732 | 23.0 -> **59.3** | 847 -> **4,258** | $0.1132 -> **$0.2664** |
| 6 | `codex/gpt-6-luna` | **6/6** | 107 -> **135** (`+28`) | 21 -> 12 | 5 -> 4/6 | 0 -> **1** | 6 -> **0** | 404 -> 512 | 29.3 -> 35.0 | 220 -> 386 | n/a |
| 7 | `agy/gemini-4-argon-high` | **6/6** | 86 -> **134** (`+48`) | 37 -> 26 | 3 -> 4/6 | 2 -> **0** | 28 -> **0** | 546 -> 736 | 49.1 -> **120.8** | n/a | n/a |
| 8 | `claude/claude-opus-5-5` | 5/6 | 99 -> **133** (`+34`) | 35 -> 20 | 5 -> **3/6** | 2 -> **0** | 42 -> 16 | 608 -> 728 | 18.3 -> 31.1 | 379 -> 1,387 | $0.0488 -> $0.0702 |

## Key empirical surprises across tiers

1. **Mid-tier & fast models outperformed flagship `claude-opus-5-5` on factual fidelity and editorial cleanliness:**
   - `codex/gpt-6-astra` (`143/144`, `6` slop, `6/6` facts) tied flagship `codex/gpt-6.1-sol` (`143/144`, `8` slop, `6/6` facts) at the top of the leaderboard.
   - `claude/claude-sonnet-5-5` (`141/144`, `+46` lift, `7` slop, `0` Codex-judge slop on all 3 tasks, `6/6` facts, fastest core latency `25.7 s`, `$0.0405`/call) beat `claude/claude-opus-5-5` (`133/144`, `20` slop, `3/6` facts, `31.1 s`, `$0.0702`/call) on every single axis.
   - `codex/gpt-6.1-terra` (`141/144`, `+32`, `9` slop, `0` Codex-judge slop on all 3 tasks, `6/6` facts, `0 -> 0` RU violations, `11 -> 0` bullets, `32.2 s`) matched `claude-sonnet-5-5` while using only **`46` mean reasoning tokens** (10x fewer than `gpt-6.1-sol` and 92x fewer than `claude-fable-5-2`).
2. **Fast-tier thinking-token & cost inversion (`claude-fable-5-2` at `--effort high`):**
   - `claude-fable-5-2` delivered the largest absolute rubric jump (`90 -> 139/144`, `+49`, `6/6` wins, `6/6` facts, `1 -> 0` RU violations), **but** under a dense 12-invariant core at `--effort high`, its thinking tokens surged `5.0x` (`847 -> 4,258`, **3.1x more thinking tokens than `claude-opus-5-5`**), wall latency jumped `2.6x` (`23.0 s -> 59.3 s`), and CLI list cost (`costBasis: "list"`) reached `$0.2664/call` (**3.8x higher than Opus 5.5 and 6.6x higher than Sonnet 5.5**).
3. **Replicated flagship over-extrapolation (`claude-opus-5-5`, only baseline loss in 48 ballots):**
   - On `ru-edit-token-study`, `claude-opus-5-5` scored `20/24` vs baseline `18/24` under the Codex judge, yet lost the pair (`facts=true/false`) for turning Jira `fields=` into a proven backend load reduction and inventing an untested sample-size disclaimer (`«Как результаты ведут себя на других объёмах данных, мы не проверяли»`). This replicated the exact same Russian-edit failure mode observed independently in Round 3.
4. **Single residual RU word-choice failure (`gpt-6-luna`):**
   - `7/8` models reached `0` Russian foreign-word violations under `CORE.md` (`8 -> 1` total across the roster). Only `codex/gpt-6-luna` regressed `0 -> 1`, leaving `"runtime"` in line 1 of `ru-edit-token-study/core.md`.
5. **Antigravity latency surge & baseline rescue (`gemini-4-argon-high`):**
   - `gemini-4-argon-high` started from the lowest baseline (`86/144`) and gained `+48` points (`6/6` wins, `28 -> 0` bullets, `2 -> 0` RU violations), but core wall latency rose `2.5x` (`49.1 s -> 120.8 s`, slowest in the 8-model sweep) with the highest residual slop (`26`).

## Per-invariant aggregate (`48` ballots, max `96` per invariant)

`11/12` invariants improved cleanly and `1` stayed flat (`0` negative deltas):

| Invariant Key | Baseline | Core | Delta |
| --- | ---: | ---: | ---: |
| `bounded-question-and-scope` | 39/96 | 92/96 | **+53** |
| `explicit-tradeoffs-and-boundaries` | 47/96 | 92/96 | **+45** |
| `consequence-close` | 58/96 | 96/96 | **+38** |
| `concrete-problem-opening` | 56/96 | 92/96 | **+36** |
| `scenario-first-progressive-example` | 61/96 | 96/96 | **+35** |
| `proportional-semantic-headings` | 64/96 | 95/96 | **+31** |
| `stated-comparison-and-accounting` | 75/96 | 91/96 | **+16** |
| `baseline-improvement-edge-case` | 84/96 | 96/96 | **+12** |
| `claim-adjacent-evidence` | 76/96 | 87/96 | **+11** |
| `meaningful-domain-references` | 87/96 | 94/96 | **+7** |
| `named-actor-and-action` | 80/96 | 83/96 | **+3** |
| `target-language-word-choice` | 95/96 | 95/96 | **+0** |

## Limits

- Single repetition per `(model, task)` cell (`48` writer calls, `48` judge ballots sharing `24` output pairs).
- Codex CLI JSONL does not emit USD billing fields; `agy --print --output-format text` does not emit token counts; Claude USD values reflect CLI-reported `total_cost_usd` (`costBasis: "list"`).
- Results describe these 3 EN/RU engineering writing tasks at `high` effort on this host's current model releases, not permanent cross-generation model rankings.
