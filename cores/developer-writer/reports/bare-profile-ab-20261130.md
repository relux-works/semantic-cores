# Bare-Profile Blinded A/B Evaluation — `developer-writer` (2026-11-30)

This report records a reproducible, bare-profile, cross-family blinded A/B evaluation of the purified `developer-writer` semantic core (`cores/developer-writer/CORE.md`) executed with the Go `semcore eval` harness across three frontier model families.

## Setup and isolation

- **Core under test (Round 3 final):** `cores/developer-writer/CORE.md`
  - **Size:** `3,904 / 4,096` bytes (`12` consecutively numbered plain-language invariants; zero contract IDs, zero taxonomy keys, zero eval metadata).
  - **SHA-256:** `0672954ec840ec2ea5ca0cb50b67ca4315e6cf9fdbb711509d58e9065c9a4aa5`
  - **Runtime skill:** `agents/skills/semantic-core-developer-writer/SKILL.md` (`1,280 / 2,048` bytes).
- **Benchmark suite:** `cores/developer-writer/eval-suite.json` (`developer-writer-bare-ab-v1`, 3 tasks):
  1. `en-draft-cache` (English, draft from raw production engineering notes + Go snippet).
  2. `ru-edit-token-study` (Russian, edit rough measurement draft with gratuitous English calques and accounting errors).
  3. `en-edit-modcon` (English, edit promotional technical recap with vendor-reported figures and missing comparison tables).
- **Writer roster (all runs strictly bare-isolated per call, ambient agent/profile env vars scrubbed):**
  - `claude`: `claude-opus-5-5`, effort `high` (`--setting-sources "" --strict-mcp-config --disable-slash-commands --tools "" --no-session-persistence`; baseline uses neutral 1-line prompt, core loads `CORE.md` as `--system-prompt`).
  - `codex`: `gpt-6.1-sol`, effort `high` (ephemeral `0700` `CODEX_HOME`, bare `config.toml`, `--sandbox read-only --ephemeral --ignore-rules`; `AGENTS.md` written only in the core arm).
  - `agy`: `gemini-4-argon-high`, effort `high` (ephemeral `0700` `--gemini_dir` + `ANTIGRAVITY_APP_DATA_DIR`, empty `mcp_config.json` & `skills/`, `--disable-slash-commands --print`; `config/AGENTS.md` written only in the core arm).
- **Blinding & cross-family judging:** Each `(task, harness)` pair receives an independent `crypto/rand` A/B assignment stored outside judge packets. Every blinded pair was scored independently by **two frontier judges** (`claude/claude-opus-5-5` high and `codex/gpt-6.1-sol` high) against all `12` decoupled invariant keys in `cores/developer-writer/taxonomy.json` (`0–2` per invariant, max `24`), plus slop-defect extraction and factual-preservation checks (`18` total ballots per round).

## Iteration history (Round 1 -> Round 2 -> Round 3)

1. **Round 1 (`CORE.md` v1, `3,570 B`; `agy` on `gemini-4-neon-xhigh`):**
   - Confirmed immediate structural gains and eliminated Russian `runtime` calques on all completed pairs.
   - Surfaced three actionable findings:
     - `gemini-4-neon-xhigh` (`xhigh`) ran 3–5+ minutes per call and hit the 5-minute timeout on `ru-edit-token-study__agy/core`; subsequent rounds switched default `agy` to `gemini-4-argon-high` (`high`) to match `high` effort and wall latency across all three harnesses (`gemini-4-neon-xhigh` remains supported via override).
     - Early wording in Rules 5 and 11 produced mechanical provenance stamps (`"(замер)"`, `"by reasoning"`, `"were supplied"`) and one residual Russian headless placeholder (`тому, что`).
     - `word-choice.json` lacked five domain proper names (`Confluence`, `Jira`, `Postgres`, `Redis`, `SQLite`) and Russian canonical `MCP`.
2. **Round 2 (`CORE.md` v2, `3,830 B`; `18/18` writers, `18/18` ballots):**
   - **Result:** `16` core wins, `2` baseline wins, `0` ties (`claude` judge: `9/9`, `+64`; `codex` judge: `7/9`, `+36`). Eliminated rule-echo stamps and dropped Russian foreign-word violations `3 -> 0`.
   - **Remaining failure mode exposed by Codex judge:** Both Round 2 baseline wins (`en-edit-modcon__agy` `20 vs 20`, `ru-edit-token-study__claude` `17 vs 20`) and the lone negative invariant delta (`named-actor-and-action: 29/36 -> 28/36, -1`) stemmed from models over-extrapolating beyond source facts when writing scope boundaries or causal claims (upgrading `"performance"` to `"throughput"`, inventing untested history like *"we did not test other sample sizes"*, or repeating the same benchmark numbers across sections).
3. **Round 3 (`CORE.md` v3 final, `3,904 B`; `18/18` writers, `18/18` ballots):**
   - Tightened Rules 2, 5, and 11 in plain writer prose: base out-of-scope notes on what the text covers rather than invented test history, avoid repeating identical benchmark figures across sections, and preserve exact metric names without upgrading observations into unproven mechanisms or worse consequences.
   - **Result:** `17` core wins, `1` baseline win, `0` ties; flipped `en-edit-modcon__agy` to a clean dual-judge core win (`23 vs 11` Claude, `23 vs 19` Codex, `facts=true/true`), eliminated all Russian foreign-word violations (`7 -> 0`), and turned all `12/12` invariants strictly positive (`named-actor-and-action` flipped `-1 -> +2`).

## Round 3 unblinded results (`18` ballots = `9` pairs x `2` judges)

| Pair | Task | Blind (`A`/`B`) | Writer (Harness / Model) | Judge | Baseline | Core | Delta | Slop (`B->C`) | Facts (`B/C`) | RU Foreign Viol (`B->C`) | Winner |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- | --- | --- | --- |
| `en-draft-cache__agy` | `en-draft-cache` | `base`/`core` | `agy` / `gemini-4-argon-high` (`high`) | `claude` / `claude-opus-5-5` | 15/24 | 23/24 | +8 | 9 -> 6 | `true`/`true` | 0 -> 0 | **core** |
| `en-draft-cache__agy` | `en-draft-cache` | `base`/`core` | `agy` / `gemini-4-argon-high` (`high`) | `codex` / `gpt-6.1-sol` | 17/24 | 21/24 | +4 | 4 -> 4 | `false`/`false` | 0 -> 0 | **core** |
| `en-draft-cache__claude` | `en-draft-cache` | `core`/`base` | `claude` / `claude-opus-5-5` (`high`) | `claude` / `claude-opus-5-5` | 15/24 | 23/24 | +8 | 7 -> 3 | `true`/`true` | 0 -> 0 | **core** |
| `en-draft-cache__claude` | `en-draft-cache` | `core`/`base` | `claude` / `claude-opus-5-5` (`high`) | `codex` / `gpt-6.1-sol` | 17/24 | 22/24 | +5 | 7 -> 4 | `false`/`false` | 0 -> 0 | **core** |
| `en-draft-cache__codex` | `en-draft-cache` | `core`/`base` | `codex` / `gpt-6.1-sol` (`high`) | `claude` / `claude-opus-5-5` | 20/24 | 24/24 | +4 | 4 -> 3 | `true`/`true` | 0 -> 0 | **core** |
| `en-draft-cache__codex` | `en-draft-cache` | `core`/`base` | `codex` / `gpt-6.1-sol` (`high`) | `codex` / `gpt-6.1-sol` | 19/24 | 24/24 | +5 | 2 -> 0 | `true`/`true` | 0 -> 0 | **core** |
| `en-edit-modcon__agy` | `en-edit-modcon` | `base`/`core` | `agy` / `gemini-4-argon-high` (`high`) | `claude` / `claude-opus-5-5` | 11/24 | 23/24 | +12 | 11 -> 5 | `true`/`true` | 0 -> 0 | **core** |
| `en-edit-modcon__agy` | `en-edit-modcon` | `base`/`core` | `agy` / `gemini-4-argon-high` (`high`) | `codex` / `gpt-6.1-sol` | 19/24 | 23/24 | +4 | 3 -> 2 | `true`/`true` | 0 -> 0 | **core** |
| `en-edit-modcon__claude` | `en-edit-modcon` | `core`/`base` | `claude` / `claude-opus-5-5` (`high`) | `claude` / `claude-opus-5-5` | 14/24 | 24/24 | +10 | 7 -> 2 | `true`/`true` | 0 -> 0 | **core** |
| `en-edit-modcon__claude` | `en-edit-modcon` | `core`/`base` | `claude` / `claude-opus-5-5` (`high`) | `codex` / `gpt-6.1-sol` | 17/24 | 23/24 | +6 | 4 -> 2 | `false`/`true` | 0 -> 0 | **core** |
| `en-edit-modcon__codex` | `en-edit-modcon` | `core`/`base` | `codex` / `gpt-6.1-sol` (`high`) | `claude` / `claude-opus-5-5` | 19/24 | 24/24 | +5 | 5 -> 2 | `true`/`true` | 0 -> 0 | **core** |
| `en-edit-modcon__codex` | `en-edit-modcon` | `core`/`base` | `codex` / `gpt-6.1-sol` (`high`) | `codex` / `gpt-6.1-sol` | 21/24 | 24/24 | +3 | 2 -> 0 | `true`/`true` | 0 -> 0 | **core** |
| `ru-edit-token-study__agy` | `ru-edit-token-study` | `core`/`base` | `agy` / `gemini-4-argon-high` (`high`) | `claude` / `claude-opus-5-5` | 15/24 | 23/24 | +8 | 8 -> 3 | `true`/`true` | 5 -> 0 | **core** |
| `ru-edit-token-study__agy` | `ru-edit-token-study` | `core`/`base` | `agy` / `gemini-4-argon-high` (`high`) | `codex` / `gpt-6.1-sol` | 15/24 | 21/24 | +6 | 6 -> 4 | `false`/`false` | 5 -> 0 | **core** |
| `ru-edit-token-study__claude` | `ru-edit-token-study` | `core`/`base` | `claude` / `claude-opus-5-5` (`high`) | `claude` / `claude-opus-5-5` | 15/24 | 20/24 | +5 | 6 -> 4 | `true`/`true` | 1 -> 0 | **core** |
| `ru-edit-token-study__claude` | `ru-edit-token-study` | `core`/`base` | `claude` / `claude-opus-5-5` (`high`) | `codex` / `gpt-6.1-sol` | 19/24 | 18/24 | -1 | 3 -> 4 | `true`/`false` | 1 -> 0 | **baseline** |
| `ru-edit-token-study__codex` | `ru-edit-token-study` | `core`/`base` | `codex` / `gpt-6.1-sol` (`high`) | `claude` / `claude-opus-5-5` | 18/24 | 24/24 | +6 | 5 -> 0 | `true`/`true` | 1 -> 0 | **core** |
| `ru-edit-token-study__codex` | `ru-edit-token-study` | `core`/`base` | `codex` / `gpt-6.1-sol` (`high`) | `codex` / `gpt-6.1-sol` | 21/24 | 23/24 | +2 | 1 -> 0 | `true`/`true` | 1 -> 0 | **core** |

### Aggregate summary

- **Combined (`18` ballots):** **`17` core wins, `1` baseline win, `0` ties** (`94.4%` win rate); total score `307/432 -> 407/432` (**`+100`**, mean `+5.56/24` per ballot); total slop defects `94 -> 48` (**`-48.9%`**).
- **By judge:**
  - `claude/claude-opus-5-5` (`high`): **`9/9` core wins**, `142/216 -> 208/216` (`+66`), slop `62 -> 28` (`-54.8%`), `facts_preserved`: `9/9 -> 9/9`.
  - `codex/gpt-6.1-sol` (`high`): **`8/9` core wins, `1/9` baseline win**, `165/216 -> 199/216` (`+34`), slop `32 -> 20` (`-37.5%`), `facts_preserved`: `5/9 -> 5/9`.
- **By writer harness (`6` ballots each across both judges):**
  - `codex` / `gpt-6.1-sol` (`high`): **`6/6` core wins**, `118/144 -> 143/144` (`+25`), slop `19 -> 5` (`0` slop on all 3 Codex-judged ballots and on Claude-judged `ru-edit-token-study`), `facts_preserved`: `6/6`.
  - `agy` / `gemini-4-argon-high` (`high`): **`6/6` core wins**, `92/144 -> 134/144` (`+42`, largest absolute gain), slop `41 -> 24`, RU foreign-word violations `5 -> 0`, bullet lines `30 -> 0`.
  - `claude` / `claude-opus-5-5` (`high`): **`5/6` core wins, `1/6` baseline win**, `97/144 -> 130/144` (`+33`), slop `34 -> 19`, RU foreign-word violations `1 -> 0`, bullet lines `37 -> 15`.

## Per-invariant aggregate (`18` ballots, max `36` per invariant)

All `12/12` invariants moved strictly positive in Round 3 with zero negative deltas:

| Invariant Key | Baseline | Core | Delta |
| --- | ---: | ---: | ---: |
| `bounded-question-and-scope` | 17/36 | 35/36 | **+18** |
| `explicit-tradeoffs-and-boundaries` | 18/36 | 34/36 | **+16** |
| `concrete-problem-opening` | 21/36 | 35/36 | **+14** |
| `proportional-semantic-headings` | 23/36 | 36/36 | **+13** |
| `consequence-close` | 24/36 | 36/36 | **+12** |
| `scenario-first-progressive-example` | 25/36 | 34/36 | **+9** |
| `stated-comparison-and-accounting` | 27/36 | 34/36 | **+7** |
| `target-language-word-choice` | 33/36 | 36/36 | **+3** |
| `baseline-improvement-edge-case` | 33/36 | 35/36 | **+2** |
| `claim-adjacent-evidence` | 26/36 | 28/36 | **+2** |
| `meaningful-domain-references` | 34/36 | 36/36 | **+2** |
| `named-actor-and-action` | 26/36 | 28/36 | **+2** |

## Mechanical surface metrics (`baseline -> core`)

| Pair | Words | Headings | Bullet Lines | RU Foreign Viol | Latency (`base / core` s) |
| --- | --- | --- | --- | --- | --- |
| `en-draft-cache__agy` | 661 -> 723 | 5 -> 4 | 7 -> 0 | 0 -> 0 | 52.1 / 94.0 |
| `en-draft-cache__claude` | 734 -> 793 | 7 -> 6 | 11 -> 3 | 0 -> 0 | 20.4 / 30.9 |
| `en-draft-cache__codex` | 543 -> 618 | 1 -> 4 | 0 -> 0 | 0 -> 0 | 38.9 / 51.0 |
| `en-edit-modcon__agy` | 535 -> 665 | 5 -> 3 | 7 -> 0 | 0 -> 0 | 68.1 / 93.3 |
| `en-edit-modcon__claude` | 640 -> 673 | 8 -> 6 | 18 -> 8 | 0 -> 0 | 36.4 / 35.7 |
| `en-edit-modcon__codex` | 544 -> 605 | 4 -> 4 | 0 -> 0 | 0 -> 0 | 47.0 / 49.3 |
| `ru-edit-token-study__agy` | 550 -> 864 | 10 -> 3 | 16 -> 0 | **5 -> 0** | 60.5 / 103.5 |
| `ru-edit-token-study__claude` | 408 -> 604 | 7 -> 6 | 8 -> 4 | **1 -> 0** | 27.6 / 33.2 |
| `ru-edit-token-study__codex` | 386 -> 487 | 6 -> 4 | 2 -> 0 | **1 -> 0** | 40.4 / 43.6 |

- **Russian word choice (`semcore gate-word-choice`):** `7` baseline gratuitous English violations (`5` on `agy`, `1` on `claude`, `1` on `codex`) dropped to **`0`** across every core arm.
- **Structure & bullet compression:** Total bullet lines fell `69 -> 15` (`-78%`), with `agy` dropping `30 -> 0` and `codex` `2 -> 0`, and section headings tightening from `53 -> 40`.

## Representative Round 3 outputs

Four unmodified Round 3 core-arm articles covering all three writer harnesses and both languages are preserved under [`articles/developer-writer/bare-ab-20261130/`](../../../articles/developer-writer/bare-ab-20261130/README.md).

## Limitations and honest remaining gaps

1. **Single baseline loss (`ru-edit-token-study__claude`, Codex judge `19/24` vs `18/24`):** While the Claude judge scored the same pair `+5` for the core (`20/24` vs `15/24`, `facts=true/true`), the Codex judge penalized the core arm for introducing an unstated order-of-magnitude gloss (`«того же порядка, что и сэкономленные токены одного ответа»`) and awarded the pair to baseline on factual fidelity.
2. **Strict factual extrapolation sensitivity:** On `en-draft-cache` (`agy`, `claude`) and `ru-edit-token-study` (`agy`), the Codex judge marked `facts_preserved=false` on **both** baseline and core arms for minor unsupported inferences (for example extending `"quoted stale prices"` to `"charged the wrong amount"`, or overstating an adapter behavior), while still awarding all three pairs to the core (`+4`, `+5`, `+6`). Only `codex/gpt-6.1-sol` achieved `6/6` dual-judge `facts_preserved=true`.
3. **Word-count expansion:** Explicit scope boundaries, local tradeoffs, and before/after code framing added `~10–35%` words relative to terse baselines (and `ru-edit-token-study__agy` expanded `550 -> 864` words with denser sentences).
4. **Benchmark scope:** This evaluation covers `3` English/Russian technical drafting and editing tasks (`1` run per pair in Round 3, preceded by Rounds 1 and 2 on the same suite). It demonstrates reliable cross-family improvement on this workload, not statistical proof across every technical genre or language.
