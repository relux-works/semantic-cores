# semantic-cores

Writing semantic cores for language models: compact, per-writer, per-purpose
sets of behavioral invariants instead of universal "good writing" phrasebooks.

A semantic core describes how a specific kind of human writer builds a text:
what they keep, what they cut, how they order evidence and claims, where they
stop. The core stays small (`<= 4 KiB`) and lives in runtime context. Evaluation
metadata (stable contract IDs, decoupled taxonomy descriptions, labelled cases,
coverage matrices, reports) stays strictly in an eval-only plane and never
reaches the model.

The method and public evidence come from:
- [A Semantic Core Instead of a Phrasebook](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/)
- [Instruction Markers as Diagnostics](https://relux.works/en/blog/instruction-markers-as-diagnostics/)
- [`relux-works/taxonomy-research`](https://github.com/relux-works/taxonomy-research)

## Cores

| Core | Writer | Target texts | Status |
| --- | --- | --- | --- |
| `writer` | A universal, reader-first writer across domains (EN/RU initial target) | `research`, `narrative`, `essay`, `guide` articles | active (`v1.2`, `<= 3.5 KiB` genre-driven core + four-stage reference-free eval + blind human pick; see [`cores/writer/README.md`](cores/writer/README.md)) |
| `writer-mixins` | Optional composable voice, lens & evidence overlays (`<= 800 B` each) layered on `writer` | Systems-engineering voice, practitioner field notes, benchmarks-first tables, agent-harness & startup-builder lenses | active (`5` micro-granules, cross-vendor reviewed, runtime-plane tested; see [`cores/writer-mixins/README.md`](cores/writer-mixins/README.md)) |
| `developer-writer` | A strong developer writing technical publications | Technical articles, engineering write-ups | archived (`<= 4 KiB` purified core preserved untouched; 13-model bare-profile A/B evaluated; see [`cores/developer-writer/README.md`](cores/developer-writer/README.md)) |
| `blogger` | A blogger with a personal voice | Blog posts, newsletters | researched (`docs/research/blog-posts.md`) |
| `article-writer` | A long-form article writer | Feature articles, essays | researched (`docs/research/long-form-articles.md`) |
| `marketing-writer` | A marketing writer | Marketing articles, landing copy | researched (`docs/research/marketing-articles.md`) |

## Layout

```
go.mod                          Go 1.25 stdlib-only module (zero third-party deps)
cmd/semcore/                    unified Go CLI (gates, resolver, runtime loader, bare-profile A/B eval)
internal/                       fail-closed gate packages, fixture verifier, runtime loader, bare A/B harness
cores/<core>/CORE.md            runtime plane: <= 4 KiB plain-language invariants, zero IDs or eval metadata
cores/<core>/taxonomy.json      eval plane: stable contract IDs + readable keys + concise <=300-char descriptions
cores/<core>/cases/             eval plane: labelled positive/negative cases (readable keys only) + contrastive samples
cores/<core>/word-choice.json   eval plane: per-language canonical foreign terms and exact proper names
cores/<core>/reports/           eval plane: resolver coverage and blinded bare-profile A/B reports
agents/skills/semantic-core-<core>/SKILL.md
                                project-local pure runtime skill (<= 2 KiB, zero eval-harness routing)
agents/profiles/                minimal writer context packages (devwriter byte-copy + baseline)
Skillfile.json, Skillfile.lock.json
                                Curator skill declaration and lockfile
AGENTS.md                       canonical project instruction file for agent runtimes
docs/method.md                  two-plane method, extraction criterion, and mechanical gate bounds
docs/eval.md                    improved taxonomy & bare-profile strong-model A/B evaluation contract
docs/research/                  writing best-practice research and historical validation dispositions
fixtures/<corpus>/              pinned, offline-verifiable snapshot of originals + manifest.json
```

## Quick start (Go CLI)

```bash
# Run all deterministic offline gates (runtime plane + <=4KB/<=2KB budgets, cases, resolver, samples, profiles, fixtures)
go run ./cmd/semcore check --project . --core developer-writer

# Load pure runtime CORE.md (zero eval metadata)
go run ./cmd/semcore runtime --project . --core developer-writer

# Gate a Russian technical article for gratuitous foreign words
go run ./cmd/semcore gate-word-choice path/to/article.md --language ru

# Run full Go race test suite (zero live model calls)
go vet ./... && go test -race -count=1 ./...

# Offline dry-run of isolated bare-profile A/B evaluation (add --live to invoke provider CLIs)
go run ./cmd/semcore eval run --suite <suite.json> --out /tmp/semcore-eval-out --core developer-writer
```

## Documentation & validation records

- [`docs/method.md`](docs/method.md) — two-plane separation, extraction criterion, and deterministic gate specifications.
- [`docs/eval.md`](docs/eval.md) — bare-profile strong-model A/B evaluation (`claude-opus-5-5`, `gpt-6.1-sol`, `gemini-4-argon-high` / `gemini-4-neon-xhigh`).
- [`docs/profiles.md`](docs/profiles.md) — writer context packages and CORE.md byte-copy discipline.
- [`docs/agent-skills.md`](docs/agent-skills.md) — per-core runtime skills and Curator lockfile workflow.
- [`cores/developer-writer/reports/bare-profile-ab-20261130.md`](cores/developer-writer/reports/bare-profile-ab-20261130.md) — Round 1–3 bare-profile blinded A/B evaluation (`17` core wins, `1` baseline win, `0` ties across dual cross-family judges; `12/12` positive invariants; `7 -> 0` RU foreign-word violations), with representative Round 3 outputs in [`articles/developer-writer/bare-ab-20261130/`](articles/developer-writer/bare-ab-20261130/README.md).
- [`cores/developer-writer/README.md`](cores/developer-writer/README.md) — `developer-writer` model selection matrix (`Max Quality`, `Best Value Parity`, `Speed & Low Reasoning Budget`, `Antigravity Best Fit`, `Local Offline`).
- [`cores/developer-writer/reports/full-roster-ab-20261201.md`](cores/developer-writer/reports/full-roster-ab-20261201.md) — unified 13-model bare-profile A/B leaderboard (`74` core wins, `4` baseline wins, `0` ties across `78` dual-judge ballots spanning Claude Code, Codex CLI, full Antigravity Gemini 4 family, and local `qwen3.8-27b` dense, plus bounded-timeout findings for local default thinking mode).
- [`cores/developer-writer/reports/marker-diagnostics-20261201.md`](cores/developer-writer/reports/marker-diagnostics-20261201.md) — matched three-arm `[DW-01..DW-12]` eval-only diagnostic marker study (`clean-prod` vs `clean-seg` vs `tagged-seg`), measuring exact reasoning/output/latency tax, per-rule observability, and Layer 3 independent link review.
- [`docs/research/semantic-core-validation-disposition-20261011.md`](docs/research/semantic-core-validation-disposition-20261011.md) — historical non-qualifying disposition for the retired Oct 2026 v27/C2 validation campaign.

## Authors

Alexis Grigoryev and Ivan Oparin, Relux Works. Licensed under the Apache License, Version 2.0 (see `LICENSE` and `NOTICE`).
