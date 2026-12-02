<!-- axiloom-spec-sync: key=SPEC-003 type=spec state=accepted rev_no=2 rev_id=rev_biwkzzfmbgssareud3na2rerhe -->

> **Key:** `SPEC-003` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Revision:** `r2` (`rev_biwkzzfmbgssareud3na2rerhe`)
> **Grounded On:** [SPEC-001](./SPEC-001.md)
> **Supports:** [CONF-002](./CONF-002.md)

# SPEC-003: Runtime Delivery — Per-Core Skills, Writer Context Packages & Lockfile Ownership

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 [RFC 2119] [RFC 8174] when, and only when, they appear in all capitals, as shown here.

## 1. Scope & Non-Goals

This spec covers how a semantic core reaches an agent session with no eval-plane content in it. It defines three delivery surfaces:

1. **Per-core project skills** at `agents/skills/semantic-core-<core>/`. Each one is a small routing skill that points to exactly one `cores/<core>/CORE.md`.
2. **Writer context packages** at `agents/profiles/semantic-cores-devwriter/` (treatment) and `agents/profiles/semantic-cores-writer-baseline/` (control). Both deliver root modules to the `codex_cli` environment.
3. **The pure runtime loader** (`semcore runtime`, alias `load`) and the discovery command (`semcore discover`). The gates `semcore gate-profiles`, `semcore gate-runtime-plane` and `semcore check` back them up.

**Out-of-scope abstract subsystem boundaries:**

- **Agent Runtime Host.** This is the process that starts a session and injects root context modules. This spec fixes only the bytes and manifests that the host receives. It does not cover how the host isolates a session, merges global configuration or proves that a session got clean context.
- **Skill Package Manager** (e.g., Haligward / Curator Protocol). This subsystem reads `Skillfile.json`, writes `Skillfile.lock.json` and materializes installed skills and adapter links. This spec fixes the declaration and lockfile invariants that this repository keeps under version control. It does not cover resolution, hashing or install algorithms.

**Non-goals:** profile installation, launch routes, canary evidence, eval scoring, and contents of `CORE.md` beyond budget and leak gates.

## 2. Terminology & Numbered Rule Inventory

- **Runtime plane:** `CORE.md`, `SKILL.md` and profile `context/` modules.
- **Eval plane:** `taxonomy.json`, `cases/`, `reports/` and `word-choice.json`.
- **Core name:** a string that matches `^[a-z0-9]+(?:-[a-z0-9]+)*$`.
- **Refusal:** a named error code, written to stderr as `CODE: <path>: <detail>`, followed by a non-zero exit.

| Rule ID | Status | Normative Requirement |
|---|---|---|
| SC-DELIV-001 | decided | A default load (no `--role-guidance`, no `--evaluation`) MUST read exactly `cores/<core>/CORE.md`. In that case `LoadedPaths` MUST be that single path and `Evaluation` MUST be nil. |
| SC-DELIV-002 | decided | A core name MUST match the core-name regex. The loader refuses with `INVALID_NAME`. Discovery refuses with `INVALID_CORE_NAME` for cores and `INVALID_NAME` for skill suffixes. |
| SC-DELIV-003 | decided | The selected `CORE.md`, after symlink resolution, MUST lie inside `cores/`. Otherwise `CORE_OUTSIDE_ROOT`. |
| SC-DELIV-004 | decided | Role guidance MUST be explicit (`--role-guidance`, repeatable). Relative paths are joined to the project root, not to the cwd. A resolved path MUST lie inside the project root (`GUIDANCE_OUTSIDE_PROJECT`) and MUST be a file (`GUIDANCE_MISSING`). Duplicate resolved paths are dropped, and the first occurrence keeps its position. |
| SC-DELIV-005 | decided | Eval files MUST be read only with `--evaluation`. Order: `taxonomy.json`, then sorted files under `cases/`, then sorted files under `reports/`. A missing member gives `EVALUATION_MISSING`. `word-choice.json` is not loaded. |
| SC-DELIV-006 | decided | `Prompt()` MUST contain only core text and guidance texts. Turning on `--evaluation` MUST NOT change `Prompt()` bytes. The CLI MUST NOT print eval document contents. |
| SC-DELIV-007 | decided | Every loaded file MUST be valid UTF-8. Otherwise `<KIND>_READ_ERROR`, where KIND is `CORE`, `GUIDANCE`, `EVALUATION` or `SKILL`. |
| SC-DELIV-008 | decided | Discovery MUST list cores as non-hidden direct subdirectories of `cores/` that hold a non-directory `CORE.md`. It MUST list skills as non-hidden directories prefixed `semantic-core-`. Both lists are sorted by name in byte order. |
| SC-DELIV-009 | decided | `SKILL.md` frontmatter MUST open on line 1 (`---` + LF or CRLF) and MUST be closed. `name:` MUST equal the directory name. `description:` MUST be present (inline, `>` or `\|`). Otherwise `SKILL_FRONTMATTER_INVALID`. |
| SC-DELIV-010 | decided | `SKILL.md` MUST be ≤ 2048 bytes (`SKILL_BUDGET_EXCEEDED`). `CORE.md` MUST be ≤ 4096 bytes (`RUNTIME_BUDGET_EXCEEDED`) and MUST NOT be whitespace-only (`CORE_EMPTY`). |
| SC-DELIV-011 | decided | `CORE.md` and `SKILL.md` MUST contain no contract IDs (`CONTRACT_ID_LEAK`) and no eval-metadata markers (`EVAL_METADATA_LEAK`), as listed in §4.4. |
| SC-DELIV-012 | decided | A runtime skill directory MUST NOT contain a file whose slash-relative path matches `(?i)(?:eval\|evaluation\|taxonomy\|judge\|mutation\|protocol\|rubric)`. `SKILL.md` and `agent-skill.json` are exempt. Otherwise `SKILL_EVAL_FILE_LEAK`. |
| SC-DELIV-013 | decided | `agent-skill.json` MUST equal `{"schema_version":3,"capabilities":{}}`, meaning no scripts and no network. |
| SC-DELIV-014 | decided | `Skillfile.json` MUST match the schema v2 declaration in §3.3. It collects every directory under `agents/skills/`. |
| SC-DELIV-015 | decided | `Skillfile.lock.json` MUST be versioned and MUST be written only by the Skill Package Manager. It MUST be refreshed in the same change as any byte change in a skill package. It MUST NOT be hand-edited. |
| SC-DELIV-016 | decided | Installed skill trees and adapter links belong to the Skill Package Manager. Hand-made entries MUST NOT be placed there. |
| SC-DELIV-017 | decided | Exactly two packages are checked. Each package directory MUST contain exactly `{agent-context.json, context}`. Each `context/` MUST contain exactly the declared modules. Otherwise `PACKAGE_SHAPE`. |
| SC-DELIV-018 | decided | `agent-context.json` MUST match §3.4 exactly, by type and value. Duplicate keys at any depth, trailing tokens and syntax errors give `MANIFEST_INVALID`. A shape or value mismatch gives `MANIFEST_SHAPE`. Whitespace and object key order do not matter. Module order does matter. `schema_version` MUST be an integer literal (no `.`, `e` or `E`). |
| SC-DELIV-019 | decided | `context/PROFILE.md` MUST be exactly the bytes `Profile: <package-name>\n`. Otherwise `IDENTITY_DRIFT`. |
| SC-DELIV-020 | decided | `semantic-cores-devwriter/context/CORE.md` MUST be byte-identical to `cores/developer-writer/CORE.md`, with no header and no normalization. Otherwise `CORE_DRIFT`. Both copies MUST change in the same commit. |
| SC-DELIV-021 | decided | The baseline package MUST NOT contain `CORE.md`. If it does, `PACKAGE_SHAPE` reports `extra=[CORE.md]`. |
| SC-DELIV-022 | decided | The profile gate MUST `Lstat` these paths and refuse symlinks with `PACKAGE_SHAPE`: the runtime core, each package directory, each `context/` directory and every package file it reads. |
| SC-DELIV-023 | decided | Profile packages MUST NOT declare skills, dependencies or MCP servers. They MUST NOT change `Skillfile.json` or `Skillfile.lock.json`. |
| SC-DELIV-024 | decided | CLI exit codes: `0` for success, `1` for a refusal or violation, `2` for a usage or flag-parse error. |
| SC-DELIV-025 | decided | `semcore check --core <c>` MUST run, in this order: `GateCore`; `GateSkill` (only if the skill directory exists); case validation; resolver; contrastive controls; `profiles.Gate`; fixtures (if present); a default load. It stops at the first failure. |
| SC-DELIV-026 | open | Skill↔core pairing is not enforced. Nothing refuses a `semantic-core-<c>` that has no `cores/<c>/CORE.md`, or the reverse. |
| SC-DELIV-027 | open | Symlink policy differs between paths. The loader follows symlinks that stay inside the root. The profile gate refuses them. One policy has not been chosen. |
| SC-DELIV-028 | open | `Skillfile.json` installs every directory (`include: ["*"]`), while discovery and gating see only `semantic-core-*`. A directory without the prefix would be installed without being gated. |

## 3. State Machine & Data Model

### 3.1 Layout

```
cores/<core>/CORE.md                         runtime plane
cores/<core>/{taxonomy.json,cases/,reports/,word-choice.json}   eval plane
agents/skills/semantic-core-<core>/{SKILL.md,agent-skill.json}
agents/profiles/semantic-cores-devwriter/{agent-context.json,context/{PROFILE.md,CORE.md}}
agents/profiles/semantic-cores-writer-baseline/{agent-context.json,context/PROFILE.md}
Skillfile.json  Skillfile.lock.json
```

### 3.2 Skill package

The `SKILL.md` frontmatter holds `name` and `description`. The body routes the writer to `cores/<core>/CORE.md`, preserves the author's facts, format, language and audience, forbids loading sibling cores or eval artifacts, and allows one bounded clarifying question. The manifest is `agent-skill.json`:

```json
{"schema_version": 3, "capabilities": {}}
```

### 3.3 Skill declaration and lock

```json
{"schema_version": 2,
 "sources": {"project": {"path": "./agents"}},
 "skills": [{"from": "project", "directory": "skills", "include": ["*"]}]}
```

The lock (`schema_version: 1`) is compact JSON with keys in sorted order:

```json
{"lock_sha256":"sha256:<64hex>","manifest_sha256":"sha256:<64hex>",
 "members":[{"content_sha256":"sha256:<64hex>","directory":"skills/<skill>",
   "name":"<skill>","package":{"kind":"local-snapshot","snapshot":"sha256:<64hex>"},
   "selection":0}],
 "schema_version":1}
```

`semcore` does not parse or verify either file. These invariants are owned by the Skill Package Manager.

### 3.4 `agent-context.json`

```json
{"schema_version": 1, "name": "<pkg>", "version": "1.0.0",
 "context": {"modules": [<M>...]}}
```

`<M>` = `{"path": "<file>", "class": "root", "environments": ["codex_cli"]}`.

Modules per package:

- `semantic-cores-devwriter`: `PROFILE.md`, then `CORE.md`.
- `semantic-cores-writer-baseline`: `PROFILE.md` only.

### 3.5 `RuntimeContext` and the load state machine

```go
type CoreSpec struct{ Name, Directory, RuntimePath string }
type EvaluationContext struct{ Files []string; Documents map[string]string }
type RuntimeContext struct {
    Core CoreSpec; CoreText string
    RoleGuidance, GuidanceTexts []string   // resolved paths, texts (same order)
    Evaluation *EvaluationContext          // nil unless opted in
    LoadedPaths []string                   // core, guidance..., eval files...
}
```

`LoadRuntimeContext(proj, core, guidance, includeEval)` runs these states in order:

`ROOT` (Abs + EvalSymlinks + is-dir, else `PROJECT_MISSING`) → `NAME` → `CORE_STAT` (`CORE_MISSING`) → `CORE_CONTAIN` → `CORE_READ` → `GUIDANCE*` → [`includeEval`] `EVAL` → `EMIT`.

Any error returns a zero `RuntimeContext` and produces no output.

`Prompt()` works like this:

- Empty parts are skipped.
- If there is one part, it is returned verbatim.
- Otherwise each part has trailing `\n` trimmed, the parts are joined with `\n\n`, and one `\n` is appended.

In text mode the CLI adds a final `\n` if the prompt lacks one. `--json` prints the keys `core`, `runtime_path`, `role_guidance`, `evaluation_opt_in`, `loaded_paths` and `prompt`. `discover` prints `{"cores":[names],"skills":[{name,core,path}]}`.

## 4. Closed Manifest, Loader & Refusal Code Contract

### 4.1 Loader and discovery

Containment check: `EvalSymlinks(target)` followed by `Rel(root, resolved)`. A result of `..` or a `../` prefix is a refusal. If resolution fails, for example because the target does not exist, the result is the containment code, not `*_MISSING`.

### 4.2 Profile gate

`profiles.Gate(root)` stops at the first defect. The order is:

1. `readRegular(runtime core)`.
2. For `devwriter`, then `baseline`:
   1. package inventory;
   2. `context` inventory;
   3. manifest `readRegular`;
   4. strict decode;
   5. exact compare;
   6. `PROFILE.md` bytes;
   7. `CORE.md` `bytes.Equal` (devwriter only).

`readRegular` = `Lstat` (symlink gives `PACKAGE_SHAPE`), then `ReadFile`. `semcore gate-profiles [--project DIR]` wraps this gate.

### 4.3 Runtime-plane gates

`GateCore(file, max)` and `GateSkill(dir, max)` return all violations. A `max` ≤ 0 means use the default.

- **`GateCore` order:** `CORE_EMPTY`, then the budget check, then `ScanText` results. `ScanText` sorts by byte offset, then code, then detail.
- **`GateSkill` order:** budget, then scan, then `WalkDir` file leaks in lexical order.
- **`gate-runtime-plane`** scans a skill directory only when `--skill-dir` is given.

### 4.4 Leak markers

- **Contract ID:** `\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-[0-9]+\b`.
- **Eval markers (case-insensitive):**
  - `taxonomy(.json)`
  - `contract/case id(s)`
  - `coverage matrix|report|data` and `coverage[:=]`
  - `eval(uation) metadata|plane|case|report|routing|protocol` and `eval(uation)[:=]`
  - `case(s)-to-invariant(s)`
  - `citation matrix`
  - `scoring instruction(s)`
  - `evaluation criteria`
  - harness commands: `build-judge-prompt`, `merge-judge-slices`, `merge-counterpart-audits`, `derive-lossless-judgment-shape`, `run_judge_slices`, `evaluate_mutations`

### 4.5 Closed refusal table

| Code | Subsystem | Trigger | Fail-Closed Behavior |
|---|---|---|---|
| PROJECT_MISSING | skills | root unresolvable or not a directory | abort, exit 1 |
| CORE_ROOT_MISSING | skills | `cores/` unreadable | abort discovery |
| INVALID_CORE_NAME | skills | bad `cores/` directory name | abort discovery |
| INVALID_NAME | skills | bad `--core` or skill suffix | abort |
| CORE_OUTSIDE_ROOT | skills | `CORE.md` resolves outside `cores/` | abort |
| CORE_MISSING | skills, runtimeplane | no `CORE.md` (or it is a directory) | abort |
| CORE_READ_ERROR | skills, runtimeplane | I/O error or invalid UTF-8 | abort |
| SKILL_ROOT_MISSING | skills | `agents/skills/` unreadable | abort discovery |
| SKILL_DOCUMENT_MISSING | skills | prefixed directory has no `SKILL.md` | abort discovery |
| SKILL_OUTSIDE_ROOT | skills | `SKILL.md` resolves outside `agents/skills/` | abort discovery |
| SKILL_FRONTMATTER_INVALID | skills | rule 009 broken | abort discovery |
| SKILL_MISSING / SKILL_READ_ERROR | skills, runtimeplane | absent, I/O error, invalid UTF-8, or walk error | abort |
| GUIDANCE_OUTSIDE_PROJECT | skills | guidance unresolvable or outside root | abort, no prompt |
| GUIDANCE_MISSING | skills | guidance is not a file | abort, no prompt |
| GUIDANCE_READ_ERROR | skills | I/O error or invalid UTF-8 | abort, no prompt |
| EVALUATION_MISSING | skills | `taxonomy.json`, `cases/` or `reports/` absent | abort |
| EVALUATION_READ_ERROR | skills | walk or read failure, or invalid UTF-8 | abort |
| READ_ERROR | profiles | `Lstat`, `ReadDir` or `ReadFile` failure | first defect, exit 1 |
| PACKAGE_SHAPE | profiles | symlink, or missing/extra entry | first defect, exit 1 |
| MANIFEST_INVALID | profiles | duplicate key, trailing token or syntax error | first defect, exit 1 |
| MANIFEST_SHAPE | profiles | key, type, value or array-length mismatch | first defect, exit 1 |
| IDENTITY_DRIFT | profiles | `PROFILE.md` bytes wrong | first defect, exit 1 |
| CORE_DRIFT | profiles | package `CORE.md` bytes differ from the runtime core | first defect, exit 1 |
| CORE_EMPTY | runtimeplane | whitespace-only `CORE.md` | all violations reported, exit 1 |
| RUNTIME_BUDGET_EXCEEDED | runtimeplane | `CORE.md` > 4096 B | all violations reported, exit 1 |
| SKILL_BUDGET_EXCEEDED | runtimeplane | `SKILL.md` > 2048 B | all violations reported, exit 1 |
| CONTRACT_ID_LEAK | runtimeplane | contract ID in a runtime surface | all violations reported with line:col, exit 1 |
| EVAL_METADATA_LEAK | runtimeplane | eval marker (§4.4) | all violations reported with line:col, exit 1 |
| SKILL_EVAL_FILE_LEAK | runtimeplane | forbidden file name in the skill directory | all violations reported, exit 1 |

## 5. Honest Threat Model

| Threat | Control | Residual risk |
|---|---|---|
| Eval-harness instructions inside `SKILL.md`. A historical skill carried about 30 KB of eval protocol, a 71.6% leak. That figure is not re-measured here because the leaking files are gone from the current tree. | Rules 010–012 (`GateSkill`). | Only the selected core's skill is gated by `check`; other skills are gated only with `--skill-dir`. Prefix gap (rule 028). Marker lists are deny-lists, so paraphrased eval routing can pass. |
| Eval content in `Prompt()` | Rules 005–006 | `--role-guidance` accepts any in-project file, including `taxonomy.json`, `reports/*` or a sibling `CORE.md`. Guidance is not leak-scanned. |
| Accidental `--evaluation` | `Prompt()` stays the same and document contents are never printed. | `--json` still exposes absolute eval paths in `loaded_paths`. A host that injects the whole JSON leaks paths, though not contents. |
| Ambient profile bleed across sessions | Baseline control arm with identity only; rule 023. | Isolation belongs to the Agent Runtime Host and cannot be checked here. Package validity does not prove a session had clean context. |
| Symlink substitution | Rule 022 for packages; containment for loader and discovery. | Ancestor directories (`agents/`, `agents/profiles/`, `cores/<core>/`) are not `Lstat`-checked. The loader follows in-root links (rule 027). Hardlinks cannot be detected with `Lstat`, but a hardlinked copy is byte-identical by construction, and Git stores separate blobs. |
| Path traversal | Rule 004 containment. Manifest module `path` values are compared against fixed literals, so no traversal is possible through a manifest. | A missing guidance file is reported as `GUIDANCE_OUTSIDE_PROJECT`, which misnames the cause. |
| Stale `CORE.md` copy drift | Rule 020, run by `check` and `gate-profiles`. | The gate runs only when someone invokes it. Nothing in this spec runs it on every commit. |
| Lock drift after a skill edit | Rule 015 | `semcore` never verifies the lock. Only the Skill Package Manager's status check finds drift. |

## 6. Conformance Matrix

"None — gap" means no test exercises the rule. Positive-only tests do not count as negative evidence.

| Rule ID | Go test(s) | Evidence |
|---|---|---|
| SC-DELIV-001 | `skills.TestDiscoverAndLoadLiveRuntimeContext`; `main.TestCLICheckAndSubcommands` | single `LoadedPaths` entry, nil `Evaluation`; `runtime --json` exits 0 |
| SC-DELIV-002 | none — gap | |
| SC-DELIV-003 | none — gap | |
| SC-DELIV-004 | none — gap | no traversal, dedupe or order test |
| SC-DELIV-005 | `skills.TestDiscoverAndLoadLiveRuntimeContext` | eval files non-empty; order not asserted |
| SC-DELIV-006 | `skills.TestDiscoverAndLoadLiveRuntimeContext` | `Prompt()` equal with and without eval |
| SC-DELIV-007 | none — gap | |
| SC-DELIV-008 | `skills.TestDiscoverAndLoadLiveRuntimeContext`; `main.TestCLICheckAndSubcommands` | live repo, one core and one skill; sort order not exercised |
| SC-DELIV-009 | `skills.TestDiscoverAndLoadLiveRuntimeContext` | positive only |
| SC-DELIV-010 | `runtimeplane.TestGateCoreRejectsLeaksAndBudget`, `TestGateCoreLiveRepoPasses`, `TestGateSkillLiveRepoPasses` | core budget negative tested; `SKILL_BUDGET_EXCEEDED` and `CORE_EMPTY` are gaps |
| SC-DELIV-011 | `runtimeplane.TestGateCoreRejectsLeaksAndBudget`, `TestGateSkillRejectsEvalRoutingAndEvalFiles`, both live passes | negative plus positive controls |
| SC-DELIV-012 | `runtimeplane.TestGateSkillRejectsEvalRoutingAndEvalFiles`, `TestGateSkillLiveRepoPasses` | `references/evaluation-protocol.md` refused |
| SC-DELIV-013 | none — gap (not enforced by `semcore`) | |
| SC-DELIV-014 | none — gap (owned by the Skill Package Manager) | |
| SC-DELIV-015 | none — gap (owned by the Skill Package Manager) | |
| SC-DELIV-016 | none — gap (owned by the Skill Package Manager) | |
| SC-DELIV-017 | `profiles.TestGateLiveProfilesPass` | positive only; no `PACKAGE_SHAPE` negative test |
| SC-DELIV-018 | `profiles.TestGateCatchesCoreDriftAndDuplicateKeys` | duplicate key gives `MANIFEST_INVALID`; `MANIFEST_SHAPE` is a gap |
| SC-DELIV-019 | `profiles.TestGateLiveProfilesPass` | positive only |
| SC-DELIV-020 | `profiles.TestGateCatchesCoreDriftAndDuplicateKeys`; `main.TestCLICheckAndSubcommands` | `CORE_DRIFT` negative test; live parity through `check` |
| SC-DELIV-021 | `profiles.TestGateLiveProfilesPass` | positive only |
| SC-DELIV-022 | none — gap | |
| SC-DELIV-023 | `profiles.TestGateLiveProfilesPass` | indirect: extra keys would fail the exact compare |
| SC-DELIV-024 | `main.TestCLICheckAndSubcommands` | exit 0 only; exits 1 and 2 untested |
| SC-DELIV-025 | `main.TestCLICheckAndSubcommands` | whole chain passes on the live repo |
| SC-DELIV-026–028 | n/a (open) | |
