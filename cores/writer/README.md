# `writer` Semantic Core

Universal, genre-driven behavioral core for clear, reader-first articles across domains (targeted and evaluated first on English and Russian; `cores/writer/CORE.md`, `<= 4,096` UTF-8 bytes, plain-language numbered invariants with no contract IDs or exemplar articles).

## Motivation & Relation to `docs/method.md`

`cores/developer-writer/` is preserved untouched as a historical archive and benchmark reference. Earlier `docs/method.md` framed semantic cores as single-role, narrow-domain rule sets extracted from concrete examples. `cores/writer/` is a deliberate evolution of that architecture: instead of one heavy software-only rule list where five rules (`Rules 2, 5, 6, 11, 12`) carry epistemic, scope, and accounting constraints, `writer` combines a compact shared human-writing base with four lightweight genre patterns (`research`, `narrative`, `essay`, `guide`) chosen silently by dominant purpose, plus optional composable micro-granules in [`cores/writer-mixins/`](../writer-mixins/README.md) for authorial voice and evidence presentation.

The redesign targets five failure modes observed in human review of earlier drafts:

1. **Insider assumptions:** openings dropped raw project jargon or internal metrics onto cold readers without explanation.
2. **Cryptic titles:** internal project labels replaced plain subjects and clear main points.
3. **Missing series entry:** follow-up articles assumed prior installments instead of giving a brief factual bridge from supplied context.
4. **Audit-memo tone:** dense epistemic rules pushed models to hedge every paragraph rather than placing supported limits once where they help the reader.
5. **Purist calque drift:** strict foreign-word filtering replaced accepted practitioner loanwords (`рантайм`, `промпт`, `бенчмарк`, `дедлайн`) with stiff literal translations.

## Scope & Two-Plane Layout

`cores/writer/` is designed and evaluated for **brief-grounded writing** (where source facts, context, and optional continuity notes come from a supplied brief).

- **Runtime plane:** [`CORE.md`](CORE.md) — `11` consecutively numbered plain-language invariants (`<= 4,096` UTF-8 bytes), free of contract IDs, taxonomy keys, exemplar articles, or word/metric-counting quotas.
- **Eval plane (never loaded into writer runtime prompts):** [`EVAL-SPEC.md`](EVAL-SPEC.md) — reference-free four-stage evaluation specification (cross-family blind Cold Reader with zero brief, cross-family Fact Checker with source brief, deterministic gates and calibrated telemetry, and an uncontaminated blind human gate comparing bare baseline, incumbent `developer-writer`, and candidate `writer`).

## Offline Verification

```bash
# Runtime-plane size (<= 4,096 B) and zero eval-metadata leak gate
go run ./cmd/semcore gate-runtime-plane --max-bytes 4096 cores/writer/CORE.md

# Confirm runtime loader reads strictly cores/writer/CORE.md (zero eval bleed)
go run ./cmd/semcore runtime --project . --core writer --json

# Verify Go unit/race suite (incl. writer discovery & 11-invariant parser check) and active developer-writer checks
go vet ./...
go test -race -count=1 ./...
go run ./cmd/semcore check --project . --core developer-writer
```

## Reports & Status

- **Three-arm pilot & v1.1 report:** [`reports/pilot-3arm-20261204.md`](reports/pilot-3arm-20261204.md) (`40/40` live calibration across Claude Opus 5.5 and Codex `gpt-6-astra`, `81` live isolated v1.0 articles / `162` cross-family judgments with `0` `INFRA_ERROR`, plus targeted `16`-ballot v1.1 delta on `W2, W7, W8, W9` and real RU engineering brief `R1`).
- **Composable voice, lens & evidence micro-granules:** [`../writer-mixins/README.md`](../writer-mixins/README.md) (`voice-systems-engineer`, `voice-field-notes`, `evidence-benchmarks`, `lens-agent-harness`, `lens-startup-builder`, each `<= 800 B` UTF-8).
- **Status:** Promoted **v1.3** (`3,992 / 4,096` UTF-8 bytes, SHA-256 `5d0d6371...`). Builds on the v1.1 blind human preference win (`R1`) and v1.2 subheading refinement with five empirical fixes from blind external cold-reader and skeptical peer review: (1) problem-first "what & why" immersion banning Wikipedia-stub and meta-outline openers, (2) plain mechanism before optional identifiers banning jargon-defined-by-jargon fake glosses, (3) 1-page compression discipline and bullet-dump ban, (4) causal & scope precision keeping distinct mechanisms/threats separate and banning vacuous boundary qualifiers, and (5) pre-draft brief-sufficiency pushback (stop and flag missing problem, opaque mechanisms, length overpacking, or contradictions rather than papering over them), paired with de-sterilized v1.1 positive-lever mixins (v1.3 and v1.1 mixins pass deterministic runtime-plane and `-race` rubric tests and await their next live blind evaluation). `cores/developer-writer/` remains preserved untouched as archive.
