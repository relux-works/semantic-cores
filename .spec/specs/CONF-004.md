<!-- axiloom-spec-sync: key=CONF-004 type=conformance state=accepted rev_no=2 rev_id=rev_7m2d4vvf4uyctbbcxspcvh5olu -->

> **Key:** `CONF-004` · **Type:** `conformance` · **State:** `accepted` · **Support:** `unsupported` · **Revision:** `r2` (`rev_7m2d4vvf4uyctbbcxspcvh5olu`)
> **Grounded On:** [SPEC-004](./SPEC-004.md), [SPEC-006](./SPEC-006.md)

# CONF-004: Universal Writer Core, Mixins & Reference-Free Four-Stage Evaluation Conformance & Calibration Suite

Executable pure Go 1.25 stdlib offline conformance suite and live minimal-pair judge calibration suite verifying `SPEC-006` (including v1.3 core, v1.1 de-sterilized mixins, and Skeptical Peer / Logic-Sanity judge rubric assertions) and `SPEC-004` CLI flag hardening.

## Runner & Invocation
- **Runner Tool:** `TOOL-006` (`cmd/semcore` + `go test -race -count=1 ./internal/writereval ./internal/skills ./internal/runtimeplane ./internal/resolver ./cmd/semcore`) via `TECH-002` (Go 1.25 stdlib).
- **Offline Conformance Commands (zero live model calls):**
  - `go test -race -count=1 ./...`
  - `go run ./cmd/semcore gate-runtime-plane --max-bytes 4096 cores/writer/CORE.md`
  - `for m in voice-systems-engineer voice-field-notes evidence-benchmarks lens-agent-harness lens-startup-builder; do go run ./cmd/semcore gate-runtime-plane --max-bytes 800 "cores/writer-mixins/${m}/CORE.md"; done`
  - `go run ./cmd/semcore runtime --project . --core writer --json`
  - `go run ./cmd/semcore writer-eval calibrate --pairs cores/writer/calibration-pairs.json --out /tmp/writer-cal-dry`
  - `go run ./cmd/semcore writer-eval run --suite cores/writer/pilot-suite.json --out /tmp/writer-pilot-dry`
- **Live Calibration Gate (explicit `--live` opt-in required prior to accepting pilot scores):**
  - `go run ./cmd/semcore writer-eval calibrate --pairs cores/writer/calibration-pairs.json --judges claude,codex --live --out /tmp/writer-cal-live`

## Vector Inventory & Refusal Coverage Matrix

| Package / Vector Path | Governing SPEC(s) | Executable Positive & Negative Controls |
| --- | --- | --- |
| `cmd/semcore/main_test.go` | SPEC-006, SPEC-004 | `cores/writer/CORE.md` passes `<= 4,096 B` in both flag-first and trailing-flag orders; `4,200 B` plant fails BOTH orders (`RUNTIME_BUDGET_EXCEEDED`); extra positional arg fails closed (`exit 2`, `GATE_ARGS_INVALID`); `CountRuntimeInvariants == 11`; unnumbered-paragraph plant rejected (`CORE_INVARIANTS_INVALID`); all 5 composable mixins pass `<= 800 B` in both flag orders with `4` consecutive invariants while `850 B` plant fails (`SC-WRIT-021`). |
| `internal/runtimeplane/gate_test.go` | SPEC-006 | `TestWriterJudgeSchemaLeaks` (`SC-WRIT-020`) rejects `lead.clear`, `facts_preserved`, and `must_carry_facts` (case-insensitive) inside `CORE.md` with `EVAL_METADATA_LEAK` while clean prose passes. |
| `internal/skills/skills_test.go` | SPEC-006, SPEC-003 | `DiscoverCores` returns `[developer-writer writer]`; `LoadRuntimeContext(proj, "writer", nil, false)` loads strictly `cores/writer/CORE.md` (`1` file, `Evaluation == nil`, zero eval bleed). |
| `internal/writereval/writereval_test.go` | SPEC-006 | Unified block segmenter (`paragraph: 0` title, unnumbered headings, prose/list/blockquote/table blocks, leading & attached code fences) + normalized opening slice (`40..140` word sentence bounds). |
| `internal/writereval/writereval_test.go` | SPEC-006 | `[P2]` canary leak test proving planted `[P2]` sentinel never enters Call 1a request; v1.3 prompt assertions verifying Wikipedia-stub / meta-outline opener rejection (`"Below we describe"`, `"Ниже описано"`), concrete `"what was actually built"`, fake-gloss `jargon-defined-by-jargon`, `bullet-dump compression`, and `Skeptical Peer / Logic-Sanity` mechanism/boundary precision rules; Call 1b emitting `lead`/`title` rejected as `SCHEMA_LEAK_1B`; semantic consistency rejections (`title.clear`, `lead.clear`, `unclear` with `fit > 2`, missing `evidence`, out-of-range paragraph indices). |
| `internal/writereval/writereval_test.go` | SPEC-006 | Stage 2 `FactCheckResult` fail-closed validation: `facts_preserved` mismatch, unknown defect enum, `QUOTE_NOT_FOUND` substring refusal, retry ceiling (max 2 retries -> `FAIL` in denominator). |
| `internal/writereval/writereval_test.go` | SPEC-006 | Stage 3 mechanical telemetry (dash substitutes `—`/`–`/` - ` per 1k non-whitespace runes, bounded single- and cross-sentence EN/RU antithesis planted + clean controls, word-share list ratio with `guide` exemption) + two-direction `cores/writer/word-choice.json` tests (inflected `рантайме`/`промптов`/`консистенция теста`/financial `leverage` PASS; inflected `испытательной обвязки`/`имплементировали` FLAGGED). |
| `internal/writereval/writereval_test.go` | SPEC-006 | Blind export (`crypto/rand` randomization, zero arm/model/score leakage in exported Markdown packets, `0600` sealed `blind-key.json` rejected if inside Git repo) + unified promotion predicate positive & negative unit controls (calibration fail veto, absolute Stage 2 defect veto, hidden per-model regression veto). |
| `cores/writer/calibration-pairs.json` | SPEC-006 | Minimal positive/negative judge calibration pairs across all Judge 1 defect classes + prompt-injection gaming control + all Judge 2 defect classes + verified derived-arithmetic & brief-entailed-gloss clean controls. |
| `cores/writer/pilot-suite.json` | SPEC-006 | 9 cross-domain EN/RU tasks (`W1..W9`, incl. unlabelled-genre `W1`/`W5`, RU tech series `W2`, motivating regression witness `W9`) + 5 edge briefs (`E1..E5`) with atomic `must_carry_facts`. |
| `cores/writer/word-choice.json` | SPEC-006 | Domain-scoped, inflection-aware two-direction natural terminology policy for EN and RU. |
