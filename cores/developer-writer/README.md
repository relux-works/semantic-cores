# `developer-writer` Semantic Core

Behavioral core for technical articles and engineering write-ups (`cores/developer-writer/CORE.md`, `3,904 / 4,096` bytes, `12` plain-language invariants, zero contract IDs).

- **Runtime plane:** [`CORE.md`](CORE.md) — loaded into writer system/agent context via `semcore runtime --core developer-writer` or `agents/skills/semantic-core-developer-writer/SKILL.md`.
- **Eval plane:** [`taxonomy.json`](taxonomy.json), [`word-choice.json`](word-choice.json), [`eval-suite.json`](eval-suite.json), [`cases/`](cases/), and [`reports/`](reports/) — never loaded into default writer prompts.

## Model Selection Matrix

Grounded in the unified 13-model bare-profile blinded A/B leaderboard ([`reports/full-roster-ab-20261201.md`](reports/full-roster-ab-20261201.md), `78` dual cross-family judge ballots across `claude-opus-5-5` and `gpt-6.1-sol` on identical `CORE.md` SHA `0672954ec840`):

| Tier | Recommended Models | Evidence Summary (`6` ballots / model) | Practical Caveat |
| --- | --- | --- | --- |
| **Max Quality** | `codex/gpt-6-astra`, `codex/gpt-6.1-sol` (`high`) | Tied #1 at **143/144** (`6/6` wins, `6/6` facts OK, `6`–`8` slop, `0` RU violations, `42`–`51 s`) | `gpt-6-astra` matched flagship `gpt-6.1-sol` with slightly lower slop (`6` vs `8`) and half the reasoning tokens (`228` vs `456`). |
| **Best Value Parity** | `claude/claude-sonnet-5-5`, `codex/gpt-6.1-terra` (`high`) | Tied #3 at **141/144** (`6/6` wins, `6/6` facts OK, `7`–`9` slop, `0` Codex-judge slop, `0` RU violations) | `claude-sonnet-5-5` was fastest overall (`25.7 s`, `$0.0405` list cost) and beat `claude-opus-5-5` (`133/144`, `3/6` facts) on every metric. |
| **Speed & Low Reasoning Budget** | `codex/gpt-6.1-terra` (`high`), `agy/gemini-4-hydrogen-high` (`high`) | `gpt-6.1-terra`: **141/144**, `32.2 s`, **`46` mean reasoning tok** (`11 -> 0` bullets). `gemini-4-hydrogen-high`: **135/144**, `51.4 s` (2.7x faster than `neon-high`) | Avoid `claude-fable-5-2` at `--effort high` (`4,258` thinking tok, `$0.2664` list cost) and `gemini-4-neon-xhigh` (`31,926` thinking tok, `310 s`, worse than `neon-high`). `hydrogen-high` needs a strict fact-check pass (`3/6` facts OK). |
| **Antigravity Best Fit** | `agy/gemini-4-neon-high` (`high`) | **137/144** (`6/6` wins, **`6/6` facts OK**, `0` bullets, `0` RU violations, `138.3 s`, `12,386` thinking tok) | Only Gemini 4 tier with `6/6` factual fidelity; `neon-xhigh` (`310 s`) and `carbon-high` (`456 s`) burn `2.4x–2.6x` more thinking tokens for lower scores (`135/144`). |
| **Local Offline** | `local/qwen3.8-27b` (`Q4_K_XL` dense via `llama-server`, **`enable_thinking=false`**) | **100/144** (`5/6` wins, `+18` over baseline, `3 -> 0` RU violations, `106.2 s` mean core latency, `0` API cost) | **Must disable `<think>`** (`--local-no-think`): default thinking mode completed `3/3` baselines (`636.5 s`) but timed out on `3/3` core arms (`>900 s`). Treat local 27B output as a structured first draft (`33`–`43` pts behind cloud tiers), not final copy. |

## Verification & Evaluation Commands

```bash
# Run deterministic offline gates on developer-writer
go run ./cmd/semcore check --project . --core developer-writer

# Gate a Russian technical draft for gratuitous foreign words
go run ./cmd/semcore gate-word-choice path/to/draft.ru.md --language ru

# Dry-run the 13-model bare-profile suite (add --live to invoke models)
go run ./cmd/semcore eval run --suite cores/developer-writer/eval-suite.json \
  --roster full13 --local-url http://127.0.0.1:8099/v1/chat/completions \
  --local-no-think --continue-on-error --out /tmp/semcore-full13 --core developer-writer
```

## Reports

- [`reports/full-roster-ab-20261201.md`](reports/full-roster-ab-20261201.md) — unified 13-model bare-profile A/B leaderboard (`78` dual-judge ballots + `3/3` local default-thinking timeout record).
- [`reports/bare-profile-ab-20261130.md`](reports/bare-profile-ab-20261130.md) — Round 1–3 iterative refinement record (`17/18` core wins on 3 flagship harnesses).
- [`reports/marker-diagnostics-20261201.md`](reports/marker-diagnostics-20261201.md) — matched three-arm `[DW-01..DW-12]` eval-only diagnostic marker study.
- [`reports/coverage.json`](reports/coverage.json) — deterministic resolver coverage matrix (`12/12` invariants).
