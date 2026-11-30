# Bare-Profile Strong-Model A/B Evaluation (`semcore eval`)

This document specifies the practical, executable evaluation methodology that supersedes the defunct 144-vector `docs/protocol.md` and the v27 mutation harness.

## 1. Two-tier verification

1. **Tier 1 — Fast deterministic offline gates (`go run ./cmd/semcore check`):**
   - Runs in `< 2s` with zero model calls.
   - Enforces runtime-plane cleanliness and strict budgets: `cores/<core>/CORE.md <= 4096 bytes`, `agents/skills/semantic-core-<core>/SKILL.md <= 2048 bytes`, zero contract IDs or eval-harness metadata in runtime files, and zero eval-protocol files inside runtime skill directories.
   - Enforces decoupled taxonomy descriptions (`<= 300` runes), 1:1 invariant-count parity between `CORE.md` and `taxonomy.json`, positive and negative case controls on every invariant, contrastive sample integrity (`gate-case-samples`), word-choice rules (`gate-word-choice`), writer package byte parity (`gate-profiles`), and pinned fixture SHA-256 hashes (`verify-fixtures`).

2. **Tier 2 — Isolated bare-profile A/B evaluation (`semcore eval`):**
   - **Explicit opt-in only:** `--live` is required to invoke provider CLIs; the default mode performs a full offline isolation dry-run (directory creation, arm parity, env scrubbing, teardown) with zero model calls.
   - **Zero contamination (bare isolated profiles):**
     - Runs in a fresh `0700` temporary `work/` directory outside `$HOME` and outside any Git repository (so no project `AGENTS.md` or `CLAUDE.md` is walked).
     - Scrubs all ambient session variables (`ANTIGRAVITY_*`, `ARCHON_*`, `CURATOR_*`, `CLAUDE_*`, `CODEX_*`, `GEMINI_*`).
     - Never mutates global operator configs (`~/.claude`, `~/.codex`, `~/.gemini`, `~/.archon`, or `archon profile list`).
     - **Claude Code (`claude`):** `--print --output-format json --setting-sources "" --strict-mcp-config --disable-slash-commands --tools "" --no-session-persistence --system-prompt <base [+ CORE.md]>`.
     - **Codex CLI (`codex`):** ephemeral `CODEX_HOME` (`0700`) containing only a read-only `auth.json` symlink (never read, copied, logged, or hashed; unlinked on teardown), bare `config.toml` (`memories = false`, `multi_agent = false`), and `AGENTS.md` written **only** in the `core` arm. Invoked with `codex exec --skip-git-repo-check --sandbox read-only --ephemeral --ignore-rules`.
     - **Antigravity CLI (`agy`):** ephemeral `--gemini_dir` (`0700`) + isolated `ANTIGRAVITY_APP_DATA_DIR` (`0700`), empty `mcp_config.json` and `skills/`, and `config/AGENTS.md` written **only** in the `core` arm. Invoked with `--disable-slash-commands --output-format text --print`.

## 2. Matched arms & strong current-gen roster

Every task runs two matched arms per harness:
- **`baseline`:** bare isolated profile with task prompt + source facts only (no core).
- **`core`:** identical bare isolated profile with **only** `cores/<core>/CORE.md` loaded as root/system instructions (zero eval IDs, zero taxonomy metadata).

Only current-generation strong models are admitted so evaluation measures genuine core efficacy rather than weak-model noise:

| Harness | Default Model | Effort | Rationale |
| --- | --- | --- | --- |
| `claude` | `claude-opus-5-5` | `high` (or `xhigh`) | Frontier flagship Claude model |
| `codex` | `gpt-6.1-sol` | `high` | Frontier flagship Codex engineering model |
| `agy` | `gemini-4-argon-high` | `high` | Matched `high` reasoning effort and interactive wall latency (~30–60s/article) alongside Opus 5.5 and `gpt-6.1-sol`; Round 1 empirically tested `gemini-4-neon-xhigh` (`xhigh`), which took 3–5+ min/call and timed out at 5m on Russian editing (`gemini-4-neon-xhigh` remains supported via override) |

## 3. Blinded judging & honest reporting

1. Every `(task, harness)` pair is assigned opaque labels `Candidate A` / `Candidate B` via `crypto/rand`, with the mapping persisted separately in `blind-key.json`.
2. Mechanical checks run automatically on every live output: byte/word/heading/bullet counts and `gate-word-choice` violations on target-language (RU) outputs.
3. Blind judge packets score every readable invariant key in `taxonomy.json` on a `0–2` scale (`0 = violated`, `1 = partial`, `2 = satisfied`), list concrete AI-slop defects with quotes, check factual preservation, and pick `A`, `B`, or `tie`.
4. `semcore eval report` unblinds verdicts against `blind-key.json` and emits a candid Markdown table reporting baseline score, core score, delta, AI-slop counts, factual preservation, mechanical word-choice violations, and wins/ties/losses. All runs report limitations and regressions honestly without relaxing gates.
