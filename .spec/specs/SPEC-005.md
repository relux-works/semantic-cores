<!-- axiloom-spec-sync: key=SPEC-005 type=spec state=accepted rev_no=2 rev_id=rev_drex6faehc22odzeqmfecn734y -->

> **Key:** `SPEC-005` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Revision:** `r2` (`rev_drex6faehc22odzeqmfecn734y`)
> **Grounded On:** [AXIOM-001](./AXIOM-001.md)
> **Supports:** [ADR-004](./ADR-004.md), [CONF-003](./CONF-003.md), [SPEC-006](./SPEC-006.md)

# SPEC-005: Bare-Profile Multi-Harness A/B Evaluation, Blinded Judging & Reversible Diagnostic Markers

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 [RFC 2119] [RFC 8174] when, and only when, they appear in all capitals, as shown here.

This spec describes the `semcore eval {run,judge,report}` and `semcore markers {tag,verify,run,review}` commands, packages `internal/eval` and `internal/markers`, and the suite file `cores/<core>/eval-suite.json`. Where `docs/eval.md` and the Go source disagree, the Go source wins.

## 1. Scope & Non-Goals

**Two-tier architecture.**

- **Tier 1:** deterministic offline gates (`semcore check`), defined in SPEC-001 and SPEC-004. They make zero model calls and are out of scope here.
- **Tier 2 (this spec):**
  - (a) isolated bare-profile A/B runs with matched `baseline` and `core` arms, across CLI harnesses (`claude`, `codex`, `agy`) and a `local` OpenAI-compatible HTTP harness;
  - (b) blinded A/B judge packets, independent judge runs, and unblinded reports;
  - (c) reversible, eval-only `[PREFIX-NN]` diagnostic markers, checked across three matched arms.

**Out-of-scope abstract interfaces.** This spec defines only the contracts at these boundaries:

- **External Model Execution Provider (EMEP).** It accepts a prompt and isolation inputs, and returns text, optionally with usage telemetry.
  - *CLI runner:* argv, stdin, env and cwd in; stdout, stderr and an exit code out.
  - *HTTP inference server:* an OpenAI-compatible `POST /v1/chat/completions`.
  - Claude Code, Codex CLI, Antigravity CLI and `llama-server` are non-normative adapter examples only.
- **Host Credential / Profile Store (HCPS).** Provider login state, which lives outside the evaluator. An implementation MUST NOT read, copy, hash or log HCPS contents. It MAY expose them by reference only: a symlink or an inherited `HOME`.

**Non-goals.**

- Statistical significance: the runs use a single repetition.
- Producing runtime artefacts: markers never reach production `CORE.md`.
- Enforcing that judges come from a different model family (see SC-EVAL-015).
- **Epistemic non-goal:** a valid marker link is an *inspectable consistency claim* between a text segment and a rule. It is NEVER causal provenance, attribution, or proof of chain-of-thought.

## 2. Terminology & Numbered Rule Inventory

**Terms**

- **Pair:** one `(task, spec)` combination.
- **Cell:** one `(pair, arm)` execution.
- **Spec:** the tuple `(harness, model, effort[, base_url, disable_thinking, timeout])`.
- **Family:** the provider lineage of a harness (`claude`, `codex`, `agy`, `local`).

| Rule ID | Status | Normative Requirement |
|---|---|---|
| SC-EVAL-001 | decided | Model calls MUST NOT happen without `--live`. A dry run MUST still prepare and tear down every cell's isolation, and MUST emit `[DRY-RUN <pair_id> <arm>/<model>]` as the arm text. |
| SC-EVAL-002 | decided | Each cell MUST get a fresh scratch directory: `MkdirTemp(tmpBase,"semcore-bare-")`, chmod `0700`, with `work/` (`0700`) as the cwd. It MUST refuse with `SCRATCH_HOME` if tmpBase is inside the real HOME (after resolving symlinks), and with `SCRATCH_GIT` if any ancestor contains `.git`. |
| SC-EVAL-003 | decided | The child env MUST be built from an allowlist (§4.1) plus per-adapter overrides. Every other inherited variable MUST be dropped. |
| SC-EVAL-004 | decided | `Cleanup` MUST remove the auth link only if `Lstat` shows it is a symlink, then `RemoveAll(scratch)`. It MUST run after every cell, live or dry. A cleanup error is a cell error. |
| SC-EVAL-005 | decided | Arm parity: `baseline` MUST carry no core text. `core` MUST carry exactly the `CORE.md` bytes, or refuse with `CORE_EMPTY`. Any arm other than `baseline` or `core` MUST be refused with `INVALID_ARM`. |
| SC-EVAL-006 | decided | Roster presets: `default` = 3 (`claude-opus-5-5`, `gpt-6.1-sol`, `gemini-4-argon-high`, all `high`); `full` = 8; `extension` = 5 (4 Gemini 4 models + `local` `qwen3.8-27b`, with per-spec timeouts of 12/12/10/10/15 min); `full13` = `full`+`extension`. Any other `--roster` value MUST exit 2. `--harnesses` filters the preset, with `openai-compat` as an alias for `local`. An empty selection MUST exit 1. |
| SC-EVAL-007 | decided | `ValidateSpec` MUST enforce the model prefixes in §4.3 and effort ∈ {`high`,`xhigh`,`max`} for `claude`, `codex` and `agy`. `local` requires a non-empty model and a `base_url` that is empty or starts with `http://` or `https://`. Effort is not checked for `local`. |
| SC-EVAL-008 | decided | `local` calls MUST be serialized by a single process-wide mutex, so at most 1 is in flight. Defaults: URL `http://127.0.0.1:8099/v1/chat/completions`, `max_tokens=8192`, response read capped at 16 MiB. `--local-no-think` MUST send `chat_template_kwargs.enable_thinking=false`. |
| SC-EVAL-009 | open | Restricting the `local` endpoint to loopback, or otherwise guarding against SSRF, is NOT enforced: any `http(s)` URL is accepted. |
| SC-EVAL-010 | decided | With `--continue-on-error`, a failed cell MUST be recorded with `exit_code`, `error` and any raw stdout/stderr (as `<arm>-raw.stdout/.stderr`, mode `0600`). A pair with any failed arm MUST get no blind assignment and no packet. Without the flag, the first error aborts and nothing is written to `manifest.json` or `blind-key.json`. The per-call timeout is `spec.timeout` if set (> 0), else `--timeout` (default 10 min). |
| SC-EVAL-011 | decided | `pair_id` = `<task>__<harness>`. It becomes `<task>__<harness>__<slug(model)>` when the roster has more than one spec for a harness, or the harness is `local`. `slug` replaces `/`, `:` and space with `-`. Tasks run in sequence; pairs within a task run concurrently with at most 4 at a time; arms run in order `baseline`→`core`. Records MUST be appended in roster order. |
| SC-EVAL-012 | decided | Every artefact MUST be written with mode `0600` and every directory with `0700`. The one exception is the optional `eval report --out` file, which is `0644`. |
| SC-EVAL-013 | decided | For each successful pair, the A/B order MUST come from `crypto/rand` (a fair bit). The mapping MUST be stored only in `blind-key.json`. A judge packet MUST contain only the `pair_id`, taxonomy `key: description` lines, the task prompt, and Candidate A and B texts. |
| SC-EVAL-014 | decided | A judge's harness MUST be in {`claude`,`codex`,`agy`} and MUST pass `ValidateSpec`. The judge MUST run in an isolated `baseline` arm with the packet as the user prompt. One outer code fence MAY be stripped. Output MUST parse as `JudgeScore`. `pair_id`, `judge_harness` and `judge_model` MUST be overwritten from the filename and spec. Results go to `judgments/<pair_id>__by-<harness>.json`. |
| SC-EVAL-015 | open | Each pair SHOULD be scored by two judges from different families, each from a family other than the writer's. Running both judges is an operator procedure and is not enforced. A second judge on the same harness overwrites the first judge's file. |
| SC-EVAL-016 | decided | Unblinding MUST map A/B back to baseline/core through the assignment, and MUST refuse a `pair_id` mismatch (`PAIR_ID_MISMATCH`) or a judgment with no key entry (`UNKNOWN_PAIR`). A winner other than `A` or `B` maps to `tie`. `max_total = 2 × max(len(arm_a_scores), len(arm_b_scores))` and `delta = core_total − baseline_total`. Report rows MUST be sorted by (pair, judge_harness, judge_model) and followed by win/tie totals. |
| SC-EVAL-017 | decided | Live cells MUST record `MechanicalMetrics` and normalized `TokenUsage` (§3.3). Word choice is checked only when a policy loads for the task language. |
| SC-EVAL-018 | open | The output directory SHOULD lie outside tracked paths. No code enforces this, and there is no `OUT_DIR_INSIDE_REPO` code. |
| SC-EVAL-019 | open | Suite validation covers only JSON decoding (`SUITE_INVALID`). Empty `tasks`, duplicate `id` (which collide into the same files), and the `kind`/`language` domains are not checked. |
| SC-MARK-001 | decided | The prefix MUST match `^[A-Z]{2,6}$` (default `DW`), else `INVALID_PREFIX`. |
| SC-MARK-002 | decided | The source MUST be non-empty after trimming (`CORE_EMPTY`) and MUST NOT already contain `\[[A-Z]{2,6}-[0-9]{2,3}\]` (`SOURCE_ALREADY_TAGGED`). |
| SC-MARK-003 | decided | Lines matching `^([1-9][0-9]*)\.\s+(.+)$` MUST be numbered 1..N consecutively (`NON_CONSECUTIVE_INVARIANT`), with N ≥ 1 (`NO_INVARIANTS_FOUND`). Anchors (the first 48 runes of the trimmed body) MUST be unique (`AMBIGUOUS_ANCHOR`). |
| SC-MARK-004 | decided | Tagging inserts `[<P>-%02d] ` immediately before the body and leaves the original `N.<ws>` untouched. Every other line is kept byte-for-byte. |
| SC-MARK-005 | decided | `TagCore` MUST untag its own output and require byte equality and an identical SHA-256 (`REVERSIBILITY_CHECK_FAILED`, `REVERSIBILITY_HASH_MISMATCH`). `UntagCore` with zero matched lines MUST fail with `NO_MARKERS_STRIPPED`. |
| SC-MARK-006 | decided | The tagged copy MUST NOT be written into a production `CORE.md`. It exists only in memory, on stdout, at the `--out` path, or in the run directory as `tagged-core.eval.md` and `tagged-units.json`. |
| SC-MARK-007 | decided | Three arms run per pair in order `clean-prod`, `clean-seg`, `tagged-seg`, all through isolation arm `core`. `clean-*` load the untagged core (recording `source_sha256`); `tagged-seg` loads the tagged core (recording `tagged_sha256`). `clean-prod` uses the writer base prompt; the `*-seg` arms use the JSON-envelope base prompt (§4.4). |
| SC-MARK-008 | decided | For the `*-seg` arms, the envelope MUST parse after optional fence stripping (`ENVELOPE_INVALID`) and contain ≥ 1 segment (`EMPTY_SEGMENTS`). Reconstruction = trimmed non-empty segment texts joined with `"\n\n"`. An empty segment yields `EMPTY_SEGMENT_TEXT`. |
| SC-MARK-009 | decided | `clean-prod` output MUST be non-empty (`EMPTY_OUTPUT`) and MUST NOT contain marker syntax (`CROSS_ARM_LINK`). |
| SC-MARK-010 | decided | `clean-seg` MUST emit zero links. Every link emitted there is a `CROSS_ARM_LINK`. |
| SC-MARK-011 | decided | Each `tagged-seg` link MUST: be unique within its segment (`DUPLICATE_SEGMENT_LINK`); name a known unit (`PHANTOM_MARKER_ID`); have a non-empty quote (`EMPTY_SOURCE_QUOTE`); and have a trimmed quote that is an exact, case-sensitive substring of that unit's untagged body (`SOURCE_QUOTE_MISMATCH`). |
| SC-MARK-012 | decided | Segment text in any `*-seg` arm MUST NOT contain marker syntax (`MARKER_LEAK_IN_PROSE`, which counts toward `cross_arm_count`). |
| SC-MARK-013 | decided | `links: []` is valid abstention. `rule_counts` MUST start every unit at 0. `passed` ⇔ zero violations and non-empty reconstruction. |
| SC-MARK-014 | decided | A quality-parity blind packet compares `clean-prod` (as `baseline`) with the reconstructed `tagged-seg` (as `core`) and reuses SC-EVAL-013. |
| SC-MARK-015 | decided | A Layer 3 link-review packet MUST be emitted only when `tagged-seg` parsed. It asks for one of {`compatible`,`contradicted`,`insufficient-evidence`} per link, plus `observable_omissions`. Output goes to `link-reviews/<pair>__by-<harness>.json`. Review JSON is checked for syntax only. |
| SC-MARK-016 | decided | Reports MUST NOT read link compatibility as causation. They MUST NOT treat zero citations as evidence that a rule is inert or can be deleted. |
| SC-MARK-017 | open | Quotes must be 3–12 words, but this is stated only in the prompt. The verifier accepts any non-empty substring. |

## 3. State Machine & Data Model

### 3.1 Suite / Spec

```json
Suite {"name":str,"core":str,"tasks":[Task]}
Task  {"id":str,"language":str,"kind":"draft"|"edit","prompt":str}
Spec  {"harness":"claude"|"codex"|"agy"|"local","model":str,"effort":str,
       "base_url"?:str,"disable_thinking"?:bool,"timeout_ns"?:int64}
```

### 3.2 Run artefacts

```json
RunManifest {"created_at_utc":RFC3339,"suite_name":str,"core":str,"core_sha256":hex64,
             "core_bytes":int,"live":bool,"roster":[Spec],"records":[RunRecord]}
RunRecord   {"pair_id":str,"task_id":str,"language":str,"spec":Spec,"arm":"baseline"|"core",
             "core_sha256"?:hex64 /*core arm only*/,"core_bytes":int,"live":bool,
             "duration_ms":int,"exit_code":int,"error"?:str,"usage":UsageStats,
             "output_file":"outputs/<pair>/<arm>.md","mechanical":MechanicalMetrics,"env_keys":[str]}
MechanicalMetrics {"bytes":int,"words":int,"headings":int /*(?m)^#{1,6}\s+\S*/,
             "bullet_lines":int /*(?m)^[ \t]*(?:[-*+]|\d+\.)\s+\S*/,
             "word_choice_checked":bool,"word_choice_violations":int}
```

**`UsageStats` (`TokenUsage`)**

```json
{"input_tokens":int,"cache_read_tokens":int,"cache_creation_tokens":int,
 "output_tokens":int,"reasoning_tokens":int,"reasoning_chars"?:int,"cost_usd"?:float,"parsed":bool}
```

`input_tokens` excludes cached tokens.

| Source | Normalization |
|---|---|
| `claude` | `input_tokens`; `cache_read_input_tokens`; `cache_creation_input_tokens`; reasoning = `output_tokens_details.thinking_tokens`; cost = `total_cost_usd`; for an array, the last element |
| `codex` | Sum over `turn.completed`: uncached = `input_tokens − cached_input_tokens − cache_write_input_tokens`, floored at 0. `reasoning_chars` = Σ text length of `item.completed` items with type `reasoning` |
| `agy` | `usage.{input_tokens (uncached), cache_read_tokens, output_tokens, thinking_tokens}` |
| `local` | uncached = `prompt_tokens − prompt_tokens_details.cached_tokens`. `reasoning_chars` = `len(reasoning_content)` + stripped `<think>…</think>` chars (an unclosed block counts to the end) |

### 3.3 Blinding / judging

```json
BlindKey        {"core":str,"assignments":[BlindAssignment]}
BlindAssignment {"pair_id","task_id","harness","model","effort","arm_a":Arm,"arm_b":Arm}
JudgeScore      {"pair_id","judge_harness","judge_model","arm_a_scores":{key:0|1|2},
                 "arm_b_scores":{key:0|1|2},"arm_a_slop_defects":[str],"arm_b_slop_defects":[str],
                 "arm_a_facts_preserved":bool,"arm_b_facts_preserved":bool,
                 "winner":"A"|"B"|"tie","rationale":str}
UnblindedPair   {"pair_id","task_id","harness","model","effort","judge_harness"?,"judge_model"?,
                 "baseline_total","core_total","max_total","delta","baseline_slop_defects",
                 "core_slop_defects","baseline_facts_preserved","core_facts_preserved",
                 "winner_arm":"core"|"baseline"|"tie","baseline_mechanical","core_mechanical",
                 "baseline_scores","core_scores","rationale"}
```

`baseline_slop_defects` and `core_slop_defects` are counts.

### 3.4 OpenAI-compatible payload

```json
Request  {"model":str,"messages":[{"role":"system","content":S},{"role":"user","content":U}],
          "max_tokens":8192,"chat_template_kwargs"?:{"enable_thinking":false}}
Response {"id","model","choices":[{"index","finish_reason",
          "message":{"role","content","reasoning_content"?}}],
          "usage"?:{"prompt_tokens","completion_tokens","total_tokens",
          "prompt_tokens_details"?:{"cached_tokens"},"completion_tokens_details"?:{"reasoning_tokens"}},
          "error"?:{"message"}}
```

- The client uses `choices[0]` only. Content is `<think>`-stripped and trimmed.
- `finish_reason=length` produces the stderr `WARN: finish_reason=length (output may be truncated)`; the cell still succeeds.
- No `Authorization` header and no `temperature` are sent.

### 3.5 Marker data

```json
TaggedCore {"prefix":str,"source_sha256":hex64,"source_bytes":int,"tagged_sha256":hex64,
            "units":[MarkerUnit]}
MarkerUnit {"id":"<P>-NN","ordinal":int,"anchor":str<=48 runes,"text":str,"tagged_line":str}
Envelope   {"segments":[{"text":str,"links":[{"id":"<P>-NN","source_quote":str}]}]}
VerifyReport {"arm","passed","segment_count","emitted_links","valid_links","empty_link_segments",
              "phantom_id_count","quote_mismatch_count","cross_arm_count","rule_counts":{id:int},
              "violations"?:[{"code","segment_index" /*-1=envelope*/,"marker_id"?,"detail"}]}
DiagnosticManifest {"created_at_utc","suite_name","core","prefix","source_sha256","source_bytes",
              "tagged_sha256","tagged_bytes","unit_count","live","roster","arms","records":[CellRecord]}
```

- `TaggedCore` bytes are not serialized.
- In `Envelope`, the field `id` is the rule ID.
- `CellRecord` has the same fields as `RunRecord`, minus `error`/`env_keys`, plus `verify:VerifyReport` and `reconstructed_file`.
- `CellRecord.output_file` points to `outputs/<pair>/<arm>.raw`.

### 3.6 A/B state machine

```
LOAD_SUITE ─json err→ SUITE_INVALID(exit 1)
 → RESOLVE_ROSTER → READ_CORE(sha256) → LOAD_TAXONOMY → VALIDATE_ALL_SPECS (fail→abort)
 → per task (sequential) → per pair (≤4 concurrent):
     for arm in [baseline, core]: PREPARE → EXECUTE|DRY → CLEANUP → EXTRACT → RECORD
       any error: --continue-on-error ? RECORD_FAILED (pair marked failed) : ABORT
     pair ok → ASSIGN_BLIND(crypto/rand) → WRITE judge-packets/<pair>.md
 → WRITE manifest.json, blind-key.json
 → [eval judge ×N harnesses] → judgments/<pair>__by-<h>.json
 → [eval report] UNBLIND each judgment → RENDER table + totals
```

### 3.7 Marker state machine

```
READ_CORE → TAG (fail-closed, self-verify reversibility) → LOAD_TAXONOMY → VALIDATE_SPECS
 → PERSIST tagged-core.eval.md, tagged-units.json
 → per task → per pair (unbounded concurrency; roster ≤1 spec/harness):
     clean-prod → clean-seg → tagged-seg: PREPARE(core arm) → EXECUTE|DRY → CLEANUP → EXTRACT
       → L1 VerifyResponse → L2 MeasureMechanical → RECORD   (any exec error → ABORT)
     ASSIGN_BLIND(clean-prod↔baseline, tagged-seg↔core) → judge-packets/<pair>.md
     tagged-seg parsed? → link-review-packets/<pair>.md
 → WRITE manifest.json, blind-key.json → [markers review] L3 → [eval judge] parity
```

- In dry-run, `tagged-seg` emits one link: the `DW-01`-style ID of unit 1, quoting that unit's anchor.
- Pair IDs here are always `<task>__<harness>`.
- `markers run` defaults to the `claude,codex` harnesses. It has no `local` or `--continue-on-error` options.

## 4. Closed Isolation, Protocol & Refusal Code Contract

### 4.1 Environment

`ScrubEnv` uses an **allowlist**, not prefix matching.

| Class | Keys |
|---|---|
| Kept from ambient env | `PATH`, `HOME`, `USER`, `LOGNAME`, `LANG` (defaults to `C.UTF-8` if empty), `LC_ALL`, `TMPDIR` |
| Overrides, all adapters | `TMPDIR=<abs tmpBase>`, `HOME=<real home>` (if known) |
| `codex` override | `CODEX_HOME=<scratch>/codex-home` |
| `agy` overrides | `ANTIGRAVITY_APP_DATA_DIR=<scratch>/agy-app-data`, `AGY_CLI_DISABLE_AUTO_UPDATE=true` |

The allowlist removes every other variable by construction. That includes the families named in `docs/eval.md`, which are non-normative examples:

| Prefix | Note |
|---|---|
| `ANTIGRAVITY_*` | ambient session variables |
| `CLAUDE_*` | ambient session variables |
| `CODEX_*` | removed before the override is applied |
| `GEMINI_*` | ambient session variables |
| `ARCHON_*` | **legacy env-var scrub prefix only, not an active brand** |
| `CURATOR_*` | **legacy env-var scrub prefix only, not an active brand** |

`env_keys` records the key names only, never the values.

### 4.2 Per-adapter invariants (example adapters)

- **`claude`**
  - argv: `--print --output-format json --model M --effort E --setting-sources "" --strict-mcp-config --disable-slash-commands --tools "" --no-session-persistence --system-prompt S`
  - stdin: the user prompt.
  - `S` = base, or base + `"\n\nApply these writing invariants strictly:\n\n"` + core.
- **`codex`**
  - Creates `codex-home/` (`0700`) containing:
    - `config.toml` (`0600`) = `[features]\nmemories = false\nmulti_agent = false\n`;
    - an `auth.json` symlink to the HCPS file, only if that file exists;
    - `AGENTS.md` (`0600`), **core arm only**.
  - argv: `exec --skip-git-repo-check --sandbox read-only --ephemeral --ignore-rules -m M -c model_reasoning_effort="E" -o <scratch>/last-message.md --json -`
  - stdin: base + `"\n\n"` + user prompt.
- **`agy`**
  - Creates `gemini-dir/config/` containing:
    - `config.json` = `{}\n`;
    - an empty `mcp_config.json`;
    - an empty `skills/`;
    - `AGENTS.md`, **core arm only**.
  - Also creates `agy-app-data/`. All directories are `0700` and all files `0600`.
  - argv: `--gemini_dir D --disable-slash-commands --model M --effort E --output-format json --print <base+"\n\n"+prompt>`
  - `docs/eval.md` says `text`; the code (`json`) is normative.
  - Text is taken from the first non-empty field among `response`, `result`, `content`, `text` (a string, or `[{text}]`). Non-JSON output is passed through as plain text.
- **`local`**
  - One HTTP POST as in §3.4. The default endpoint applies when `base_url` is empty.
  - The scheme check (SC-EVAL-007) is the only URL control. Loopback is not enforced, and the default `net/http` redirect policy applies (SC-EVAL-009).
- **Judge and reviewer runs** use `PrepareIsolation(spec, baseline, …)` with the default writer base instruction prepended.

### 4.3 Model guardrails

| Harness | Model prefixes | Effort |
|---|---|---|
| `claude` | `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-fable-5-2` | `high`, `xhigh`, `max` |
| `codex` | `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-luna`, `gpt-6-astra` | `high`, `xhigh`, `max` |
| `agy` | `gemini-4-neon`, `gemini-4-argon`, `gemini-4-carbon`, `gemini-4-hydrogen` | `high`, `xhigh`, `max` |
| `local` | any non-empty model name | not checked |

### 4.4 Marker transform & envelope

- **Tag:** `taggedLine = line[:idx(body)] + "[" + P + "-" + %02d(ord) + "] " + body`.
- **Untag:** `^([1-9][0-9]*\.\s+)\[<QuoteMeta(P)>-([0-9]{2,3})\] (.*)$` → `$1$3`.
- **Leak detector:** `\[[A-Z]{2,6}-[0-9]{2,3}\]`. It matches any prefix, not just the active one.
- **Base prompt for the `*-seg` arms:** "…return ONLY the requested JSON envelope with no surrounding prose or commentary."
- **`tagged-seg` prompt:**
  - valid IDs are `P-01` through `P-NN`;
  - each quote is a verbatim 3–12 word substring of its rule;
  - IDs MUST NOT appear in `text`;
  - `links: []` is valid abstention.

### 4.5 Closed refusal/error codes (verbatim from source)

| Area | Codes |
|---|---|
| Spec/isolation | `UNSUPPORTED_MODEL`, `UNSUPPORTED_EFFORT`, `UNSUPPORTED_HARNESS`, `INVALID_LOCAL_URL`, `INVALID_ARM`, `CORE_EMPTY`, `SCRATCH_HOME`, `SCRATCH_GIT`, `CORE_READ_ERROR` |
| Exec | `BINARY_MISSING`, `EXEC_FAILED (<bin> exit=<n>)` |
| Extract | `EMPTY_CLAUDE_OUTPUT`, `MALFORMED_CLAUDE_JSON`, `CLAUDE_ERROR`, `CLAUDE_RESULT_MISSING`, `CODEX_OUTPUT_MISSING`, `AGY_OUTPUT_MISSING`, `AGY_ERROR`, `AGY_JSON_TEXT_MISSING` |
| Local | `LOCAL_HTTP_FAILED`, `LOCAL_READ_FAILED`, `LOCAL_HTTP_STATUS_<code>` (exit_code = HTTP status), `MALFORMED_LOCAL_JSON`, `LOCAL_API_ERROR`, `LOCAL_EMPTY_CHOICES`, `LOCAL_EMPTY_CONTENT (finish_reason=…)` |
| CLI eval | `SUITE_INVALID` (eval run only), `JUDGE_EXEC_FAILED`, `JUDGE_EXTRACT_FAILED`, `JUDGE_JSON_INVALID`, `UNKNOWN_PAIR`, `PAIR_ID_MISMATCH` |
| Marker tag | `INVALID_PREFIX`, `SOURCE_ALREADY_TAGGED`, `NON_CONSECUTIVE_INVARIANT`, `AMBIGUOUS_ANCHOR`, `NO_INVARIANTS_FOUND`, `REVERSIBILITY_CHECK_FAILED`, `REVERSIBILITY_HASH_MISMATCH`, `NO_MARKERS_STRIPPED` |
| Marker verify (L1) | `EMPTY_OUTPUT`, `CROSS_ARM_LINK`, `ENVELOPE_INVALID`, `EMPTY_SEGMENTS`, `EMPTY_SEGMENT_TEXT`, `MARKER_LEAK_IN_PROSE`, `DUPLICATE_SEGMENT_LINK`, `PHANTOM_MARKER_ID`, `EMPTY_SOURCE_QUOTE`, `SOURCE_QUOTE_MISMATCH` |
| Marker review | `REVIEW_EXEC_FAILED`, `REVIEW_EXTRACT_FAILED`, `REVIEW_JSON_INVALID` |
| Not present | `OUT_DIR_INSIDE_REPO` (see SC-EVAL-018) |

CLI exit codes:

- `0`: success, including `markers verify` when `passed` is true.
- `1`: runtime, refusal or verify failure.
- `2`: usage error or unknown subcommand, preset or flag.

## 5. Honest Threat Model

1. **Ambient bleed into bare controls.**
   - The real `HOME` is passed through so providers can find credentials.
   - Leakage of user-level config is blocked by adapter flags (`--setting-sources ""`, `CODEX_HOME`, `--gemini_dir`, isolated app data), not by hiding `HOME`.
   - A provider that reads `HOME` outside those flags could contaminate both arms equally. That hides core effects; it does not fake them.
   - The full system prompt and core (`claude`), and the full prompt (`agy`), travel in argv, where other local processes can see them.
2. **Blind-key leakage.**
   - `blind-key.json` sits in the same run directory as the packets.
   - The `codex` judge's `read-only` sandbox can still read the file system.
   - `pair_id` reveals the writer's harness and model, though not the arm. This invites self-family preference.
3. **Judge bias and non-independence.**
   - Cross-family selection is procedural only (SC-EVAL-015).
   - Two judges score the *same* output pair, so their ballots are correlated, not independent replications.
   - Judges run under the writer base instruction, which conflicts with the JSON-only demand and inflates `JUDGE_JSON_INVALID`.
   - `max_total` comes from the keys the judge returned, so omitted keys silently shrink the denominator.
4. **Single-repetition variance.** Each cell is sampled once. Win counts are anecdotal, and no confidence intervals are produced.
5. **Local dense-model cliffs.**
   - Unbounded thinking can exhaust `max_tokens=8192` (empty content gives `LOCAL_EMPTY_CONTENT`; truncation gives a `length` warning) or the 15-minute timeout.
   - `--local-no-think` changes what is being measured and MUST be reported.
   - The process-wide mutex serializes `local` calls behind the 4-slot pool, so wall time grows linearly.
6. **Marker observer effect and reasoning tax.**
   - The tagged envelope changes model behaviour.
   - Measured reasoning tax on the published run: about **+41%** (`codex` `gpt-6.1-sol`) to **+79%** (`claude` `claude-opus-5-5`) versus `clean-prod`, with matching cost and latency increases.
   - Markers therefore MUST stay in eval fixtures only.
7. **Citation integrity.**
   - Phantom IDs, paraphrased or cross-rule quotes, and IDs leaked into prose are caught deterministically (L1).
   - The substring test is weak: a one-character quote passes (SC-MARK-017).
   - L1 passing does not establish semantic compatibility (L3), and L3 does not establish causation.
8. **Zero-citation false-deletion trap.**
   - Document-wide or lexical rules (e.g. `DW-07` proportional headings, `DW-09` target-language word choice) got 0 citations while showing strong mechanical effects.
   - A citation count MUST NOT drive pruning (SC-MARK-016).
9. **Report reuse across modes.** `eval report` on a marker run directory finds no `baseline`/`core` mechanical keys and shows zero mechanics.
10. **Partial-run artefacts.** An aborted run leaves `outputs/` and packets behind without a manifest or key. Consumers MUST treat a run directory with no `manifest.json` as invalid.

## 6. Conformance Matrix

- **E** = `internal/eval/eval_test.go`
- **M** = `internal/markers/markers_test.go`
- **C** = `cmd/semcore/main_test.go`
- **GAP** = no executable test yet; the conformance claim is unverified.

| Rule | Test(s) | Coverage note |
|---|---|---|
| SC-EVAL-001 | E `TestDryRunSuiteAndBlindUnblindRoundTrip`; C `TestCLICheckAndSubcommands`; M `TestRunDiagnosticDryRunSmoke` | Dry runs complete. No assertion of zero provider calls |
| SC-EVAL-002 | E `TestPrepareIsolationBareAndCleanup` | `0700` checked. `SCRATCH_HOME`/`SCRATCH_GIT` refusals: GAP |
| SC-EVAL-003 | E `TestScrubEnvStripsAmbientAgentVars` | Negative leak cases (incl. a legacy-prefix key) plus override |
| SC-EVAL-004 | E `TestPrepareIsolationBareAndCleanup` | Scratch removal. Symlink-only unlink: GAP |
| SC-EVAL-005 | E `TestPrepareIsolationBareAndCleanup` | `AGENTS.md` only in the core arm (`codex`, `agy`). `CORE_EMPTY`/`INVALID_ARM`: GAP |
| SC-EVAL-006 | E `TestValidateSpecGuardrails`, `TestFullRosterUniquePairIDs` | `default` and `full13` pass. CLI `--roster` parsing: GAP |
| SC-EVAL-007 | E `TestValidateSpecGuardrails` | 8 negative cases plus positive controls |
| SC-EVAL-008 | E `TestExecuteLocalSerializedAndUsageParsing` | Max in-flight = 1, `<think>` strip. `enable_thinking` body: GAP |
| SC-EVAL-009 | none | open |
| SC-EVAL-010 | E `TestExecuteLocalSerializedAndUsageParsing` | HTTP 500 recorded, 1 of 2 pairs blinded. Timeout precedence: GAP |
| SC-EVAL-011 | E `TestFullRosterUniquePairIDs`, `TestDryRunSuiteAndBlindUnblindRoundTrip` | Uniqueness and counts (16/8, 6/3) |
| SC-EVAL-012 | none | GAP |
| SC-EVAL-013 | E `TestDryRunSuiteAndBlindUnblindRoundTrip` | Key produced. Randomness and packet content: GAP |
| SC-EVAL-014 | none | GAP (no judge CLI test) |
| SC-EVAL-015 | none | open |
| SC-EVAL-016 | E `TestDryRunSuiteAndBlindUnblindRoundTrip` | One winner direction plus report render. `PAIR_ID_MISMATCH`/`UNKNOWN_PAIR`: GAP |
| SC-EVAL-017 | E `TestExtractAgyJSONAndUsage`, `TestExecuteLocalSerializedAndUsageParsing`; M `TestUsageParsersClaudeAndCodex` | All four usage parsers. `MeasureMechanical`: GAP |
| SC-EVAL-018 | none | open |
| SC-EVAL-019 | none | open |
| SC-MARK-001 | none | GAP |
| SC-MARK-002 | M `TestTagCoreReversibleAndPinnedRealCore` | Already-tagged refusal |
| SC-MARK-003 | M `TestTagCoreReversibleAndPinnedRealCore` | Non-consecutive refusal. Ambiguous/no-invariant cases: GAP |
| SC-MARK-004 | M `TestTagCoreReversibleAndPinnedRealCore` | `1. [DW-01] `, `12. [DW-12] ` on the real core |
| SC-MARK-005 | M `TestTagCoreReversibleAndPinnedRealCore` | Byte-exact round trip |
| SC-MARK-006 | M `TestRunDiagnosticDryRunSmoke` | Run completes in a temp out dir. File location: GAP |
| SC-MARK-007 | M `TestRunDiagnosticDryRunSmoke` | 6 cells = 2 harnesses × 3 arms, all pass |
| SC-MARK-008 | M `TestVerifyResponsePlantedCalibrationControls` | Fence strip plus join |
| SC-MARK-009 | M `TestRunDiagnosticDryRunSmoke` | Positive only. Negative: GAP |
| SC-MARK-010 | M `TestVerifyResponsePlantedCalibrationControls` | Negative control 2 |
| SC-MARK-011 | M `TestVerifyResponsePlantedCalibrationControls` | Phantom, mismatched and fabricated quotes. Duplicate/empty quote: GAP |
| SC-MARK-012 | M `TestVerifyResponsePlantedCalibrationControls` | Negative control 5 |
| SC-MARK-013 | M `TestVerifyResponsePlantedCalibrationControls` | Positive control with abstention |
| SC-MARK-014 | M `TestRunDiagnosticDryRunSmoke` | 2 parity assignments |
| SC-MARK-015 | none | GAP |
| SC-MARK-016 | none | Reporting rule, not executable. Wording is in the L3 prompt only |
| SC-MARK-017 | none | open |
