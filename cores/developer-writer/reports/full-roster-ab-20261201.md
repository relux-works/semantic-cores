# Full 13-Model Bare-Profile A/B Roster Sweep — `developer-writer` (2026-12-01)

This report records a linear `O(N)` bare-profile blinded A/B evaluation of `cores/developer-writer/CORE.md` (`3,904` bytes, SHA-256 `0672954ec840ec2ea5ca0cb50b67ca4315e6cf9fdbb711509d58e9065c9a4aa5`) across **13 models spanning 4 harnesses**: Claude Code (`3`), Codex CLI (`4`), the full Antigravity Gemini 4 family (`5`), and a local OpenAI-compatible dense `Qwen3.8-27B` model (`1`, tested in both default thinking mode and `--local-no-think`).

## Setup & Sweep Composition

All runs evaluated the **exact same `CORE.md` SHA (`0672954ec840...`)**, the **exact same 3 benchmark tasks** (`cores/developer-writer/eval-suite.json`: `en-draft-cache`, `ru-edit-token-study`, `en-edit-modcon`), and the **exact same dual cross-family blinded judges** (`claude/claude-opus-5-5` `high` + `codex/gpt-6.1-sol` `high`, independent `crypto/rand` A/B assignment per pair, `0–2` across `12` taxonomy invariants, max `24`/ballot):

1. **Base 8-model sweep (`--roster full --live`, `48` writer calls -> `48` judge ballots, `0` errors):**
   - Claude Code (`high`): `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-fable-5-2`
   - Codex CLI (`high`): `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-luna`, `gpt-6-astra`
   - Antigravity CLI (`high`, text output mode): `gemini-4-argon-high`
2. **Antigravity Gemini 4 extension (`--roster extension --harnesses agy --live`, `24` writer calls -> `24` judge ballots, `0` errors, `--output-format json` capturing exact `thinking_tokens`):**
   - `gemini-4-neon-high` (`high`), `gemini-4-neon-xhigh` (`xhigh`), `gemini-4-carbon-high` (`high`), `gemini-4-hydrogen-high` (`high`)
3. **Local offline extension (`local/qwen3.8-27b`, `Qwen3.8-27B` Q4_K_XL dense on `llama-server --parallel 1`, serialized HTTP):**
   - **Default thinking mode (`<think>` ON, `15m` per-call cap, `6` calls):** `3/3` baseline calls completed cleanly (mean `636.5 s`, `5,255` completion tokens at ~`8.3 tok/s`); `3/3` core calls hit the `900 s` (`15m`) bounded timeout (`900,001 ms`, `900,001 ms`, `900,000 ms`) because the 12-invariant core expanded internal thinking past `>7,200` tokens. Recorded below as bounded timeout failures rather than discarded.
   - **Non-thinking mode (`--local-no-think`, `chat_template_kwargs.enable_thinking=false`, `6` calls -> `6` judge ballots, `0` errors):** completed all `3` matched A/B pairs cleanly (`106.2 s` mean core latency) and scored by both blind judges to measure real local 27B writing fidelity.

## Overall Scored Results (`78` ballots = `39` completed pairs x `2` judges)

- **Combined (13 scored models, `78` ballots):** **`74` core wins, `4` baseline wins, `0` ties** (`94.9%` win rate); total score `1,291/1,872 (69.0%) -> 1,751/1,872 (93.5%)` (**`+460`**, mean `+5.90/24` per ballot); judged slop `377 -> 221` (**`-41.4%`**); bullet lines `234 -> 59` (**`-74.8%`**); Russian foreign-word violations `16 -> 1` (**`-93.8%`**); `facts_preserved`: `69/78 -> 64/78`.
- **By judge (`39` pairs each):**
  - `claude/claude-opus-5-5` (`high`): **`38/39` core wins, `1/39` baseline win**, `595/936 -> 890/936` (`+295`), slop `248 -> 133` (`-46.4%`), `facts_preserved`: `37/39 -> 38/39`.
  - `codex/gpt-6.1-sol` (`high`): **`36/39` core wins, `3/39` baseline wins**, `696/936 -> 861/936` (`+165`), slop `129 -> 88` (`-31.8%`), `facts_preserved`: `32/39 -> 26/39`.
- **Sweep subtotals:** Base 8 models: `47/48` core wins (`822 -> 1,109/1,152`, `+287`); Antigravity 4-model extension: `22/24` core wins (`387 -> 542/576`, `+155`, `60 -> 0` bullets, `5 -> 0` RU violations); Local `qwen3.8-27b` (`no-think`): `5/6` core wins (`82 -> 100/144`, `+18`, `3 -> 0` RU violations).

## Complete 13-Model Leaderboard (`6` dual-judge ballots per model, sorted by Core score)

| Rank | Writer (Effort / Mode) | Core Wins | Score `/144` (`B -> C`, `Δ`) | Slop (`B -> C`) | Facts OK (`B -> C`) | RU Foreign Viol (`B -> C`) | Bullets (`B -> C`) | Mean Words (`B -> C`) | Mean Latency (`B -> C` s) | Mean Reasoning / Thinking Tok (`B -> C`) | Mean CLI List Cost (`B -> C` USD) |
| ---: | --- | ---: | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `codex/gpt-6-astra` (`high`) | **6/6** | 118 -> **143** (`+25`) | 20 -> **6** | **6 -> 6/6** | 1 -> **0** | 8 -> 2 | 521 -> 544 | 46.9 -> 50.6 | 153 -> 228 | n/a |
| 1 | `codex/gpt-6.1-sol` (`high`) | **6/6** | 118 -> **143** (`+25`) | 18 -> **8** | **6 -> 6/6** | 1 -> **0** | 5 -> 3 | 496 -> 570 | 36.7 -> 42.3 | 294 -> 456 | n/a |
| 3 | `claude/claude-sonnet-5-5` (`high`) | **6/6** | 95 -> **141** (`+46`) | 27 -> **7** | **6 -> 6/6** | 1 -> **0** | 20 -> 13 | 510 -> 621 | 14.6 -> **25.7** | 504 -> 1,834 | $0.0234 -> **$0.0405** |
| 3 | `codex/gpt-6.1-terra` (`high`) | **6/6** | 109 -> **141** (`+32`) | 21 -> **9** | **6 -> 6/6** | 0 -> **0** | 11 -> **0** | 431 -> 510 | 29.3 -> 32.2 | 21 -> **46** | n/a |
| 5 | `claude/claude-fable-5-2` (`high`) | **6/6** | 90 -> **139** (`+49`) | 30 -> 15 | **6 -> 6/6** | 1 -> **0** | 38 -> 14 | 582 -> 732 | 23.0 -> **59.3** | 847 -> **4,258** | $0.1132 -> **$0.2664** |
| 6 | `agy/gemini-4-neon-high` (`high`) | **6/6** | 98 -> **137** (`+39`) | 31 -> 21 | **6 -> 6/6** | 1 -> **0** | 14 -> **0** | 527 -> 705 | 58.3 -> 138.3 | 4,730 -> 12,386 | n/a |
| 7 | `codex/gpt-6-luna` (`high`) | **6/6** | 107 -> **135** (`+28`) | 21 -> 12 | 5 -> 4/6 | 0 -> **1** | 6 -> **0** | 404 -> 512 | 29.3 -> 35.0 | 220 -> 386 | n/a |
| 7 | `agy/gemini-4-carbon-high` (`high`) | **6/6** | 97 -> **135** (`+38`) | 34 -> 20 | 6 -> 5/6 | 2 -> **0** | 17 -> **0** | 544 -> 699 | 254.9 -> **456.1** | 16,116 -> **29,925** | n/a |
| 7 | `agy/gemini-4-neon-xhigh` (`xhigh`) | 5/6 | 97 -> **135** (`+38`) | 32 -> 23 | 6 -> 5/6 | 1 -> **0** | 17 -> **0** | 533 -> **844** | 140.3 -> **310.0** | 13,282 -> **31,926** | n/a |
| 7 | `agy/gemini-4-hydrogen-high` (`high`) | 5/6 | 95 -> **135** (`+40`) | 34 -> 22 | 5 -> **3/6** | 1 -> **0** | 12 -> **0** | 469 -> 624 | 27.4 -> **51.4** | 3,345 -> 8,004 | n/a |
| 11 | `agy/gemini-4-argon-high` (`high`) | **6/6** | 86 -> **134** (`+48`) | 37 -> 26 | 3 -> 4/6 | 2 -> **0** | 28 -> **0** | 546 -> 736 | 49.1 -> 120.8 | n/a (text mode) | n/a |
| 12 | `claude/claude-opus-5-5` (`high`) | 5/6 | 99 -> **133** (`+34`) | 35 -> 20 | 5 -> **3/6** | 2 -> **0** | 42 -> 16 | 608 -> 728 | 18.3 -> 31.1 | 379 -> 1,387 | $0.0488 -> $0.0702 |
| 13 | `local/qwen3.8-27b` (`no-think`) | 5/6 | 82 -> **100** (`+18`) | 37 -> 32 | 3 -> 4/6 | 3 -> **0** | 16 -> 11 | 596 -> **521** | 113.9 -> **106.2** | 0 -> 0 | $0 (local) |

### Local Default-Thinking Bounded Failure Record (`local/qwen3.8-27b`, `<think>` ON)

| Task | Baseline Outcome | Core Outcome (`15m` / `900 s` Cap) | Diagnosis |
| --- | --- | --- | --- |
| `en-draft-cache` | OK (`657.5 s`, `5,670` out tok, `16,253` reasoning chars) | **TIMEOUT** (`900,001 ms`, `context deadline exceeded`) | `<think>` expanded past `>7,200` tokens (~`8 tok/s`) under 12 invariants |
| `ru-edit-token-study` | OK (`685.4 s`, `5,477` out tok, `24,637` reasoning chars) | **TIMEOUT** (`900,001 ms`, `context deadline exceeded`) | Same thinking-budget overflow on dense 27B Q4_K_XL |
| `en-edit-modcon` | OK (`566.5 s`, `4,617` out tok, `12,434` reasoning chars) | **TIMEOUT** (`900,000 ms`, `context deadline exceeded`) | Same thinking-budget overflow; resolved cleanly by `--local-no-think` |

## Key Empirical Surprises Across All 13 Models

1. **Mid-tier models beat flagships on editorial cleanliness and factual fidelity:**
   - `codex/gpt-6-astra` (`143/144`, `6` slop, `6/6` facts, `228` reasoning tok) tied flagship `codex/gpt-6.1-sol` (`143/144`, `8` slop, `6/6` facts, `456` reasoning tok) at #1.
   - `claude/claude-sonnet-5-5` (`141/144`, `+46` lift, `7` slop, `0` Codex-judge slop across all 3 tasks, `6/6` facts, fastest core wall time `25.7 s`, `$0.0405` list cost) beat `claude/claude-opus-5-5` (`133/144`, `20` slop, `3/6` facts, `31.1 s`, `$0.0702`) on every single metric.
   - `codex/gpt-6.1-terra` (`141/144`, `9` slop, `0` Codex-judge slop, `6/6` facts, `11 -> 0` bullets, `32.2 s`) achieved parity with `claude-sonnet-5-5` using only **`46` mean reasoning tokens** (10x fewer than `gpt-6.1-sol`, 92x fewer than `claude-fable-5-2`, and 694x fewer than `gemini-4-neon-xhigh`).
2. **More thinking tokens actively hurt quality inside Antigravity Gemini 4:**
   - `agy/gemini-4-neon-high` (`high`) was the strongest Gemini 4 tier: **`137/144`**, **`6/6` wins**, **`6/6` facts OK** (the only Gemini 4 model without factual drift), `0` bullets, `0` RU violations, `138.3 s`, `12,386` thinking tokens.
   - Pushing the same model to `xhigh` (`agy/gemini-4-neon-xhigh`) multiplied thinking tokens **2.6x** (`12,386 -> 31,926`) and wall time **2.2x** (`138.3 s -> 310.0 s`) while inflating article length `+58%` (`533 -> 844` words) and **dropping** score (`137 -> 135`), wins (`6/6 -> 5/6`), and factual fidelity (`6/6 -> 5/6`, losing `ru-edit-token-study` under the Codex judge due to unsupported provenance extrapolation).
   - `agy/gemini-4-carbon-high` burned **`29,925` thinking tokens** and **`456.1 s` (7.6 minutes per article)** for `135/144` (`6/6` wins, `5/6` facts, `20` slop) — `3.3x` slower than `neon-high` for two fewer points.
   - `agy/gemini-4-hydrogen-high` was the fastest Gemini 4 model (`51.4 s`, `8,004` thinking tokens, `135/144`, `+40` lift, `0` bullets, `0` RU violations), but dropped to `3/6` facts preserved under Codex judging for adding unsupported boundary disclaimers.
   - Across the 4 JSON-instrumented Gemini 4 models, all four hit `0` bullet lines (`60 -> 0`) and `0` RU foreign-word violations (`5 -> 0`), **but** regressed on `named-actor-and-action` (`46 -> 34`, `-12`) as they added abstract boundary phrasing.
3. **Fast-tier thinking-token & cost inversion (`claude-fable-5-2` at `--effort high`):**
   - `claude-fable-5-2` posted the largest rubric jump (`90 -> 139/144`, `+49`, `6/6` wins, `6/6` facts), **but** its thinking tokens surged `5.0x` (`847 -> 4,258`, `3.1x` more than `claude-opus-5-5`) and CLI list cost reached `$0.2664/call` (`3.8x` higher than Opus 5.5 and `6.6x` higher than Sonnet 5.5).
4. **Shared factual-drift failure mode across over-eager models (`claude-opus-5-5`, `gemini-4-hydrogen-high`, `gemini-4-neon-xhigh`, `gemini-4-carbon-high`):**
   - Every cloud baseline win (`3/3` under Codex judge: `claude-opus-5-5`, `gemini-4-neon-xhigh`, and `gemini-4-hydrogen-high`, all on `ru-edit-token-study`) had the exact same mechanism: over-applying the evidence-boundary invariant by fabricating unsupported "we did not measure X" disclaimers or strengthening conditional adapter claims.
5. **Local dense 27B offline viability (`local/qwen3.8-27b` Q4_K_XL on `llama-server`):**
   - With default `<think>` enabled at ~`8.3 tok/s`, `CORE.md` triggered `3/3` bounded timeouts (`>900 s`) where baseline completed in `636.5 s` (`5,255` output tok).
   - With `--local-no-think` (`enable_thinking=false`), `qwen3.8-27b` finished `6/6` calls cleanly (`106.2 s` mean core latency, faster than its `113.9 s` baseline), won **`5/6`** blind comparisons (`82 -> 100/144`, `+18`), eliminated all `3/3` Russian foreign-word violations (`"runtime"`, `"pipeline"`, `"Schema"` -> `0`), and lifted openings (`3 -> 9`), consequence closes (`1 -> 7`), and headings (`4 -> 9`).
   - However, a `33`–`43` point gap remains between local 27B (`100/144`, `32` slop) and cloud models (`133`–`143/144`, `6`–`26` slop), and on `ru-edit-token-study` under Claude it lost `11/24` vs `11/24` because it pruned intro/outro fluff without deeply rewriting the body.
6. **Near-complete RU word-choice cleanup (`16 -> 1`, `-93.8%`):**
   - `12/13` scored models hit `0` Russian foreign-word violations under `CORE.md` (including all 5 Gemini 4 models and local `qwen3.8-27b`). Only `codex/gpt-6-luna` regressed `0 -> 1` (leaving `"runtime"` on line 1).

## Per-Invariant Aggregate (`78` ballots across 13 models, max `156` per invariant)

`11/12` invariants improved cleanly; `1` (`named-actor-and-action`) dipped `-8` due entirely to the `-12` Gemini 4 extension regression (`+4` across the other 9 models):

| Invariant Key | Baseline | Core | Delta |
| --- | ---: | ---: | ---: |
| `bounded-question-and-scope` | 58/156 | 144/156 | **+86** |
| `explicit-tradeoffs-and-boundaries` | 76/156 | 145/156 | **+69** |
| `consequence-close` | 87/156 | 151/156 | **+64** |
| `concrete-problem-opening` | 88/156 | 148/156 | **+60** |
| `proportional-semantic-headings` | 95/156 | 151/156 | **+56** |
| `scenario-first-progressive-example` | 99/156 | 150/156 | **+51** |
| `stated-comparison-and-accounting` | 119/156 | 145/156 | **+26** |
| `baseline-improvement-edge-case` | 136/156 | 155/156 | **+19** |
| `meaningful-domain-references` | 133/156 | 151/156 | **+18** |
| `claim-adjacent-evidence` | 118/156 | 133/156 | **+15** |
| `target-language-word-choice` | 148/156 | 152/156 | **+4** |
| `named-actor-and-action` | 134/156 | 126/156 | **-8** |

## Limits

- Single repetition per `(model, task)` cell (`78` scored writer calls across `39` pairs plus `6` default-thinking local calls recording `3/3` bounded core timeouts; `78` judge ballots sharing `39` output pairs).
- The 13-model leaderboard merges three runs executed on the same day against identical `CORE.md` bytes (`0672954ec840`), identical tasks, and identical dual blind judges: the 8-model base sweep (`agy` in text mode, so `gemini-4-argon-high` thinking tokens are `n/a`), the 4-model Antigravity JSON extension, and the local `qwen3.8-27b` extension (default thinking + `--local-no-think`).
- Codex CLI JSONL and Antigravity CLI JSON do not emit USD billing fields; Claude USD values reflect CLI-reported `total_cost_usd` (`costBasis: "list"`).
- Local `qwen3.8-27b` throughput (`~8.3 tok/s`) reflects single-stream `llama-server --parallel 1` serving `Q4_K_XL` dense weights on local workstation hardware; faster GPUs or MoE checkpoints will shift latency thresholds, though the relative thinking-expansion multiplier still applies.
