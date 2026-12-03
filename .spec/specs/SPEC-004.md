<!-- axiloom-spec-sync: key=SPEC-004 type=spec state=accepted rev_no=2 rev_id=rev_qfey7ylzz3qyur5quj33lklidy -->

> **Key:** `SPEC-004` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Revision:** `r2` (`rev_qfey7ylzz3qyur5quj33lklidy`)
> **Grounded On:** [SPEC-001](./SPEC-001.md)
> **Supports:** [CONF-002](./CONF-002.md), [CONF-003](./CONF-003.md), [CONF-004](./CONF-004.md)

# SPEC-004: Pure Go Stdlib CLI (semcore) & Runtime-Plane Budget Gate

The uppercase keywords MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT, RECOMMENDED, NOT RECOMMENDED, MAY, and OPTIONAL carry the requirement levels defined by [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119), subject to the uppercase-only clarification in [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174). Lowercase usage has ordinary descriptive meaning.

## 1. Scope & Non-Goals

This specification defines the `semcore` single-binary CLI, built from `cmd/semcore` in module `github.com/relux-works/semantic-cores`, using Go 1.25 and only the Go standard library and packages belonging to that module. The repository MUST contain zero third-party Go module dependencies and zero Python scripts.

`semcore check` orchestrates deterministic offline validation. Individual subcommands expose gates, coverage resolution, fixture management, runtime loading, discovery, evaluation, and marker diagnostics. Runtime-plane limits are inclusive: `CORE.md <= 4096 B` and `SKILL.md <= 2048 B`. Runtime skill directories MUST exclude eval/protocol reference files.

The following are **Out-of-Scope Abstract Interfaces**:

- **External Model Execution Providers**: inference, authentication, billing, and provider availability.
- **External Git/Blog Corpus Hosts**: remote corpus storage, transport availability, and upstream content.
- **Operator Build/CI Orchestrators**: installation, scheduling, credentials, and execution environments.

Selector strings and endpoint defaults below describe CLI compatibility, not external-interface implementations. Concrete host references appear only as non-normative default snapshots.

Normative requirements describe conformance targets. Explicitly identified implementation gaps are observations, not exceptions granting conformance.

## 2. Terminology & Numbered Rule Inventory

A **byte budget** counts original file bytes, including whitespace and line endings. The **runtime plane** contains writing instructions and minimal routing. The **eval plane** contains taxonomy, labelled cases, policies, reports, and diagnostic protocols. A **gate violation** is a measured defect; a **gate error** prevents reliable measurement.

| Rule ID | Status | Normative Requirement |
| --- | --- | --- |
| SC-CLI-001 | decided | The CLI MUST build as one Go 1.25 binary using standard-library and same-module packages only; third-party Go modules MUST NOT be required. |
| SC-CLI-002 | decided | Repository tooling MUST NOT contain or require Python scripts. |
| SC-CLI-003 | decided | Dispatch, flags, defaults, argument handling, and output channels MUST follow §4. |
| SC-CLI-004 | decided | Exit status MUST be `0` for pass/help, `1` for gate/runtime failure, and `2` for usage/flag parsing failure. |
| SC-CLI-005 | decided | Every external model call MUST require explicit `--live`; omission MUST execute an offline dry run. |
| SC-CLI-006 | decided | `resolver` and `gate-word-choice` MUST accept their positional target before or after value-bearing flags. |
| SC-CLI-007 | decided | Default core gating MUST reject unreadable, missing, invalid UTF-8, whitespace-only, oversized, or detected eval-contaminated content. |
| SC-CLI-008 | decided | Default skill gating MUST enforce the 2048-byte limit, UTF-8 readability, detected eval-metadata exclusion, and forbidden reference-file exclusion. |
| SC-CLI-009 | decided | `check` MUST execute the eight stages in §3 sequentially and stop at the first executed-stage failure. |
| SC-CLI-010 | decided | Optional-stage execution MUST follow the precise existence predicates in §3; skipped stages MUST NOT be represented as verified. |
| SC-CLI-011 | decided | Default runtime loading MUST read only the selected core; explicit guidance MAY augment the prompt, while eval documents MUST remain outside `Prompt()`. |
| SC-CLI-012 | decided | Text/JSON serialization and diagnostic forwarding MUST follow §§3–4; JSON gate output MUST retain failure status. |
| SC-CLI-013 | decided | Report/artifact publication MUST use atomic replacement with private files (`0600`) and private created directories (`0700`), including replacement of existing destinations. |
| SC-CLI-014 | decided | Conformance verification MUST include `go vet ./...` and `go test -race -count=1 ./...` over all 12 packages, with coverage gaps disclosed. |

## 3. State Machine & Data Model

`check` derives `coreDir = project/cores/core`, `skillDir = project/agents/skills/semantic-core-<core>`, and `fixDir = project/fixtures/blog`. Its exact execution order is:

| Stage | Operation | Success condition |
| --- | --- | --- |
| 1 | `runtimeplane.GateCore(coreDir/CORE.md, 4096)` | No error or violations. |
| 2 | `runtimeplane.GateSkill(skillDir, 2048)` | Executed only when `os.Stat(skillDir)` succeeds; no error or violations. |
| 3 | `cases.ValidateDir(coreDir/cases)` | Case validation succeeds. |
| 4 | `resolver.Resolve(coreDir)` | Taxonomy, invariant numbering/count, readable keys, and positive/negative coverage resolve. |
| 5 | `casesamples.Gate(coreDir)` | No error or contrastive-control violations. |
| 6 | `profiles.Gate(project)` | Both fixed writer packages validate; developer-writer core bytes match. |
| 7 | `fixtures.Verify(fixDir)` | Executed only when `os.Stat(fixDir)` succeeds; manifest and complete file inventory verify. |
| 8 | `skills.LoadRuntimeContext(project, core, nil, false)` | Selected runtime core loads without eval opt-in. |

Each executed stage prints an `OK:` line to stdout only after passing. Failure prints diagnostics to stderr and returns `1`; prior success lines remain visible. Stages 2 and 7 skip on **any** `Stat` error, including permission errors. This conditional orchestration is not an unconditional fail-closed filesystem inventory.

Profile validation remains tied to the fixed developer-writer packages even when `--core` selects another core. Fixture verification remains tied to `fixtures/blog`.

The dispatch tree has 13 canonical top-level commands:

`check`, `gate-runtime-plane`, `validate-cases`, `resolver`, `gate-word-choice`, `gate-case-samples`, `gate-profiles`, `verify-fixtures`, `pin-fixtures`, `runtime`, `discover`, `eval`, `markers`.

`load` aliases `runtime`. Top-level `help`, `-h`, and `--help` select help. `eval` dispatches to `run`, `judge`, or `report`; `markers` dispatches to `tag`, `verify`, `run`, or `review`.

Serialization uses two-space-indented `encoding/json` output with a final newline:

| Output | Model |
| --- | --- |
| Resolver | `core`, `runtime_invariant_count`, `cases`, `contracts`, `coverage_matrix`, `coverage`; rows retain keys, IDs, labels, control lists/counts, and coverage ratios. |
| Word choice | `language`, `script`, `target_letters`, `total_letters`, `foreign_words`, `canonical`, `names`, `identifiers`, `violation_count`, `violations`. |
| Case samples | `core`, `cases_with_samples`, `samples`, `held_out_samples`, `languages`, `mechanical_checks`, `preserved_terms`, `violation_count`, `violations`. |
| Runtime JSON | `core`, `runtime_path`, `role_guidance`, `evaluation_opt_in`, `loaded_paths`, `prompt`. |
| Discovery | `cores`: sorted names; `skills`: sorted objects containing `name`, `core`, `path`. |
| Marker verification | `arm`, `passed`, structural counts, `rule_counts`, optional `violations`; reconstructed article text is omitted. |

Text gates emit success summaries or located violations. Runtime text emits `Prompt()` with a terminating newline. Multiple prompt components are joined with a blank line. Eval opt-in loads taxonomy, cases, and reports as separate documents; it does not append them to the prompt.

## 4. Closed CLI, Flag, Exit-Code & Refusal Contract

In the table, `s`, `i`, `b`, `d`, and `s[]` mean string, integer, boolean, Go duration, and repeatable string. `N` means the exact string `developer-writer`; `C` means `cores/developer-writer`. Empty strings are written `""`.

Every leaf uses Go `flag.ContinueOnError`. Flags accept Go’s single/double-dash and `name=value` forms. Implicit `-h`/`--help` requests have no stored value. Except for the two reordered commands, parsing stops at the first positional argument. Unused positional arguments are currently ignored; no global flags exist.

| Command | Complete explicit flags: type=default | Consumed positional arguments | Successful stdout |
| --- | --- | --- | --- |
| `check` | `--project s="."`; `--core s=N` | None | Sequential stage summaries. |
| `gate-runtime-plane` | `--max-bytes i=4096`; `--skill-dir s=""`; `--max-skill-bytes i=2048` | First target, default `C` | Core path and byte-count summary. |
| `validate-cases` | None | First directory, default `cores/developer-writer/cases` | Validated case count. |
| `resolver` | `--output s=""` | First core directory/name, default `C` | Coverage JSON, also written when output is nonempty. |
| `gate-word-choice` | `--language s=""`; `--core s=C`; `--format s="text"` | Required first text file | Text summary or report JSON. |
| `gate-case-samples` | `--format s="text"` | First core directory/name, default `C` | Text summary or report JSON. |
| `gate-profiles` | `--project s="."` | None | Profile/parity summary. |
| `verify-fixtures` | None | First directory, default `fixtures/blog` | Count and pinned commit. |
| `pin-fixtures` | `--repo s` (non-normative shipped default: `https://github.com/relux-works/blog`) | Required commit; second output directory defaults to `fixtures/blog` | Count, source, commit, destination. |
| `runtime`, alias `load` | `--project s="."`; `--core s=N`; `--role-guidance s[]=[]`; `--evaluation b=false`; `--json b=false` | None | Runtime prompt or metadata JSON. |
| `discover` | `--project s="."` | None | Discovery JSON. |
| `eval` | None | Required subtree selector | None at dispatcher. |
| `eval run` | `--suite s=""`; `--out s=""`; `--core s=C`; `--harnesses s="all"`; `--roster s="default"`; `--local-url s="http://127.0.0.1:8099/v1/chat/completions"`; `--local-no-think b=false`; `--continue-on-error b=false`; `--live b=false`; `--timeout d=10m0s` | None | Live state, record count, output directory. |
| `eval judge` | `--run-dir s=""`; `--harness s="claude"`; `--model s=""`; `--effort s=""`; `--concurrency i=4`; `--live b=false`; `--timeout d=10m0s` | None | Live state, pair count, judge selector/model. |
| `eval report` | `--run-dir s=""`; `--out s=""` | None | Markdown report, also written when output is nonempty. |
| `markers` | None | Required subtree selector | None at dispatcher. |
| `markers tag` | `--core s=C`; `--prefix s="DW"`; `--out s=""` | None | Tagged bytes, or write summary when output is nonempty. |
| `markers verify` | `--core s=C`; `--prefix s="DW"`; `--arm s="tagged-seg"`; `--response s=""` | None | Verification JSON, including failed verification. |
| `markers run` | `--suite s="cores/developer-writer/eval-suite.json"`; `--out s=""`; `--core s=C`; `--prefix s="DW"`; `--harnesses s="claude,codex"`; `--live b=false`; `--timeout d=10m0s` | None | Live state, cell count, output directory. |
| `markers review` | `--run-dir s=""`; `--harness s="claude"`; `--model s=""`; `--effort s=""`; `--live b=false`; `--timeout d=8m0s` | None | Live state, pair count, reviewer selector/model. |
| `help`, `-h`, `--help` | None | None | Empty; usage goes to stderr. |

`--language` supports `en`, `ru`, `uk`, `hy`, `ka`. Only exact `--format=json` selects JSON; all other strings currently select text.

`eval run` requires nonempty `--suite` and `--out`. Roster values are `default`, `full`, `extension`, `full13`. Harness filtering uses comma-separated selector tokens, with `openai-compat` mapped to `local`; an empty selection fails. Judge/reviewer selection must resolve to exactly one default-roster entry. Empty model/effort overrides retain that entry’s values. Judge concurrency below one becomes one.

`eval judge`, `eval report`, and `markers review` require `--run-dir`; `markers run` requires `--out`; `markers verify` requires `--response`. Missing required values return `2`.

`gate-runtime-plane` accepts an existing file or directory; names resolve beneath `cores/`. Resolver-based commands accept core directories/names, not a `CORE.md` filename. Nonpositive budget overrides reset to their respective defaults; positive values replace the defaults without an upper bound.

All usage, flag errors, and runtime errors go to stderr. JSON gate violations go to stdout without an additional text summary; their exit status remains `1`. Text violations and summaries go to stderr.

| Exit | Contract and observed exception |
| --- | --- |
| `0` | Successful operation or top-level help. SC-CLI-004 also requires successful leaf help. |
| `1` | Gate violation, verification failure, I/O failure, model-selection failure, execution failure, or invalid runtime data. |
| `2` | Missing/unknown command, missing required option/argument, flag parse failure, or unknown roster. Current leaf help also returns `2` because `flag.ErrHelp` is treated as a parse error; this violates SC-CLI-004. |

The following table is closed for codes introduced directly by `cmd/semcore/*.go` and `internal/runtimeplane/gate.go`. Imported errors are forwarded unchanged, rather than translated into this local vocabulary.

| Code or uncoded diagnostic family | Trigger | Exit |
| --- | --- | --- |
| `CORE_MISSING` | Core file absent. | `1` |
| `CORE_READ_ERROR` | Core read failure or invalid UTF-8. | `1` |
| `CORE_EMPTY` | Core contains only whitespace. | `1` |
| `RUNTIME_BUDGET_EXCEEDED` | Core bytes exceed effective limit. | `1` |
| `SKILL_MISSING` | Selected skill lacks `SKILL.md`. | `1` |
| `SKILL_READ_ERROR` | Skill read/UTF-8/walk failure. | `1` |
| `SKILL_BUDGET_EXCEEDED` | Skill document exceeds effective limit. | `1` |
| `CONTRACT_ID_LEAK` | Canonical eval contract ID detected. | `1` |
| `EVAL_METADATA_LEAK` | Configured eval-metadata expression detected. | `1` |
| `SKILL_EVAL_FILE_LEAK` | Forbidden relative file name detected. | `1` |
| `REPORT_WRITE_ERROR` | Resolver output write fails. | `1` |
| `SUITE_INVALID` | `eval run` cannot decode suite JSON. | `1` |
| `UNSUPPORTED_HARNESS` | Marker-run roster parser encounters unknown selector. | `1` |
| `JUDGE_EXEC_FAILED`, `JUDGE_EXTRACT_FAILED`, `JUDGE_JSON_INVALID` | Judge execution, extraction, or JSON decoding fails. | `1` |
| `REVIEW_EXEC_FAILED`, `REVIEW_EXTRACT_FAILED`, `REVIEW_JSON_INVALID` | Reviewer execution, extraction, or JSON decoding fails. | `1` |
| `UNKNOWN_PAIR` | Judgment references no blind assignment. | `1` |
| Uncoded usage/parse/unknown-command/unknown-roster diagnostics | Invalid invocation; parser diagnostics retain Go wording. | `2` |
| Uncoded invalid judge/reviewer harness or empty roster | Selection cannot produce required model entries. | `1` |
| Forwarded package, filesystem, or JSON errors | Delegated operation fails. Marker suite decoding is forwarded without `SUITE_INVALID`. | `1` |

Runtime violations format as `CODE: source:line:column: detail`, or `CODE: source: detail` without a location. Lines and rune columns start at one. Contract IDs match `\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-[0-9]+\b`. Metadata detection covers taxonomy, contract/case IDs, coverage, eval metadata/routing/protocol, case-to-invariant mapping, citation matrices, scoring instructions, evaluation criteria, and configured harness-command markers. Scan results sort by byte position, code, then detail.

Skill walking excludes the root `SKILL.md` and `agent-skill.json` from filename checks. Every other file’s slash-normalized relative path is tested case-insensitively for `eval|evaluation|taxonomy|judge|mutation|protocol|rubric`. Sibling contents are not scanned. Empty skills are not independently rejected by this gate.

SC-CLI-013 requires a same-directory private temporary file, completed write/close, and atomic rename; failure must preserve the previous destination. The inspected implementation does not meet this requirement: resolver and eval-report outputs use direct `0644` writes; marker tagging and `WriteJSON0600` use direct writes. Creation modes do not tighten existing files or directories.

## 5. Honest Threat Model

Third-party dependencies would expand the supply chain and invalidate SC-CLI-001. Neither `check` nor the runtime gate inventories module dependencies or Python tooling; these are separate repository conformance obligations.

External model execution can spend money and expose prompt material or credentials. Each evaluation/judging/diagnostic/review path defaults to `--live=false`. Dry runs may create local artifacts and isolation directories. Fixture pinning is a separate explicit Git operation that can access the network without `--live`; it is not model execution.

Flag placement can silently change script behavior. Only `resolver` and `gate-word-choice` reorder arguments. Other commands stop parsing flags at the first positional argument, potentially ignoring trailing options.

Optional-directory absence can produce a successful `check` without skill or fixture validation. Present, stat-able paths enter their gates and fail on defects. Permission-related `Stat` failures also skip those stages. Successful output therefore establishes only the stages actually executed.

Eval and marker artifacts can contain sensitive prompts, outputs, or raw diagnostics. New directories/files generally request `0700`/`0600`, but direct writes, existing permissions, and non-atomic replacement remain exposure surfaces. Judge/review JSON errors also print raw model output to stderr.

Positive `--max-bytes` and `--max-skill-bytes` values can weaken standalone budgets arbitrarily. Such a pass does not establish default-budget conformance. `check` uses fixed defaults.

Leak scanning is lexical and filename-based. It does not prove semantic purity, inspect every sibling’s contents, or enforce skill nonemptiness. Runtime loading does not itself execute the budget gate. Eval opt-in and explicit guidance require separate trust assessment.

## 6. Conformance Matrix

The exact test functions below exist in `cmd/semcore/main_test.go` and `internal/runtimeplane/gate_test.go`. “Gap” means those files contain no direct assertion of the stated requirement; successful smoke execution is not exhaustive proof.

| Rule ID | Exact existing test evidence | Remaining gap |
| --- | --- | --- |
| SC-CLI-001 | None in these files. | Dependency/build inventory. |
| SC-CLI-002 | None in these files. | Repository tooling inventory. |
| SC-CLI-003 | `TestCLICheckAndSubcommands` | Most dispatch branches, defaults, flags, argument failures, aliases. |
| SC-CLI-004 | `TestCLICheckAndSubcommands` checks successful `0` returns. | Failure exits and help; known leaf-help violation. |
| SC-CLI-005 | `TestCLICheckAndSubcommands` runs `eval run` without `--live`. | Direct no-execution assertions for every model-call path. |
| SC-CLI-006 | `TestCLICheckAndSubcommands` tests resolver trailing `--output`. | Word-choice ordering and both equivalent orders. |
| SC-CLI-007 | `TestGateCoreLiveRepoPasses`; `TestGateCoreRejectsLeaksAndBudget` | Missing/read/UTF-8/empty cases and exact byte boundary. |
| SC-CLI-008 | `TestGateSkillLiveRepoPasses`; `TestGateSkillRejectsEvalRoutingAndEvalFiles` | Oversize boundary, missing/read/UTF-8 cases, filename exclusions. |
| SC-CLI-009 | `TestCLICheckAndSubcommands` | Failure injection proving order and early termination. |
| SC-CLI-010 | `TestCLICheckAndSubcommands` exercises present repository paths. | Absent paths and other `Stat` failures. |
| SC-CLI-011 | `TestCLICheckAndSubcommands` invokes runtime JSON. | Explicit loaded-file and prompt-isolation assertions. |
| SC-CLI-012 | `TestCLICheckAndSubcommands` checks a nonempty resolver report. | JSON schemas, channels, newline behavior, failed-report status. |
| SC-CLI-013 | None in these files. | Atomicity, existing permissions, preservation on failure; implementation gap. |
| SC-CLI-014 | No individual test establishes this workflow. | Required full verification commands and recorded results. |

Required verification is `go vet ./...`, `go test -race -count=1 ./...`, and `go run ./cmd/semcore check --project . --core developer-writer`.

The 12-package scope is `cmd/semcore` plus `internal/{cases,casesamples,contracts,eval,fixtures,markers,profiles,resolver,runtimeplane,skills,wordchoice}`. Passing these commands does not close unasserted requirements automatically.
