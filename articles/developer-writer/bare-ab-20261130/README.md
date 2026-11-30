# Representative Round 3 Core-Arm Articles (2026-11-30)

These four unmodified core-arm outputs come directly from Round 3 of the bare-profile blinded A/B run documented in [`cores/developer-writer/reports/bare-profile-ab-20261130.md`](../../../cores/developer-writer/reports/bare-profile-ab-20261130.md). Each was generated in a clean, isolated environment loading only `cores/developer-writer/CORE.md` (`3,904` bytes, SHA-256 `0672954ec840ec2ea5ca0cb50b67ca4315e6cf9fdbb711509d58e9065c9a4aa5`) and the task prompt from `cores/developer-writer/eval-suite.json`.

| File | Task | Language | Writer Harness / Model (Effort) | Claude Judge | Codex Judge | Facts (Claude / Codex) |
| --- | --- | --- | --- | --- | --- | --- |
| [`en-draft-cache__codex-gpt-6.1-sol.md`](en-draft-cache__codex-gpt-6.1-sol.md) | `en-draft-cache` | `en` | `codex` / `gpt-6.1-sol` (`high`) | `24/24` (win) | `24/24`, `0` slop (win) | `true` / `true` |
| [`en-edit-modcon__claude-opus-5-5.md`](en-edit-modcon__claude-opus-5-5.md) | `en-edit-modcon` | `en` | `claude` / `claude-opus-5-5` (`high`) | `24/24` (win) | `23/24` (win) | `true` / `true` |
| [`en-edit-modcon__agy-gemini-4-argon-high.md`](en-edit-modcon__agy-gemini-4-argon-high.md) | `en-edit-modcon` | `en` | `agy` / `gemini-4-argon-high` (`high`) | `23/24` (win) | `23/24` (win) | `true` / `true` |
| [`ru-edit-token-study__codex-gpt-6.1-sol.md`](ru-edit-token-study__codex-gpt-6.1-sol.md) | `ru-edit-token-study` | `ru` | `codex` / `gpt-6.1-sol` (`high`) | `24/24`, `0` slop (win) | `23/24`, `0` slop (win) | `true` / `true` |
