# semantic-cores — Agent Instructions

## What this repository is

`relux-works/semantic-cores` is a **public** repository of writing semantic cores for language models: compact (`<= 4 KiB`), per-writer, per-purpose sets of behavioral invariants backed by a pure Go stdlib CLI (`cmd/semcore`, zero third-party dependencies, zero Python).

The method and public evidence come from:
- [A Semantic Core Instead of a Phrasebook](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/)
- [Instruction Markers as Diagnostics](https://relux.works/en/blog/instruction-markers-as-diagnostics/)
- [`relux-works/taxonomy-research`](https://github.com/relux-works/taxonomy-research)

## Non-negotiable boundaries

1. **Public repository hygiene:** Never commit personal machine paths, internal hostnames, private notes, credentials, or local scratch artifacts. Keep `.axiloom.json`, `.env*`, and transient files out of Git; place temporary build/cache/eval output under `$TMPDIR` or `/tmp`.
2. **Strict two-plane separation & size budgets:**
   - **Runtime plane (`cores/<core>/CORE.md <= 4096 bytes`, `agents/skills/semantic-core-<core>/SKILL.md <= 2048 bytes`):** Plain-language, consecutively numbered behavioral invariants and minimal skill routing only. Never embed contract IDs, taxonomy keys, coverage data, or eval-harness instructions in `CORE.md` or `SKILL.md`, and never place eval/protocol reference files inside runtime skill directories.
   - **Eval plane (`cores/<core>/{taxonomy.json,cases/,word-choice.json,reports/}`):** Stable contract IDs, readable keys, concise descriptions (`<= 300` runes, decoupled from `CORE.md`), labelled positive/negative cases, word-choice policy, and reports. Never load eval-plane files into default writer runtime prompts.
3. **Extraction criterion:** Only rules that observably change produced text belong in `CORE.md`. Generic advice and rubric patch-stacking stay out.
4. **Honest claims & bare-profile opt-in evaluation:** Live model calls require explicit `--live` opt-in, an isolated output directory outside tracked paths, and bare isolated profiles (`semcore eval`, zero global config/profile bleed). Report exact models, efforts, blind assignments, wins, ties, regressions, and limitations candidly.
5. **Single canonical instruction file & pure Go tooling:** Maintain this `AGENTS.md` as the only root instruction file (no `CLAUDE.md`/`GEMINI.md`), and keep all tooling pure Go stdlib (no Python scripts).

## Working sequence & verification

1. **Orient:** When an Axiloom board is bound locally (via ignored `.axiloom.json`), run `axiloom guide --with-status` and `axiloom validate --strict` before making changes.
2. **Verify offline gates & race tests before committing:**
   ```bash
   go vet ./...
   go test -race -count=1 ./...
   go run ./cmd/semcore check --project . --core developer-writer
   ```
3. **Keep profile byte-copies & skill lock in sync:** Whenever `cores/developer-writer/CORE.md` changes, copy it verbatim to `agents/profiles/semantic-cores-devwriter/context/CORE.md`, regenerate `cores/developer-writer/reports/coverage.json` (`go run ./cmd/semcore resolver cores/developer-writer --output cores/developer-writer/reports/coverage.json >/dev/null`), and verify `go run ./cmd/semcore check`. Whenever `SKILL.md` changes, refresh `Skillfile.lock.json` via `curator project resolve .`.
4. **Signed commits:** Sign every commit (`git commit -S`) and verify with `git verify-commit HEAD`. Do not include AI co-author trailers.
