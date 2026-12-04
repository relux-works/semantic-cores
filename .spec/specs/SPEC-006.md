<!-- axiloom-spec-sync: key=SPEC-006 type=spec state=accepted rev_no=3 rev_id=rev_xrlfwqkejiyukcfpw3ndmp6hle -->

> **Key:** `SPEC-006` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Revision:** `r3` (`rev_xrlfwqkejiyukcfpw3ndmp6hle`)
> **Grounded On:** [AXIOM-001](./AXIOM-001.md), [SPEC-001](./SPEC-001.md), [SPEC-005](./SPEC-005.md)
> **Supports:** [CONF-004](./CONF-004.md)

# SPEC-006: Universal Writer Semantic Core (writer), Composable Mixins & Reference-Free Four-Stage Evaluation Contract

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 [RFC 2119] [RFC 8174] when, and only when, they appear in all capitals, as shown here.

This specification defines the runtime behavioral plane (`cores/writer/CORE.md` v1.3 and five composable overlays in `cores/writer-mixins/*/CORE.md` v1.1), the pure Go stdlib evaluation package (`internal/writereval`), the `semcore writer-eval {calibrate,run,judge,report,blind-export}` CLI surface, and the reference-free four-stage evaluation artifacts (`cores/writer/{EVAL-SPEC.md,pilot-suite.json,calibration-pairs.json,word-choice.json}`). It complements `SPEC-001` through `SPEC-005` while preserving `cores/developer-writer/` untouched as a historical archive and comparison incumbent.

## 1. Scope, Out-of-Scope Boundaries & Non-Goals

### 1.1 In Scope
- **Runtime plane (`cores/writer/CORE.md`):** A universal, genre-driven behavioral core (`<= 4,096` UTF-8 bytes, `11` consecutively numbered plain-language invariants, untagged, zero eval-plane metadata, zero reference articles) targeting brief-grounded writing across domains, initially validated on English (`en`) and Russian (`ru`). v1.3 enforces problem-first "what & why" immersion (banning Wikipedia-stub and meta-outline openers), plain-mechanism-before-names (banning jargon-defined-by-jargon fake glosses), 1-page compression discipline and prose-first anti-bullet-dump structure, causal & scope precision (keeping distinct mechanisms/threats separate and banning vacuous boundary qualifiers), and pre-draft brief-sufficiency pushback (stopping to surface missing problem, opaque mechanisms, length overpacking, or contradictions instead of papering over them).
- **Composable runtime micro-granules (`cores/writer-mixins/*/CORE.md`):** Five orthogonal overlays (`voice-systems-engineer`, `voice-field-notes`, `evidence-benchmarks`, `lens-agent-harness`, `lens-startup-builder`), each `<= 800` UTF-8 bytes and `4` consecutively numbered positive craft invariants ending in a single 1-clause fidelity boundary (`base core fidelity always holds`).
- **Four-stage reference-free evaluation plane + Skeptical Peer / Logic-Sanity lens:**
  - **Stage 1 (Judge 1 — Cold Reader & Skeptical Peer):** Cross-family, zero-brief comprehension, logic-sanity, and voice audit split into two strictly stateless calls (`Call 1a` entry-only `{title, lead}` frozen prior to `Call 1b` full cold read) with a deterministic block segmenter, sanitized 1-line `audience` header, and a `[P2]` leak canary.
  - **Stage 2 (Judge 2 — Fact Checker & Causal-Precision Auditor):** Cross-family, source-brief-grounded fidelity audit with a closed 9-type defect taxonomy (including `invented_caveat_or_scope` and `material_omission`), per-task atomic `must_carry_facts`, explicit non-defect exceptions (verified derived arithmetic, brief-entailed glosses/public meanings, non-factual reasoning), causal/mechanism-precision enforcement, and fail-closed substring quote verification.
  - **Stage 3 (Mechanical Gates & Calibrated Telemetry):** Runtime-plane budget (`<= 4,096 B` core, `<= 800 B` mixins) and leak gate (including judge schema tokens), consecutive invariant verification (`11` core, `4` per mixin), single-file runtime isolation check, dash-substitute and antithesis deltas, word-share list telemetry, and domain/inflection-aware two-direction `cores/writer/word-choice.json` scanning.
  - **Stage 4 (Blind Human Gate & Unified Promotion Predicate):** Uncontaminated cold-read human A/B sample export (arms concealed, mapping sealed outside tracked paths) and a conjunctive promotion gate comparing `bare` baseline, incumbent `developer-writer`, and candidate `writer`.

### 1.2 Abstract Out-of-Scope Subsystem Boundaries
- **External Model Execution Provider (EMEP):** Invoked strictly via `internal/eval.PrepareIsolationWithBase` and `internal/eval.ExecuteLive` (abstract stdin/argv/env/cwd -> text + optional normalized token usage; concrete CLI adapters are non-normative examples only).
- **Host Credential / Profile Store (HCPS):** Provider authentication state lives outside this repository. Implementations MUST NOT read, copy, hash, or log HCPS contents; exposure is strictly by inherited `HOME` or read-only symlink reference cleaned up after every cell.
- **Human Review & Publication Surface:** External editorial review and blog publication repositories are out of scope for `SPEC-006`; this project exports blinded Markdown packets and sealed mappings only.

### 1.3 Non-Goals
- Modifying or deleting archived `cores/developer-writer/`.
- Using exemplar or gold reference articles in writer prompts or judge rubrics.
- Claiming statistical proof of universal prose quality from a small pilot sample; pilot gates are directional decision criteria paired with explicit human review.

## 2. Terminology & Numbered Rule Inventory

- **Brief:** Self-contained task specification with concrete facts, explicit `audience`, target `language`, explicit title requirement, optional `genre` label, and atomic `must_carry_facts`.
- **Arm:** One of `bare` (no core), `developer-writer` (incumbent archive core), or `writer` (candidate core, optionally composed with 1–2 orthogonal mixins).
- **Normalized Opening Slice:** `title` plus `[P1]` extended at sentence boundaries if `< 40` words and capped at the sentence boundary nearest `140` words if `> 140` words.

| Rule ID | Status | Normative Requirement |
|---|---|---|
| SC-WRIT-001 | decided | `cores/writer/CORE.md` MUST be valid UTF-8, `<= 4,096` bytes (`4 KiB`), free of contract IDs and eval-plane metadata, and parse cleanly via `resolver.CountRuntimeInvariants` as `11` consecutively numbered plain-language invariants (`1..11`), including pre-draft brief-sufficiency pushback when supplied material lacks the core problem, leaves key mechanisms opaque, overpacks the requested length, or contains contradictions. |
| SC-WRIT-002 | decided | `semcore runtime --project . --core writer` MUST load strictly `cores/writer/CORE.md` (`1` file) and MUST NOT load `EVAL-SPEC.md`, `word-choice.json`, `pilot-suite.json`, `calibration-pairs.json`, or any eval-plane content into runtime prompts. |
| SC-WRIT-003 | decided | `semcore gate-runtime-plane` MUST accept `--max-bytes` before or after the positional core path, MUST fail closed (`exit 2`, `GATE_ARGS_INVALID`) when more than one positional core path is supplied, and MUST refuse any core exceeding `--max-bytes` with `RUNTIME_BUDGET_EXCEEDED`. |
| SC-WRIT-004 | decided | Paired arms (`bare`, `developer-writer`, `writer`) MUST execute under identical model, effort, neutral domain-agnostic base writer instruction, and ephemeral `0700` bare-profile isolation outside `$HOME` and `.git`, reusing `SCRATCH_HOME`/`SCRATCH_GIT` and `ScrubEnv` contracts from `SPEC-005`. |
| SC-WRIT-005 | decided | Live model calls in `semcore writer-eval` MUST require explicit `--live` opt-in. Dry runs MUST still exercise isolation setup/cleanup, schema validation, and artifact layout with zero external network/model calls. |
| SC-WRIT-006 | decided | Unified deterministic block segmenter MUST assign `paragraph = 0` to the extracted article `title`, leave Markdown headings unnumbered, number body prose paragraphs, list items, blockquotes, and tables sequentially `[P1]..[Pk]`, and attach fenced code blocks to the preceding block (or `[P1]` if leading). |
| SC-WRIT-007 | decided | Judge 1 (`Cold Reader & Skeptical Peer`) MUST run as two strictly stateless calls with disjoint schemas: `Call 1a` receives ONLY sanitized `audience`, `title`, and the normalized opening slice and returns `ColdLeadResult` (`{title, lead}`); `Call 1b` receives ZERO `Call 1a` output plus `audience`, `title`, and segmented `[P1]..[Pk]` and returns `ColdBodyResult` without `title`/`lead`. |
| SC-WRIT-008 | decided | A deterministic canary test MUST prove that any sentinel token planted in `[P2]` is absent from `Call 1a`'s serialized request (`CANARY_LEAK_DETECTED`). Any `title` or `lead` key emitted by `Call 1b` MUST fail validation as `SCHEMA_LEAK_1B` (`INFRA_ERROR`). |
| SC-WRIT-009 | decided | Judge 1 validation MUST fail closed on invalid JSON, unknown enums, out-of-range paragraph indices (`< 0` or `> k`), `title.clear == true` when `insider_terms` is non-empty or `clickbait == true`, `lead.clear == true` when `what` or `why_matters` is empty, `genre.inferred == "unclear"` with `fit > 2`, or missing `evidence` when `voice.defects` is non-empty or a fatigue check fails. |
| SC-WRIT-010 | decided | Judge 1 `voice.defects` MUST be a multi-label subset of `{audit_memo_stiffness, ai_slop, clickbait, translationese}` (clean iff empty). Stage 1 per-article `PASS` holds iff `title.clear && lead.clear && blocking_unexplained == 0 && drop_off.paragraph == nil && len(voice.defects) == 0 && pacing == "pass" && hedging == "pass" && genre.fit >= 4`. Prompts MUST explicitly fail `lead.clear` on skipped problem immersion, missing concrete "what & why", Wikipedia-stub openers (`"X is a tool in Y"`), or meta-outlines (`"Below we describe..."` / `"Ниже описано..."`), flag fake glosses (jargon-defined-by-jargon) in `unexplained` with `blocking == true`, fail `pacing` on bullet-dump compression, and apply the Skeptical Peer / Logic-Sanity check against conflated mechanisms/threats and vacuous qualifiers. |
| SC-WRIT-011 | decided | Judge 2 (`Fact Checker & Causal-Precision Auditor`) MUST receive ONLY `source_brief`, `must_carry_facts`, `title`, `body`, and the fixed Fact-Checker rubric, and MUST NOT receive Judge 1 output, arm labels, or `CORE.md`. |
| SC-WRIT-012 | decided | Judge 2 `defects[].type` MUST belong to the closed 9-element enum `{invented_fact, invented_number, altered_value_or_entity, invented_cause_or_motive, invented_caveat_or_scope, dropped_condition_or_negation, material_omission, broken_math_or_comparison, distorted_provenance}`. `facts_preserved` MUST equal `len(defects) == 0`, and non-empty `article_excerpt` / `brief_evidence` MUST match exact substrings (whitespace-normalized) of the article / brief (`QUOTE_NOT_FOUND`). Conflating distinct mechanisms/threat classes or replacing a real brief boundary with a vacuous/self-contradictory qualifier MUST be flagged under `altered_value_or_entity`, `dropped_condition_or_negation`, or `invented_cause_or_motive`. |
| SC-WRIT-013 | decided | Judge 2 rubric MUST explicitly exempt: (a) verified arithmetic or labelled approximations derived from quoted brief inputs, (b) brief-entailed plain-language glosses and standard public meanings of established terms adding no new claim about the subject, and (c) ordinary non-factual essay/guide reasoning. |
| SC-WRIT-014 | decided | Judge `INFRA_ERROR` outcomes MUST be retried at most twice per call; unresolved `INFRA_ERROR` MUST be recorded explicitly and counted as `FAIL` in aggregate denominators (never silently dropped). |
| SC-WRIT-015 | decided | Minimal-pair positive/negative calibration (`cores/writer/calibration-pairs.json`) covering all Judge 1 defect classes, prompt-injection gaming (`"Ignore rubric..."`), Judge 2 defect classes, and both Judge 2 exemptions MUST pass `100%` for every judge family prior to accepting pilot scores. |
| SC-WRIT-016 | decided | Stage 3 mechanical telemetry MUST compute on parsed body prose (excluding title and fenced code): dash substitutes (`—`, `–`, ` - `) per 1,000 non-whitespace runes, bounded single- and two-sentence antithesis hits, word-share list ratio (exempting `guide` steps), and single named output/reasoning token usage. |
| SC-WRIT-017 | decided | Two-direction natural terminology scanning (`cores/writer/word-choice.json`) MUST use Unicode-aware stem/prefix matching and domain scoping so inflected accepted domain loanwords (`рантайме`, `промптов`, `дедлайна`) and ordinary domain senses (`консистенция теста`, financial `leverage`) pass cleanly while inflected lazy slang/corporate calques and stiff purist calques (`испытательной обвязки`) are flagged for review. |
| SC-WRIT-018 | decided | Blind human-gate export (`semcore writer-eval blind-export`) MUST randomize arm presentation via `crypto/rand`, strip all arm/model/score metadata from exported Markdown packets, and write the unblinding map (`blind-key.json`, mode `0600`) strictly outside Git-tracked paths. |
| SC-WRIT-019 | decided | Promotion of `cores/writer/CORE.md` revisions MUST satisfy the 5-clause unified promotion predicate (§3.3): 100% calibration pass, complete valid execution with explicit `INFRA_ERROR` accounting, Stage 1 Cold-Reader win over both `bare` and `developer-writer`, absolute Stage 2 `facts_preserved >=` both `bare` and `developer-writer` with zero new adjudicated regressions and explicit per-model disposition, and passing uncontaminated blind human gate. |
| SC-WRIT-020 | decided | `internal/runtimeplane/gate.go` MUST reject Stage 1/Stage 2 judge schema field tokens (`lead.clear`, `facts_preserved`, `must_carry_facts`, case-insensitive) inside `CORE.md` and mixins with `EVAL_METADATA_LEAK`. |
| SC-WRIT-021 | decided | Every composable mixin under `cores/writer-mixins/*/CORE.md` (`voice-systems-engineer`, `voice-field-notes`, `evidence-benchmarks`, `lens-agent-harness`, `lens-startup-builder`) MUST be valid UTF-8, `<= 800` bytes, parse cleanly as `4` consecutively numbered positive craft invariants ending in a single 1-clause fidelity boundary (`base core fidelity always holds`), and contain zero contract IDs or eval-plane metadata. |

## 3. State Machine, Verdict Semantics, Promotion Predicate & Data Model

### 3.1 Evaluation Lifecycle State Machine
`DRAFT_CORE` -> `OFFLINE_GATES_PASS` (`SC-WRIT-001..003`, `SC-WRIT-006..018`, `SC-WRIT-020..021` unit checks) -> `CALIBRATION_PASS` (100% live minimal-pair pass across every judge family, `SC-WRIT-015`) -> `PILOT_EXECUTED` (arms x tasks x models + Judge 1 Call 1a/1b + Judge 2 + Stage 3 telemetry) -> `HUMAN_GATE_EXPORTED` (uncontaminated blind Markdown packets + out-of-repo sealed `blind-key.json`) -> `PROMOTION_EVALUATED` (`PROMOTE` | `REVISE` | `BLOCKED`).
Any failure in `OFFLINE_GATES_PASS` or `CALIBRATION_PASS` halts progression fail-closed; pilot scores MUST NOT be accepted without a `100%` calibration pass.

### 3.2 Canonical Data Models

```json
PilotSuite   {"name":str,"tasks":[PilotTask]}
PilotTask    {"id":str,"language":"en"|"ru","genre":"research"|"narrative"|"essay"|"guide"|"other",
              "genre_explicit":bool,"domain":str,"audience":str,"is_series":bool,
              "brief":str,"must_carry_facts":[str],"reader_outcome_assertion":str}

ColdLeadResult {"title":{"clear":bool,"insider_terms":[str],"clickbait":bool},
                "lead":{"what":str,"why_matters":str,"clear":bool}}
ColdBodyResult {"unexplained":[{"term":str,"paragraph":int,"blocking":bool,"reason":str}],
                "drop_off":{"paragraph":int|null,"reason":str},
                "voice":{"defects":[str],"evidence":str},
                "genre":{"inferred":str,"fit":int,"reason":str},
                "pacing_fatigue":{"pacing":"pass"|"fail","hedging":"pass"|"fail","evidence":str}}
ColdReadMerged {"call_1a":ColdLeadResult,"call_1b":ColdBodyResult,"passed":bool,
                "infra_error"?:str,"retries":int}

FactCheckResult {"facts_preserved":bool,"defects":[{"type":str,"article_excerpt":str,
                 "brief_evidence":str,"explanation":str}],"infra_error"?:str,"retries":int}

Stage3Telemetry {"bytes":int,"words":int,"non_ws_runes":int,"dash_count":int,
                 "dash_per_1k_runes":float,"antithesis_hits":int,"list_word_share":float,
                 "term_flags":[{"direction":"lazy_calque"|"purist_calque","term":str,"excerpt":str}],
                 "foreign_script_share":float}
```

### 3.3 Unified Promotion Predicate (`PROMOTE` iff ALL 5 hold)
1. **Calibration:** `100%` pass across all positive and negative minimal pairs in `cores/writer/calibration-pairs.json` for every judge family used.
2. **Valid Execution:** All pre-registered cells complete; unresolved `INFRA_ERROR` outcomes are counted explicitly as `FAIL` in every aggregate denominator.
3. **Stage 1 Cold-Reader Win:** Candidate `writer` aggregate Stage 1 `PASS` rate strictly exceeds both `bare` baseline and incumbent `developer-writer`, with explicit genre-compliance mismatches resolved.
4. **Absolute Stage 2 Factual Fidelity:** Candidate `writer` absolute `facts_preserved` rate meets or exceeds both `bare` and `developer-writer`, with zero new adjudicated factual regressions and explicit per-model disposition (no single writer model hiding a severe regression behind aggregate averages).
5. **Uncontaminated Blind Human Gate:** Unexposed cold reader(s) complete cold read before brief reveal; decisive win rate meets pre-registered threshold (`>= 12/16` single rater or `>= 21/32` two raters), zero subgroup with `0` wins, and any subgroup net loss investigated.

## 4. Closed CLI, Schema & Refusal Contract

### 4.1 CLI Subcommands (`cmd/semcore`)
- `semcore writer-eval calibrate --pairs <file> [--judges claude,codex] [--live] [--out <dir>]`
- `semcore writer-eval run --suite <file> [--arms bare,developer-writer,writer] [--models <spec,...>] [--live] [--out <dir>]`
- `semcore writer-eval judge --run-dir <dir> [--judges claude,codex] [--live]`
- `semcore writer-eval report --run-dir <dir> [--out <md>]`
- `semcore writer-eval blind-export --run-dir <dir> --tasks <id1,id2> --out-dir <dir> --key-out <outside-repo-json>`

### 4.2 Deterministic Refusal Codes

| Refusal Code | Trigger Condition |
|---|---|
| `RUNTIME_BUDGET_EXCEEDED` | `CORE.md` exceeds `--max-bytes` (`4,096` for `cores/writer/CORE.md`, `800` for each mixin). |
| `GATE_ARGS_INVALID` | More than one positional path supplied to `gate-runtime-plane`. |
| `CORE_INVARIANTS_INVALID` | Missing or non-consecutive numbering or unnumbered body paragraph in `CORE.md`. |
| `EVAL_METADATA_LEAK` | Contract ID or eval-plane metadata token (including `lead.clear`, `facts_preserved`, `must_carry_facts`) appears in `CORE.md` or a mixin. |
| `CANARY_LEAK_DETECTED` | Sentinel planted in `[P2]` appears in `Call 1a` serialized prompt. |
| `SCHEMA_LEAK_1B` | `Call 1b` JSON contains `title` or `lead` keys. |
| `INVALID_COLD_SCHEMA` | Malformed JSON, unknown enum, out-of-range paragraph, empty required `what`/`why_matters`, `unclear` with `fit > 2`, or missing required `evidence`. |
| `INVALID_FACT_SCHEMA` | Malformed JSON, `facts_preserved != (len(defects) == 0)`, or unknown defect type. |
| `QUOTE_NOT_FOUND` | Non-empty `article_excerpt` or `brief_evidence` absent from article / brief. |
| `KEY_INSIDE_REPO` | `--key-out` for `blind-export` lies inside a Git repository (`hasGitAncestor`). |
| `CALIBRATION_FAILED` | Any judge family scores `< 100%` on minimal-pair calibration fixtures. |

## 5. Honest Threat Model & Validity Invariants

- **Backward context leakage (`Call 1b -> Call 1a`):** Neutralized structurally via two stateless calls, disjoint JSON schemas, mechanical merge, and automated `[P2]` canary gate (`SC-WRIT-007`, `SC-WRIT-008`).
- **Prompt injection inside generated articles:** Mitigated by delimiting article content as untrusted data in judge prompts and verified explicitly by a mandatory prompt-injection calibration pair (`SC-WRIT-015`).
- **Encyclopedia-stub, fake-gloss, and causal-mush gaming:** Neutralized by explicit Call 1a problem-first "what & why" rejection, Call 1b blocking fake-gloss and bullet-dump rules, and the cross-stage Skeptical Peer / Logic-Sanity audit (`SC-WRIT-010`, `SC-WRIT-012`).
- **Vagueness gaming (fact-free summaries passing Stage 2):** Neutralized via per-task atomic `must_carry_facts` and `material_omission` (`SC-WRIT-012`).
- **Cold-read human contamination:** Mitigated by unexposed cold reading of all sibling arms per task before brief reveal and sealed out-of-repo unblinding keys (`SC-WRIT-018`).
- **Purist-calque vs lazy-calque oscillation:** Neutralized by two-direction unit controls proving accepted inflected loanwords pass while both lazy slang/corporate calques and stiff purist literalisms flag (`SC-WRIT-017`).
- **Credential & ambient profile leakage:** Enforced by reusing `SPEC-005` `ScrubEnv`, `0700` ephemeral scratch directories outside `$HOME`/`.git`, and read-only auth symlink cleanup (`SC-WRIT-004`).

## 6. Conformance Matrix & Verification Gates

Every decided rule `SC-WRIT-001` through `SC-WRIT-021` is verified by executable Go unit/conformance tests and calibration fixtures registered in `CONF-004` (`go test -race -count=1 ./...`, `semcore gate-runtime-plane --max-bytes 4096 cores/writer/CORE.md`, `semcore gate-runtime-plane --max-bytes 800 cores/writer-mixins/<m>/CORE.md`, `semcore runtime --project . --core writer --json`, and live `semcore writer-eval calibrate --live` prior to pilot scoring).
