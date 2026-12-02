<!-- axiloom-spec-sync: key=SPEC-002 type=spec state=accepted rev_no=2 rev_id=rev_po4ua32pg3qt5xqypjvcqp7hai -->

> **Key:** `SPEC-002` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Revision:** `r2` (`rev_po4ua32pg3qt5xqypjvcqp7hai`)
> **Grounded On:** [AXIOM-001](./AXIOM-001.md)
> **Supports:** [CONF-002](./CONF-002.md), [CONF-003](./CONF-003.md)

# SPEC-002: Developer-Writer Semantic Core (developer-writer)

The key words “MUST”, “MUST NOT”, “REQUIRED”, “SHALL”, “SHALL NOT”, “SHOULD”, “SHOULD NOT”, “RECOMMENDED”, “NOT RECOMMENDED”, “MAY”, and “OPTIONAL” carry the BCP 14 requirement meanings defined by [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174), exclusively when capitalized as shown.

## 1. Scope & Non-Goals

`developer-writer` targets an experienced software engineer authoring technical articles, engineering postmortems, implementation explanations, and developer documentation in English and non-English target languages such as Russian.

Only rules that observably change produced text belong in `CORE.md`. Generic advice, evaluation instructions, and patches targeting judge phrasing MUST NOT enter the runtime core.

The October 2026 v27/C2 program remains **non-qualifying**, as recorded in `docs/research/semantic-core-validation-disposition-20261011.md`: all three v27 judge merges were rejected, one admitted document retained a verified defect, and the later C2 refusal neither made a provider call nor repaired historical over-cap execution. That program establishes neither successful validation nor a qualifying held-out result.

Later evidence has a separate, bounded scope:

- `reports/bare-profile-ab-20261130.md`: Round 3 used three EN/RU tasks, three writers, one repetition per pair, and two independent blinded judges: 17 core wins, one baseline win, zero ties across 18 ballots. Earlier rounds reused the suite.
- `reports/full-roster-ab-20261201.md`: 13 models across four harnesses, the same three tasks and core bytes, one repetition per cell, 39 completed pairs and 78 ballots: 74 core wins, four baseline wins, zero ties. Aggregate `facts_preserved` declined from 69/78 to 64/78. Three additional default-thinking local core calls timed out.
- `reports/marker-diagnostics-20261201.md`: two writers, three tasks, three arms, 18 writer cells, 73 emitted links and 12 quality ballots. Link compatibility establishes inspectability, never causal provenance.

These observations MUST NOT be presented as universal model quality, human-reference accuracy, held-out transfer, all-language coverage, statistical independence of judge ballots, or retroactive qualification of v27/C2. Report paths above are relative to `cores/developer-writer/`.

**Out-of-Scope External Subsystem Boundaries.** External Model Providers implement an abstract generation interface: request = task, selected runtime context, model identifier, effort, timeout and isolation configuration; response = output, status, elapsed time and available usage metadata. Provider internals, training, availability, billing accuracy and hidden reasoning are outside this specification.

External Publication Targets / Blog CMS implement an abstract publication interface: input = reviewed document plus destination metadata; response = acceptance or rejection plus an artifact reference. Hosting, authentication, rendering, distribution and publication authorization are outside this specification. Neither interface grants permission to publish or silently invoke models.

## 2. Terminology & Numbered Rule Inventory

A **runtime invariant** changes writing behavior. A **taxonomy contract** gives that behavior an eval-only stable ID, readable key and concise description. A **case** is a labelled prompt; a **contrastive sample** pairs violating and satisfying texts. A **bare profile** excludes ambient instructions, tools, configuration and session state. An **evaluation ballot** is one judge’s assessment of one output pair.

| Rule ID | Status | Normative Requirement |
| --- | --- | --- |
| SC-DW-001 | decided | Runtime artifacts MUST meet the budgets and separation contract in §4; current core usage is 3,904 / 4,096 B. |
| SC-DW-002 | decided | The core MUST contain exactly 12 consecutive invariants in §3 order; every invariant MUST satisfy the extraction criterion. |
| SC-DW-003 | decided | Taxonomy MUST independently map `DEV-WRITER-01..12` to the §3 keys, with descriptions of at most 300 Unicode runes. |
| SC-DW-004 | decided | Word-choice evaluation MUST use the §3 allowlists and language policy without injecting them into ordinary writer prompts. |
| SC-DW-005 | decided | Every taxonomy key MUST have positive and negative cases; contrastive samples MUST preserve their declared symptoms, terms and language controls. |
| SC-DW-006 | decided | Profile core bytes MUST equal canonical core bytes; coverage MUST be regenerated after core changes; skill changes MUST refresh `Skillfile.lock.json`. |
| SC-DW-007 | decided | Model calls MUST require explicit `--live`, bare isolation and an output directory outside tracked paths. |
| SC-DW-008 | decided | Reports MUST retain exact core identity, models, efforts, blind assignments, repetitions, wins, ties, regressions, failures and limitations. |
| SC-DW-009 | decided | Evolution MUST follow §3, and any failed conformance requirement MUST block promotion under §4. |
| SC-DW-010 | decided | Integrations MUST respect the abstract external interfaces and scope exclusions in §1. |

## 3. State Machine & Data Model

SC-DW-002 incorporates these behavioral contracts in this exact order. The summaries below are specification text; they do not expand or replace taxonomy descriptions.

| Invariant | Contract ID | Readable key | Behavioral contract summary |
| --- | --- | --- | --- |
| #1 | DEV-WRITER-01 | concrete-problem-opening | Lead the article and major conceptual sections with a concrete problem, tension, decision or result; place background afterward. |
| #2 | DEV-WRITER-02 | bounded-question-and-scope | State the question and coverage boundary early; invent no untested history or missing datasets. |
| #3 | DEV-WRITER-03 | scenario-first-progressive-example | Prefer one growing example unless samples are independent; introduce each code sample’s situation and expected behavior, then explain its result. |
| #4 | DEV-WRITER-04 | baseline-improvement-edge-case | Present baseline, useful improvement, then the limitation or alternative that changes the choice. |
| #5 | DEV-WRITER-05 | claim-adjacent-evidence | Place evidence in the same or adjacent paragraph; express its basis naturally, without stamps, repeated benchmarks or invented precision. |
| #6 | DEV-WRITER-06 | explicit-tradeoffs-and-boundaries | Explain benefit, concrete tradeoff or failure mode, and applicability boundary together locally. |
| #7 | DEV-WRITER-07 | proportional-semantic-headings | Use proportional conceptual headings; keep short notes prose-led. |
| #8 | DEV-WRITER-08 | consequence-close | End substantive prose with a supported decision, warning, next action or practical consequence before links or calls to action. |
| #9 | DEV-WRITER-09 | target-language-word-choice | Use natural target-language wording; retain foreign canonical terms, identifiers, proper names and verbatim quotations. |
| #10 | DEV-WRITER-10 | meaningful-domain-references | Explain concrete domain objects and relationships; preserve required literal tokens while introducing their roles. |
| #11 | DEV-WRITER-11 | named-actor-and-action | Name concrete actors and objects; preserve quantities, metric names, windows, conditions, negations and observed-versus-planned status. |
| #12 | DEV-WRITER-12 | stated-comparison-and-accounting | State both sides, baseline and quantities locally; label comparisons unverified when their measurement basis is missing. |

`taxonomy.json` is an array of `{id,key,description}` objects. Cases contain `id`, `label`, `prompt`, and `taxonomy` readable-key arrays; existing cases also carry `expected:{judgment,reason}`. Source cases MUST NOT contain contract IDs. The resolver adds IDs to derived reports.

`word-choice.json` has this exact field structure:

- `names`: `Android`, `Anthropic`, `Apple`, `Claude`, `Codex`, `Confluence`, `Docker`, `Git`, `GitHub`, `GitLab`, `Go`, `Google`, `Jira`, `Kotlin`, `Kubernetes`, `Linux`, `Markdown`, `Microsoft`, `Postgres`, `Python`, `Redis`, `Rust`, `SQLite`, `Swift`, `Windows`, `Xcode`.
- `languages.en.canonical`: `[]`.
- `languages.ru.canonical`: `AI`, `API`, `CD`, `CI`, `CLI`, `CPU`, `CSS`, `DNS`, `GPU`, `HTML`, `HTTP`, `HTTPS`, `ID`, `IDE`, `JSON`, `JWT`, `LLM`, `MCP`, `merge request`, `ML`, `open source`, `OS`, `PR`, `pull request`, `RAM`, `README`, `REST`, `SDK`, `SQL`, `SSH`, `TCP`, `TLS`, `UDP`, `UI`, `URL`, `UX`, `XML`, `YAML`.

Names match exact spelling; canonical terms match without case sensitivity. Entries MUST be nonempty, trimmed, matchable and duplicate-free within their arrays. Canonical entries MUST contain letters and exclude target-script letters. The scanner excludes code, blockquotes and other recognized non-prose; identifier-shaped exemptions apply. Target-script letters MUST exceed half of extracted prose letters. This script gate does not establish naturalness or translation quality.

**Case inventory:** `cases/` and `reports/coverage.json` contain **36 files: 17 positive and 19 negative**, covering all 12 keys with both labels. Counts by invariant are `3,2,4,4,4,4,2,2,2,5,2,2`. Embedded contrastive controls occur in the negative cases for #11 and #12: three samples each, spanning EN/RU, including held-out-labelled examples. They do not establish held-out model transfer.

A sample contains `{id,language,held_out,violating:{text,symptoms},satisfying:{text}}`, optionally with source provenance. Controls include evidence forward pointers, intervening paragraphs, independent examples, baseline ordering, recommendation boundaries and explained protocol identifiers.

`eval-suite.json` is `{name,core,tasks:[{id,language,kind,prompt}]}`; its name is `developer-writer-bare-ab-v1`, core `developer-writer`:

| Task | Language / kind | Control |
| --- | --- | --- |
| en-draft-cache | en / draft | Measured cache improvement, stale-price incident, bounded Go lookup and unverified savings. |
| ru-edit-token-study | ru / edit | Foreign-word cleanup, named actors, shared-cost accounting and exact factual preservation. |
| en-edit-modcon | en / edit | Accelerator progression, vendor-report provenance and unsupported benchmark boundaries. |

Lifecycle: `draft -> offline-gated -> bare-ab-evaluated -> synced-to-profile -> published`. Offline gating requires deterministic checks; evaluation requires SC-DW-007/008, without implying qualification. Synchronization precedes publication. Changed bytes return to `draft`; previous results remain associated with their original hash. Profile parity may be prepared before offline gating and MUST be rechecked at synchronization.

## 4. Closed Artifact, Budget & Refusal Contract

All paths are repository-relative. Under `cores/developer-writer/`, runtime input is `CORE.md`; eval artifacts are `taxonomy.json`, `word-choice.json`, `eval-suite.json`, `cases/` and `reports/`. `README.md` describes usage and evidence.

| Artifact | Contract |
| --- | --- |
| `cores/developer-writer/CORE.md` | UTF-8, nonempty, ≤4,096 B; current 3,904 B. |
| `agents/skills/semantic-core-developer-writer/SKILL.md` | Minimal routing, ≤2,048 B; current 1,280 B. |
| `cores/developer-writer/taxonomy.json` | Each description ≤300 Unicode runes, independent of runtime wording. |
| `agents/profiles/semantic-cores-devwriter/context/CORE.md` | Verbatim byte-copy of canonical core. |
| `cores/developer-writer/reports/coverage.json` | Derived resolver output, complete coverage `12/12`. |

Current core SHA-256 is `0672954ec840ec2ea5ca0cb50b67ca4315e6cf9fdbb711509d58e9065c9a4aa5`. This identifies the measured revision, not every future conforming revision.

Runtime core and skill MUST exclude contract IDs, taxonomy keys, coverage and harness instructions. Runtime skill directories MUST exclude eval/protocol references. Default loading MUST select only the requested core; eval opt-in MUST NOT append evaluation documents to `Prompt()`.

After core changes, regenerate coverage with:

```sh
go run ./cmd/semcore resolver cores/developer-writer --output cores/developer-writer/reports/coverage.json >/dev/null
```

The following closed classification governs drift refusals; listed diagnostics are existing implementation codes:

| Drift | Refusal codes |
| --- | --- |
| Budget or runtime contamination | `RUNTIME_BUDGET_EXCEEDED`, `SKILL_BUDGET_EXCEEDED`, `CONTRACT_ID_LEAK`, `EVAL_METADATA_LEAK`, `SKILL_EVAL_FILE_LEAK` |
| Numbering or taxonomy | `CORE_INVARIANTS_INVALID`, `INVARIANT_COUNT_MISMATCH`, `TAXONOMY_DESCRIPTION_TOO_LONG`, `DUPLICATE_CONTRACT_ID`, `DUPLICATE_TAXONOMY_KEY` |
| Case mapping or coverage | `CONTRACT_ID_IN_CASE`, `UNKNOWN_KEY`, `INCOMPLETE_CONTROL_COVERAGE` |
| Contrastive controls | `SAMPLES_MISSING`, `SAMPLE_SYMPTOM_ABSENT`, `SAMPLE_SYMPTOM_LEAKED`, `SAMPLE_TERM_DROPPED`, `SAMPLE_WORD_CHOICE_VIOLATION` |
| Profile parity | `CORE_DRIFT` |
| Word-choice policy/output | `POLICY_INVALID`, `FOREIGN_WORD_NOT_CANONICAL`, `TARGET_SCRIPT_NOT_DOMINANT` |
| Semantic or process drift lacking a CLI diagnostic | `SC_DW_CONTRACT_DRIFT` |

`SC_DW_CONTRACT_DRIFT` is specification-level, not an existing CLI code. Missing, unreadable or malformed inputs also fail under their existing diagnostics. Refusal blocks artifact promotion; it MUST NOT silently repair evidence or imply that ordinary writing requests require refusal.

## 5. Honest Threat Model

The relevant failures are instruction and evidence failures:

- **Judge Goodhart overfitting:** historical core snapshots grew from 3,114 B at `b684b3a` to 9,130 B at `4125e9a`—approximately `3.1 KB -> 9.1 KB`—while v27 remained non-qualifying. Growth is measured; attributing it to judge overfitting is a threat interpretation, not a proven causal result.
- **Provenance echoes:** early A/B wording produced “by reasoning”, measurement stamps and source-note commentary. Natural provenance requirements MUST NOT become output labels.
- **Factual drift:** verbose models invented “we did not measure X” disclaimers, strengthened conditional claims or narrowed metric names. Better rubric scores coexist with the full-roster `facts_preserved` decline.
- **Actor regression:** abstract boundary phrasing reduced `named-actor-and-action` by 12 points in the four-model extension and eight overall.
- **Thinking-budget cliffs:** default-thinking dense local 27B core arms timed out at 900 seconds in all three tasks; disabling thinking completed all six arms. This is configuration-specific evidence.
- **Zero-citation deletion traps:** `DW-07` and `DW-09` received zero links despite observable document-shape and lexical effects. Marker counts MUST NOT justify deletion alone. Markers and segmented envelopes remain eval-only; compatible links establish neither causal importance nor access to hidden reasoning.

## 6. Conformance Matrix

Run `go run ./cmd/semcore check --project . --core developer-writer`. Its sub-gates are `runtimeplane.GateCore`, conditional `GateSkill`, `cases.ValidateDir`, `resolver.Resolve`, `casesamples.Gate`, `profiles.Gate`, conditional `fixtures.Verify`, and `skills.LoadRuntimeContext`.

| Rule ID | Exact check sub-gates / Go packages | Cases and suite controls; additional assessment |
| --- | --- | --- |
| SC-DW-001 | `GateCore`, `GateSkill`, `LoadRuntimeContext`; `internal/runtimeplane`, `internal/skills` | All cases remain eval-only; inspect routing and runtime isolation. |
| SC-DW-002 | `Resolve`; `internal/resolver`, `internal/markers` | All 12 key groups and three tasks; semantic order and extraction require review. |
| SC-DW-003 | `ValidateDir`, `Resolve`; `internal/contracts`, `internal/cases`, `internal/resolver` | Every case key joins to its taxonomy contract; suite scoring uses the same taxonomy. |
| SC-DW-004 | `casesamples.Gate` invokes word-choice checks; `internal/wordchoice`, `internal/casesamples` | `target-language-word-choice-{positive,negative}.json`; `ru-edit-token-study`. Suite policy loading is outside `check`. |
| SC-DW-005 | `ValidateDir`, `Resolve`, `casesamples.Gate`; `internal/cases`, `internal/resolver`, `internal/casesamples` | All 36 cases; six embedded pairs; all suite tasks. |
| SC-DW-006 | `profiles.Gate`, `Resolve`; `internal/profiles`, `internal/resolver` | Coverage derives from every case. Saved coverage freshness and skill-lock refresh require separate comparison/review. |
| SC-DW-007 | No live-run sub-gate in `check`; `internal/eval` | All suite tasks; isolation, dry-run and blinded-pair tests. Review output-directory placement. |
| SC-DW-008 | No empirical-report sub-gate in `check`; `internal/eval`, `internal/markers` | All suite pairs and marker controls; reconcile manifests, ballots, failures and reports manually. |
| SC-DW-009 | All applicable sub-gates; corresponding `internal/*` packages | Re-run controls after changes; lifecycle and specification-level refusals require review. |
| SC-DW-010 | `LoadRuntimeContext` covers context selection only; `internal/skills`, `internal/eval` | Suite tasks exercise generation inputs; no publication-target control exists. Interface compliance requires review. |

Before committing, `go vet ./...`, `go test -race -count=1 ./...`, and the check command MUST pass. Passing offline gates establishes structural conformance, not successful writing behavior, empirical qualification or compliance with requirements explicitly assigned to review.
