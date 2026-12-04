# Semantic Cores — Unified Compiled Specification

- **Project ID:** `proj_rxp3gmqcbt3q5oorwj5syeycnm`
- **Board Sequence (`board_seq`):** `289`
- **Published Nodes:** `15` (`22` support edges)

## Table of Contents

- **1. Root Axioms (Foundational Invariants)**
  - [`AXIOM-001` — AXIOM-001: Semantic Core Method & Runtime/Eval Plane Separation](./specs/AXIOM-001.md) (`accepted`)
- **3. Normative Specifications (RFC 2119 / RFC 8174)**
  - [`SPEC-001` — SPEC-001: Two-Plane Core Layout, Resolver & Offline Eval Gates Contract](./specs/SPEC-001.md) (`accepted`)
  - [`SPEC-002` — SPEC-002: Developer-Writer Semantic Core (developer-writer)](./specs/SPEC-002.md) (`accepted`)
  - [`SPEC-003` — SPEC-003: Runtime Delivery — Per-Core Skills, Writer Context Packages & Lockfile Ownership](./specs/SPEC-003.md) (`accepted`)
  - [`SPEC-004` — SPEC-004: Pure Go Stdlib CLI (semcore) & Runtime-Plane Budget Gate](./specs/SPEC-004.md) (`accepted`)
  - [`SPEC-005` — SPEC-005: Bare-Profile Multi-Harness A/B Evaluation, Blinded Judging & Reversible Diagnostic Markers](./specs/SPEC-005.md) (`accepted`)
  - [`SPEC-006` — SPEC-006: Universal Writer Semantic Core (writer), Composable Mixins & Reference-Free Four-Stage Evaluation Contract](./specs/SPEC-006.md) (`accepted`)
- **4. Architectural Decision Records (ADRs)**
  - [`ADR-001` — ADR-001: Close v27 & Pilot T1/C2 Non-Qualifying, Retire Model Admission Reviewer, Cancel Third Taxonomy Article](./specs/ADR-001.md) (`accepted`)
  - [`ADR-002` — ADR-002: Adequacy Audit & Repository Simplification — Purge Dead Pilot/Ceremony Bloat & Restore Compact Core Discipline](./specs/ADR-002.md) (`accepted`)
  - [`ADR-003` — ADR-003: Replace Python Tooling with Pure Go Stdlib CLI & Delete Dead v27 Harness / 144-Vector Protocol](./specs/ADR-003.md) (`accepted`)
  - [`ADR-004` — ADR-004: Strong-Model Bare-Profile A/B Eval Roster & Effort Guardrails](./specs/ADR-004.md) (`accepted`)
- **7. Executable Conformance Suites**
  - [`CONF-001` — CONF-001: Legacy Python Conformance Suite (Deprecated — Superseded by CONF-002)](./specs/CONF-001.md) (`deprecated`)
  - [`CONF-002` — CONF-002: Go Offline Two-Plane, Resolver, Delivery & CLI Conformance Suite](./specs/CONF-002.md) (`accepted`)
  - [`CONF-003` — CONF-003: Go Bare-Profile Eval Isolation, Local Adapter & Reversible Marker Diagnostics Conformance Suite](./specs/CONF-003.md) (`accepted`)
  - [`CONF-004` — CONF-004: Universal Writer Core, Mixins & Reference-Free Four-Stage Evaluation Conformance & Calibration Suite](./specs/CONF-004.md) (`accepted`)

---

## 1. Root Axioms (Foundational Invariants)

### AXIOM-001: Semantic Core Method & Runtime/Eval Plane Separation

- **Key:** `AXIOM-001` · **Type:** `axiom` · **State:** `accepted` · **Support:** `supported` · **Depth:** `0` · **Revision:** `r1` (`rev_jwsfh7xvk3ig7aga53seayxyye`)
- **Supports:** `ADR-001`, `SPEC-001`, `SPEC-002`, `SPEC-005`, `SPEC-006`

Foundational invariants derived from Relux Works 'A Semantic Core Instead of a Phrasebook', 'Instruction Markers as Diagnostics', taxonomy-research, and docs/method.md:
1. Compact behavioral invariants: each core targets one writer and one text family; CORE.md stays small enough to load whole in runtime context without competing for context budget (reference benchmark: Pohuy PR #21 at 2,694 B / 57 lines; historical Caveman core 4,494 B).
2. Strict runtime/eval plane separation: stable contract IDs, taxonomy keys, case labels, coverage matrices, and eval-harness routing NEVER enter runtime CORE.md or writer SKILL.md. Experimental diagnostic markers belong only in reversible, hash-pinned eval copies.
3. Extraction criterion: a candidate rule enters CORE.md only if following vs violating it observably changes the produced text; generic quality advice and rubric patches belong out of runtime.
4. Fail-closed eval & honest claims: resolver joins readable case keys to taxonomy IDs and fails closed on unknown/duplicate keys or missing controls; comparative claims ('not worse'/'better') require pinned fixtures, core-off controls, blinding, named model snapshots, repetitions, and candid reporting of negative/incomplete results.
5. Public repo hygiene (relux-works/semantic-cores): zero personal machine paths, internal hostnames, private notes, or credentials in tracked files.

---

## 3. Normative Specifications (RFC 2119 / RFC 8174)

### SPEC-001: Two-Plane Core Layout, Resolver & Offline Eval Gates Contract

- **Key:** `SPEC-001` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Depth:** `1` · **Revision:** `r2` (`rev_3oh7mywf5y63blmlgor6s36g4m`)
- **Grounded On:** `AXIOM-001`
- **Supports:** `ADR-002`, `ADR-003`, `CONF-001`, `CONF-002`, `SPEC-003`, `SPEC-004`, `SPEC-006`

# SPEC-001: Two-Plane Core Layout, Resolver & Offline Eval Gates Contract

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 [RFC 2119] [RFC 8174] when, and only when, they appear in all capitals, as shown here.

Status: Accepted. Subject: `relux-works/semantic-cores`. Implementation baseline: a pure Go 1.25 stdlib module with zero third-party dependencies, packages `internal/{contracts,runtimeplane,cases,resolver,wordchoice,casesamples,fixtures}`, and the `semcore` CLI.

## 1. Scope & Non-Goals

**In scope.** This spec covers four artifacts:

1. **Runtime plane.** `cores/<core>/CORE.md`, plus the per-core routing skill `agents/skills/semantic-core-<core>/SKILL.md` and its directory. This is the only material a writer model loads. It is plain-language, numbered behavioral invariants.
2. **Eval plane.** `cores/<core>/taxonomy.json`, `cores/<core>/cases/`, `cores/<core>/word-choice.json` and `cores/<core>/reports/`. It holds stable contract IDs, readable keys, labelled cases, contrastive sample pairs, the word-choice policy and coverage reports. The eval plane MUST NOT reach a runtime prompt.
3. **Offline pinned fixture corpus.** `fixtures/<corpus>/` is a byte-exact snapshot with a `manifest.json` that records a SHA-256 digest for each file. It is verified without network access.
4. **Offline gates.** These are the runtime-plane gate, the case validator, the resolver, the word-choice gate, the case-sample gate, and fixture verification and pinning.

**Out-of-Scope Abstract Interface Contract: External Publication Corpus / Blog CMS.** The source of fixture originals is an external system. This spec defines only the interface that system must present, not its implementation. The external corpus MUST be obtainable as a read-only Git snapshot at an exact 40-hex commit. At that commit, a top-level `posts/` directory holds UTF-8 Markdown documents named `<slug>.<lang>.<md|mdx>`. Pinning turns that snapshot into a local tree together with a SHA-256 manifest (§3.6). After pinning, every consumer MUST depend only on the pinned tree and its manifest, never on the live source. (Non-normative example: a public blog repository such as `relux-works/blog`.)

**Non-goals:**

- Judging prose quality or readability.
- Live model calls. Those belong to a separate, explicitly opted-in eval contract.
- Rewriting comparison protocols.
- CMS rendering, publishing or editing.
- Semantic alignment between taxonomy entry *i* and invariant *i*. This is listed as open in SC-ARCH-014.

## 2. Terminology & Numbered Rule Inventory

**Terms:**

- **Contract ID.** A token that matches the ContractID grammar in §4.2.
- **Readable key.** The human-facing invariant name used by cases.
- **Invariant.** One numbered paragraph in `CORE.md`.
- **Control.** A case whose `label` is `positive` or `negative`.
- **Sample pair.** A violating text plus its rewrite in the same language.
- **Refusal (R).** A named error that aborts the gate. No report or result is produced.
- **Violation (V).** A named, located defect. The report is still emitted, and the gate fails when there is at least one violation.
- **Target script.** The Unicode script of the declared language: `en`→LATIN, `ru`/`uk`→CYRILLIC, `hy`→ARMENIAN, `ka`→GEORGIAN.

| Rule ID | Status | Normative Requirement |
|---|---|---|
| SC-ARCH-001 | decided | Artifacts MUST live in exactly one plane per §1. Runtime loaders MUST NOT read eval-plane files, and eval-plane metadata MUST NOT appear in runtime files. |
| SC-ARCH-002 | decided | `CORE.md` MUST be valid UTF-8, non-blank and `<= 4096` bytes. |
| SC-ARCH-003 | decided | `CORE.md` MUST be an optional single-line ATX title followed by paragraphs. Each paragraph MUST carry exactly one `N.` marker, placed at its start, and the markers MUST run `1..N` consecutively with `N >= 1` (§3.2). |
| SC-ARCH-004 | decided | `SKILL.md` MUST be valid UTF-8 and `<= 2048` bytes. The skill directory MUST NOT hold any file other than `SKILL.md` or `agent-skill.json` whose relative path matches the forbidden-file pattern (§4.2). |
| SC-ARCH-005 | decided | One shared ContractID grammar (§4.2) MUST be used by every gate, so the gates cannot drift apart. |
| SC-ARCH-006 | decided | `taxonomy.json` MUST follow §3.3. IDs MUST be unique ContractIDs, keys MUST be unique and MUST NOT be ContractIDs, descriptions MUST be non-blank and `<= 300` runes, and the entry count MUST equal N. |
| SC-ARCH-007 | decided | Case files MUST follow §3.4. They reference invariants by readable key only. No `contract_id(s)`-shaped field and no ContractID substring may appear anywhere in them. Case IDs MUST be unique under `cases/`. |
| SC-ARCH-008 | decided | `samples`, when present, MUST follow §3.4. They MUST be validated in full and MUST NOT be skipped. |
| SC-ARCH-009 | decided | `word-choice.json` MUST follow §3.5. It is the only exemption source for the word-choice gate. |
| SC-ARCH-010 | decided | `reports/coverage.json` MUST be the deterministic resolver output in §3.3. It MUST be emitted only when the join is fully clean. |
| SC-ARCH-011 | decided | `fixtures/<corpus>/` MUST contain `manifest.json` (schema v1, §3.6), an optional `README.md`, and exactly the declared `<lang>/<file>` entries. |
| SC-ARCH-012 | decided | The External Publication Corpus is out of scope. It is consumed only through the abstract interface in §1. |
| SC-ARCH-013 | decided | Every gate in this spec MUST run offline with no model calls. Only fixture pinning MAY access the network. |
| SC-ARCH-014 | open | Nothing checks that taxonomy entry *i* means invariant *i*. Only the counts are compared. |
| SC-GATE-001 | decided | The runtime gate MUST report each ContractID match as `CONTRACT_ID_LEAK` and each eval-metadata pattern match as `EVAL_METADATA_LEAK`. Each report carries a 1-based line and a rune column, sorted by offset, then code, then detail. |
| SC-GATE-002 | decided | Budget overruns MUST be violations: `RUNTIME_BUDGET_EXCEEDED` and `SKILL_BUDGET_EXCEEDED`. |
| SC-GATE-003 | decided | A runtime file that is missing, unreadable or not valid UTF-8 MUST be refused and never treated as clean. |
| SC-GATE-004 | decided | The resolver MUST fail closed on its first error and MUST NOT emit a partial report. Its error codes are listed in §4.3. |
| SC-GATE-005 | decided | The word-choice gate MUST extract prose using the ordered pipeline in §3.5 and MUST preserve line and rune-column positions. |
| SC-GATE-006 | decided | The word-choice gate MUST refuse to judge text it cannot judge: `FENCE_UNCLOSED`, `PROSE_EMPTY`, `TARGET_SCRIPT_NOT_DOMINANT`, language errors and policy errors. |
| SC-GATE-007 | decided | A foreign letter run is admitted only as a canonical term, an exact name or an identifier by shape (§3.5). Every other run MUST be reported as `FOREIGN_WORD_NOT_CANONICAL`. |
| SC-GATE-008 | decided | A policy entry that cannot be matched in prose MUST be refused at load time as `POLICY_INVALID`. |
| SC-GATE-009 | decided | The case-sample gate MUST report each pair-integrity defect as a violation (§3.4). |
| SC-GATE-010 | decided | The case-sample gate MUST refuse on an unknown symptom, an unsupported language, a core with zero pairs, a prose-extraction error, or a case or policy error that it propagates. |
| SC-GATE-011 | decided | `gate-case-samples` MUST NOT be run against an article. A clean result MUST NOT be presented as evidence of readability. |
| SC-GATE-012 | decided | Fixture verification MUST validate the manifest exactly as described in §3.6 before it reads any content file. |
| SC-GATE-013 | decided | Fixture verification MUST refuse any symlink, any unmanifested file and any missing file. |
| SC-GATE-014 | decided | Fixture verification MUST check the size and then the SHA-256 digest of every entry, in manifest order. |
| SC-GATE-015 | decided | Pinning MUST refuse a non-40-hex commit and an unsafe output directory, and MUST require that the resolved `HEAD` equal the requested commit. |
| SC-GATE-016 | open | Pinning MUST refuse a symlink inside the source `posts/` directory. Not enforced today. |
| SC-GATE-017 | open | Pinning and verification MUST refuse fixture content that is not valid UTF-8. Not enforced today. |
| SC-GATE-018 | decided | Every refusal, and every non-empty violation list, MUST surface as a non-zero CLI exit. |

## 3. State Machine & Data Model

### 3.1 Layout

```
cores/<core>/CORE.md                 runtime
agents/skills/semantic-core-<core>/  runtime (SKILL.md, optional agent-skill.json)
cores/<core>/taxonomy.json           eval
cores/<core>/cases/**/*.json         eval (recursive, sorted by slash-relative path)
cores/<core>/word-choice.json        eval
cores/<core>/reports/coverage.json   eval (resolver output)
fixtures/<corpus>/{manifest.json,README.md,<lang>/<file>}
```

### 3.2 Runtime-plane parsing

The `CORE.md` gate runs in this order: read → UTF-8 check → blank check (`CORE_EMPTY`) → byte budget → leak scan. The `SKILL.md` gate runs: read → UTF-8 check → budget → leak scan of the full `SKILL.md`, including front matter → walk of the directory for forbidden file names.

The resolver counts invariants as follows:

1. Replace every CRLF with LF.
2. Trim the whole text.
3. Split on `\n[ \t]*\n`, trim each part and drop empty parts.
4. If the first paragraph matches `^#{1,6}\s+\S.*$` (non-multiline mode, so a single line), drop it as the title.
5. In each remaining paragraph, `(?m)^[ \t]*(\d+)\.[ \t]+\S` MUST match exactly once, at offset 0.
6. The parsed integers MUST equal `1..N`, and `N >= 1`.

A failure in any step yields `CORE_INVARIANTS_INVALID`.

### 3.3 `taxonomy.json` and `reports/coverage.json`

```
taxonomy := [Entry+] | {"contracts":[Entry+]} | {"taxonomy":[Entry+]}   // both containers -> TAXONOMY_AMBIGUOUS
Entry    := {"id":ContractID, "key":string, "description":string}         // extra fields ignored
```

Each entry is checked in this order:

1. The entry is an object.
2. The fields `description`, `id` and `key` are present.
3. `id` matches the full ContractID grammar.
4. `key` is non-blank.
5. `key` is not a ContractID.
6. `description` is non-blank.
7. `description` is `<= 300` runes.
8. `key` is unique.
9. `id` is unique.

The resolver then runs in this order:

1. Load the taxonomy.
2. Count invariants (§3.2).
3. Check that the entry count equals the invariant count (`INVARIANT_COUNT_MISMATCH`).
4. Validate `cases/`.
5. Map each case key to its ID (`UNKNOWN_KEY`).
6. For each entry, in taxonomy order, require at least one positive and at least one negative control (`INCOMPLETE_CONTROL_COVERAGE`).
7. Emit the report:

```
{"core":basename, "runtime_invariant_count":N,
 "cases":[{"file":slash-rel,"id","label","taxonomy":[key],"contract_ids":[id]}],
 "contracts":[{"id","key","description","case_ids","case_count",
               "positive_case_ids","negative_case_ids","positive_count","negative_count"}],
 "coverage_matrix":[{"id","key","positive_case_ids","negative_case_ids",
                     "positive_count","negative_count","represented":bool,"complete":bool}],
 "coverage":{"covered_contract_ids","uncovered_contract_ids","covered_count","total_count",
   "ratio":"c/N","positive_control_contract_ids","negative_control_contract_ids",
   "positive_control_count","negative_control_count","control_coverage_ratio":"p/N",
   "complete_count","complete_ratio":"m/N"}}
```

Because the resolver fails closed, every emitted report has `ratio = complete_ratio = N/N`.

### 3.4 `cases/*.json` and contrastive pairs

```
Case   := {"id":str, "label":"positive"|"negative", "taxonomy":[key+ unique non-blank],
           "prompt":str, "samples"?:[Sample+]}                          // extra fields allowed
Sample := {"id":str (unique in case), "language":str, "held_out":bool,
           "violating":{"text":str, "symptoms":[str+ unique]},
           "satisfying":{"text":str}}                                   // non-null "symptoms" here -> MALFORMED_SAMPLE
```

A case is validated in this order: it is an object; the required fields `id`, `label`, `prompt` and `taxonomy` are present; `id`; `label`; `taxonomy`; `prompt`; `samples`; then a recursive scan. The scan rejects any key that matches `(?i)^contract[_ -]?ids?$` and any string value that contains a ContractID (`CONTRACT_ID_IN_CASE`).

**Case-sample gate.** For each case that has samples:

- At least two distinct languages are required (`SAMPLE_LANGUAGE_COVERAGE`).
- At least one pair must have `held_out:true` (`SAMPLE_HELD_OUT_MISSING`).

For each pair:

1. The language must be supported (refusal `SAMPLE_LANGUAGE_UNSUPPORTED`).
2. Every symptom must be one of `unnamed-referent`, `absent-actor`, `unstated-comparison` or `calqued-causal-chain` (refusal `SAMPLE_SYMPTOM_UNKNOWN`).
3. On each side's **raw** text, the target script must hold a strict majority of letters (`SAMPLE_SCRIPT_MISMATCH`).
4. The trimmed texts must differ (`SAMPLE_TEXTS_IDENTICAL`).
5. If `unnamed-referent` is declared and both sides are dominant, the placeholder patterns from §4.2 run on the extracted prose. The violating text must match (`SAMPLE_SYMPTOM_ABSENT`) and the rewrite must not match (`SAMPLE_SYMPTOM_LEAKED`). Only the `ru`/`uk` and `en` patterns exist.
6. Term preservation. Terms are taken from the violating text: figures matched by `\d+(?:[.,]\d+)*` after removing space, U+00A0 or U+202F between two digits; trimmed code-span contents; snake_case tokens; and inner-capital tokens. A figure must appear as a whole match: no adjacent digit and no adjacent `[.,]` followed by a digit. Any other term only needs to appear as a substring (`SAMPLE_TERM_DROPPED`).
7. If both sides are dominant, the rewrite runs through the word-choice gate. Each word-choice violation becomes `SAMPLE_WORD_CHOICE_VIOLATION`.

If no case in the core has any pair, the gate refuses with `SAMPLES_MISSING`.

### 3.5 `word-choice.json` and the prose pipeline

```
{"names":[Entry*], "languages":{"<lang>":{"canonical":[Entry*]}}}   // only the requested <lang> section is validated
```

**Entry rules:**

- An entry is trimmed and non-empty.
- Its characters are letters, digits, single interior spaces, and `.'’-/#@+_`.
- Entries are unique within their list after case-folding.
- Each entry contains at least one letter.
- A canonical entry MUST NOT contain a target-script letter.
- A letters-only canonical entry is stored lower-cased in a lookup set. A letters-only name is stored as an exact-match lookup.
- Every other entry becomes a mask. Masks are sorted by rune length, longest first, and applied before tokenisation, with a word boundary on each side (no adjacent letter, digit or `_`). Canonical masks match case-insensitively; name masks match case-sensitively.

**Extraction order:**

1. Replace every CRLF with LF.
2. Blank front matter. This applies only when the text has at least 3 lines, line 1 is `---`, line 2 matches the front-matter-key regex, and a later line is `---`.
3. Line pass. A fence opens on a line matching the fence regex and closes on a later line with the same three-character marker. The opening line and every line until the close are blanked. Outside fences, blockquote lines are blanked. End of file inside a fence is a refusal: `FENCE_UNCLOSED` with the opening line number.
4. Blank inline code. A backtick run of length *k* pairs with the next run of exactly *k* backticks, and the pair may span lines.
5. Blank, in this order: URLs, link destinations, autolinks, HTML comments, HTML tags.

Blanking replaces each rune with one space and keeps newlines.

**Judging:**

1. Count letters per script. If there are zero letters, refuse with `PROSE_EMPTY`. If `target*2 <= total`, refuse with `TARGET_SCRIPT_NOT_DOMINANT`.
2. Apply the masks.
3. Tokenise into maximal runs of the entry character class.
4. Trim `.'’-/#@+` from both ends of each token. Skip tokens that have no letters or only target-script letters.
5. Remove emphasis `_`. An underscore stays only when both of its nearest neighbours that are not `_` are letters or digits.
6. Split compounds. If the token splits on `-` or `_` into more than one part and some part has a target-script letter, judge each part separately. Otherwise judge the token whole.
7. Classify each part or token:
   - It is an identifier if it contains a digit, `_`, `#` or `@`.
   - Otherwise, if it has no `./+`, it is a word.
   - Otherwise, split it on `./+`. It is an identifier if any part is not letters-only (an empty part counts as not letters-only), or if it contains `.` and its last part is 1–4 lowercase ASCII letters. If neither holds, each part is a word.
8. Split each word on `-`, then on `'` or `’`. Drop apostrophe parts after the first when they are a single rune (clitics).
9. Judge each foreign letter run (a run in any script other than the target):
   - admitted if it is in the canonical set after lower-casing,
   - else admitted if it is an exact name,
   - else admitted as an identifier if it is camelCase (contains a lowercase letter and an uppercase letter at an index above 0),
   - else it is reported as `FOREIGN_WORD_NOT_CANONICAL`.

**Report shape:** `{language, script, target_letters, total_letters, foreign_words, canonical, names, identifiers, violation_count, violations:[{code,line,column,word,detail}]}`.

### 3.6 `fixtures/<corpus>/manifest.json` and the verification flow

```
{"schema_version":1, "source_repository":str, "pinned_commit":40-hex, "pinned_date":str,
 "files":[{"path":"<lang>/<file>", "language":"<lang>", "sha256":64-hex,
           "size_bytes":int>=0, "source_path":safe-rel-path}]}
```

`schema_version` and `size_bytes` MUST be JSON integers (no `.`, `e` or `E`). The `sha256` comparison is case-insensitive.

**Verification flow:**

1. Refuse if the root is a symlink.
2. Check that the root exists and is a directory.
3. Refuse if `manifest.json` is a symlink.
4. Read the manifest, check UTF-8 and decode it with UseNumber.
5. Check the top-level fields and the schema version.
6. Check that `pinned_commit` is 40 hex characters.
7. Check each entry: path safety; exactly 2 segments; not reserved; not a duplicate; non-blank language; the first segment equals the language; `sha256` is 64 hex characters; `source_path` safety.
8. Walk the tree. Refuse any symlink. Collect files, excluding root-level `manifest.json` and `README.md`.
9. Refuse on unmanifested files. Only the lexicographically first one is reported.
10. Refuse on missing files.
11. For each entry in manifest order, read the file, compare its size, then compare its SHA-256 digest.
12. Return `{count, pinned_commit}`.

**Path safety:** the path is non-empty, contains no NUL and no `\`, does not start with `/`, has no segment that is empty, `.` or `..`, and is unchanged by `path.Clean`.

**Pinning flow:**

1. Check that the commit is 40 hex characters.
2. Check the output directory. It is refused if the cleaned path is `.` or `/`, contains `..`, or is a symlink.
3. Clone with `--filter=blob:none --no-checkout`, fetch the commit, check it out detached, and require that `rev-parse HEAD` equal the requested commit.
4. Set `pinned_date` to the date part of the committer ISO date.
5. Copy every file under `posts/` that matches `^(?P<slug>.+)\.(?P<language>[a-z]{2,3})\.(?P<ext>md|mdx)$` to `<lang>/<slug>.<ext>`, sorted by name.
6. Write `manifest.json` with 2-space indentation and a trailing LF, plus `README.md`.
7. Zero matching posts is an error.

## 4. Closed File, Schema & Refusal Code Contract

### 4.1 Limits

| Artifact | Limit |
|---|---:|
| `CORE.md` | 4096 B |
| `SKILL.md` | 2048 B |
| taxonomy `description` | 300 runes |
| Pairs per case: distinct languages | ≥ 2 |
| Fixture path segments | exactly 2 |
| Word-choice dominance | target letters × 2 > total letters |

### 4.2 Patterns

```
ContractID           \b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-[0-9]+\b      (matches DEV-WRITER-01; not T-209 or dev-writer-01)
EvalMetadata (all (?i)):
  \btaxonomy(?:\.json)?\b
  \bcontract[_ -]?ids?\b|\bcase[_ -]?ids?\b
  \bcoverage\s+(?:matrix|report|data)\b|\bcoverage\s*[:=]
  \beval(?:uation)?\s+(?:metadata|plane|case|report|routing|protocol)\b|\beval(?:uation)?\s*[:=]
  \bcases?[- ]to[- ]invariants?\b
  \bcitation\s+matrix\b
  \bscoring\s+instructions?\b
  \bevaluation\s+criteria\b
  \b(?:build-judge-prompt|merge-judge-slices|merge-counterpart-audits|derive-lossless-judgment-shape|run_judge_slices|evaluate_mutations)\b
ForbiddenSkillFile   (?i)(?:eval|evaluation|taxonomy|judge|mutation|protocol|rubric)   on slash-relative path
CaseContractField    (?i)^contract[_ -]?ids?$
Fence                ^[ \t]{0,3}(```|~~~)
Blockquote           ^[ \t]{0,3}>
FrontMatterKey       ^[A-Za-z_][A-Za-z0-9_.-]*:(?:[ \t]|$)
URL                  (?:https?://|www\.)[^\s<>()\[\]]+
LinkDest             \]\((?:<[^<>\n]*>|[^\s()]*)(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\)))?[ \t]*\)
Autolink             <[^<>\s]+@[^<>\s]+>|<[A-Za-z][A-Za-z0-9+.-]*:[^<>\s]*>
HTMLComment          (?s)<!--.*?-->
HTMLTag              </?[A-Za-z][A-Za-z0-9-]*(?:\s+[A-Za-z_:][\w.:-]*(?:\s*=\s*(?:"[^"\n]*"|'[^'\n]*'|[^\s"'=<>`]+))?)*\s*/?>
Placeholder ru/uk    (?i)(?:^|[^\pL\pN_-])(?:то|того|тому|тем|том)\s*,?\s+(?:что|чего|чему|чем)(?:$|[^\pL\pN_-])
Placeholder en       what(?:ever)? | whichever | that\s+which | the\s+(?:thing|things|one|ones|part|parts)\s+(?:that|which)
                     (each (?i), bounded by (?:^|[^\pL\pN_-]) … (?:$|[^\pL\pN_-]))
Terms                \d+(?:[.,]\d+)* ; [A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+ ; [A-Za-z][a-z0-9]+[A-Z][A-Za-z0-9]*
Commit / Digest      ^[0-9a-fA-F]{40}$ / ^[0-9a-fA-F]{64}$
```

### 4.3 Closed refusal and violation codes

R means a refusal: the gate aborts and emits no report or result. V means a violation: a located report entry, after which the gate fails. Codes from cases and word-choice that reappear under the resolver or the case-sample gate keep their names and are re-sourced to the case, sample or file.

| Code | Gate / Subsystem | Trigger | Fail-Closed Behavior |
|---|---|---|---|
| CORE_MISSING | runtimeplane, resolver | `CORE.md` absent | R |
| CORE_READ_ERROR | runtimeplane, resolver | Read error or invalid UTF-8 | R |
| CORE_EMPTY | runtimeplane | Whitespace-only `CORE.md` | V |
| RUNTIME_BUDGET_EXCEEDED | runtimeplane | `CORE.md` > 4096 B | V |
| CONTRACT_ID_LEAK | runtimeplane | ContractID in `CORE.md` or `SKILL.md` | V (line:col) |
| EVAL_METADATA_LEAK | runtimeplane | EvalMetadata match | V (line:col) |
| SKILL_MISSING | runtimeplane | `SKILL.md` absent | R |
| SKILL_READ_ERROR | runtimeplane | Read error, invalid UTF-8 or walk error | R |
| SKILL_BUDGET_EXCEEDED | runtimeplane | `SKILL.md` > 2048 B | V |
| SKILL_EVAL_FILE_LEAK | runtimeplane | Sibling path matches ForbiddenSkillFile | V |
| CASES_MISSING | cases | `cases/` absent | R |
| CASES_INVALID | cases | `cases/` not a directory, stat error or walk error | R |
| MALFORMED_CASE | cases | Read, JSON or shape error, or a duplicate taxonomy key in the case | R |
| INVALID_CASE_LABEL | cases | Label not `positive`/`negative` | R |
| CONTRACT_ID_IN_CASE | cases | CaseContractField key, or ContractID in any string | R |
| MALFORMED_SAMPLE | cases | Sample shape error, or symptoms on the satisfying side | R |
| DUPLICATE_SAMPLE_ID | cases | Repeated sample ID within a case | R |
| DUPLICATE_CASE_ID | cases | Repeated case ID under `cases/` | R |
| TAXONOMY_MISSING | resolver | `taxonomy.json` absent | R |
| TAXONOMY_INVALID | resolver | Read, UTF-8 or JSON error, wrong container type, or zero entries | R |
| TAXONOMY_AMBIGUOUS | resolver | Both `contracts` and `taxonomy` present | R |
| TAXONOMY_ENTRY_INVALID | resolver | Entry not an object, a field missing, or a blank key or description | R |
| INVALID_CONTRACT_ID | resolver | `id` is not a full ContractID | R |
| TAXONOMY_KEY_INVALID | resolver | `key` is a ContractID | R |
| TAXONOMY_DESCRIPTION_TOO_LONG | resolver | Description > 300 runes | R |
| DUPLICATE_TAXONOMY_KEY | resolver | Repeated key | R |
| DUPLICATE_CONTRACT_ID | resolver | Repeated ID | R |
| CORE_INVARIANTS_INVALID | resolver | §3.2 parse failure | R |
| INVARIANT_COUNT_MISMATCH | resolver | Entry count ≠ N | R |
| UNKNOWN_KEY | resolver | Case key not in the taxonomy | R |
| INCOMPLETE_CONTROL_COVERAGE | resolver | Key lacks a positive or a negative control | R |
| LANGUAGE_UNSUPPORTED | wordchoice | Language not in the script map | R |
| POLICY_MISSING | wordchoice | `word-choice.json` absent | R |
| POLICY_INVALID | wordchoice | Read, UTF-8, JSON or shape error, or a bad entry (§3.5) | R |
| LANGUAGE_NOT_IN_POLICY | wordchoice | No `languages.<lang>` section | R |
| TEXT_MISSING | wordchoice | Text file absent | R |
| TEXT_READ_ERROR | wordchoice | Read error or invalid UTF-8 | R |
| FENCE_UNCLOSED | wordchoice | Fence never closed | R |
| PROSE_EMPTY | wordchoice | No prose letters remain | R |
| TARGET_SCRIPT_NOT_DOMINANT | wordchoice | target×2 ≤ total | R |
| FOREIGN_WORD_NOT_CANONICAL | wordchoice | Unadmitted foreign run | V (line:col) |
| SAMPLES_MISSING | casesamples | No case carries a pair | R |
| SAMPLE_LANGUAGE_UNSUPPORTED | casesamples | Pair language unsupported | R |
| SAMPLE_SYMPTOM_UNKNOWN | casesamples | Symptom outside the four facets | R |
| SAMPLE_PROSE_ERROR | casesamples | Prose extraction failed during the placeholder check | R |
| SAMPLE_LANGUAGE_COVERAGE | casesamples | Case pairs cover fewer than 2 languages | V |
| SAMPLE_HELD_OUT_MISSING | casesamples | No held-out pair in the case | V |
| SAMPLE_SCRIPT_MISMATCH | casesamples | A side not dominant in its language | V |
| SAMPLE_TEXTS_IDENTICAL | casesamples | Trimmed sides equal | V |
| SAMPLE_SYMPTOM_ABSENT | casesamples | Declared `unnamed-referent` not found in the violating text | V |
| SAMPLE_SYMPTOM_LEAKED | casesamples | Placeholder found in the rewrite | V |
| SAMPLE_TERM_DROPPED | casesamples | Figure or identifier missing from the rewrite | V |
| SAMPLE_WORD_CHOICE_VIOLATION | casesamples | Rewrite fails word-choice | V |
| SYMLINK_NOT_ALLOWED | fixtures | Root, manifest or any walked entry is a symlink | R |
| FIXTURE_ROOT_MISSING | fixtures | Root absent | R |
| FIXTURE_ROOT_INVALID | fixtures | Root not a directory, or stat error | R |
| MANIFEST_MISSING | fixtures | `manifest.json` absent | R |
| MANIFEST_INVALID | fixtures | Read, UTF-8, JSON or type error, or schema ≠ integer 1 | R |
| MANIFEST_FIELD_MISSING | fixtures | Top-level field absent | R |
| PINNED_COMMIT_INVALID | fixtures (verify, pin) | Commit not 40 hex | R |
| FILE_ENTRY_INVALID | fixtures | Entry shape or type, blank language, or bad sha256 | R |
| FILE_PATH_INVALID | fixtures | Unsafe, non-canonical, not 2 segments, or reserved path | R |
| DUPLICATE_PATH | fixtures | Repeated `path` | R |
| LANGUAGE_MISMATCH | fixtures | First segment ≠ `language` | R |
| DIRECTORY_READ_ERROR | fixtures | Walk error | R |
| UNMANIFESTED_FILE | fixtures | File on disk not declared | R |
| FILE_MISSING | fixtures | Declared file absent | R |
| FILE_UNREADABLE | fixtures | Read error | R |
| SIZE_MISMATCH | fixtures | Byte count ≠ `size_bytes` | R |
| SHA256_MISMATCH | fixtures | Digest ≠ `sha256` | R |
| UNSAFE_OUTPUT_DIR | fixtures (pin) | Output dir `.`, `/`, contains `..`, or a symlink | R |

Pinning can also fail without a code: a git failure, a commit mismatch, or zero posts. These still abort, but they sit outside the closed set.

## 5. Honest Threat Model

**T1. Eval-plane leakage into the runtime.**
- Mitigation: the ContractID scan, the nine EvalMetadata patterns, and the forbidden-file-name check on the skill directory.
- Not guaranteed:
  - A paraphrased leak passes, for example "the scoring rubric" (`rubric` is checked only in file names).
  - A reformatted ID passes, for example `dev-writer-01` or `DEV WRITER 01`.
  - The *contents* of sibling skill files whose names do not match are not scanned.
  - Byte-copies of `CORE.md` placed outside the gated paths are not scanned by this gate.
  - Invariant numbering is checked by the resolver, not by the runtime gate.

**T2. Rubric patch-stacking and Goodhart bloat.**
- Mitigation: the 4096 B and 2048 B caps; the 300-rune description cap, which blocks pasting a `CORE.md` paragraph into the taxonomy; one marker per paragraph; the requirement that the entry count equal N; and the requirement of both controls.
- Not guaranteed:
  - The extraction criterion ("changes the produced text") is never checked mechanically.
  - The budget counts bytes, not tokens.
  - Cases can be written to pass.
  - Semantic alignment between entries and invariants is open (SC-ARCH-014).

**T3. Code-fence smuggling in word-choice scanning.**
- Mitigation: an unclosed fence is refused (`FENCE_UNCLOSED`), so it cannot blank the rest of the text. An unclosed HTML comment is judged as prose.
- Not guaranteed:
  - A *closed* fence, an inline code span, a blockquote, front-matter values, link titles and bare-attribute tags such as `<evidence review>` still hide arbitrary foreign words.
  - A fence closes on the first matching three-character marker, which diverges from CommonMark for 4-backtick fences.
  - Transliterated foreign words are invisible because the gate is script-based.
  - Shape-admitted identifiers such as `e.g.` and `foo.bar` bypass the policy.
  - Indented code is judged as prose. This can cause false positives but never a false clean.

**T4. Path traversal and symlink escape.**
- Mitigation (verify): lexical path safety (§3.6), the 2-segment rule, and refusal of any symlink at the root, at the manifest, or anywhere in the walk.
- Not guaranteed:
  - There is a time-of-check-to-time-of-use window between the walk and the reads, and a read follows a symlink swapped in during that window.
  - The pinning output guard is lexical only. It accepts any other absolute path and then runs `RemoveAll` on it.
  - Pinning reads `posts/*` through a call that follows symlinks, so a hostile upstream symlink can copy a host file into the fixtures (open: SC-GATE-016).
  - The case loader follows a symlinked `*.json` file.

**T5. Gaming contrastive-sample metrics.**
- `gate-case-samples` checks pair integrity only. It is NEVER an article readability judge. It MUST NOT be run on an article, and a pass says nothing about whether either text reads well.
- Only `unnamed-referent` is decided from the text. The other three symptoms are declarations.
- `held_out` is self-asserted.
- Identifiers are matched as substrings, so `created_at` counts as kept inside `created_at_index`.
- A figure that is kept but misstated passes, and numbers written as words are invisible.
- Dominance is computed on the raw text, code included.
- `hy` and `ka` have no placeholder patterns, so declaring `unnamed-referent` there always yields `SAMPLE_SYMPTOM_ABSENT`. This fails closed and cannot be gamed.
- The gate does not check that keys resolve, so the resolver MUST also run.

**T6. Integrity of the fixture corpus.**
- SHA-256 detects drift from the manifest, but the manifest is unsigned. A coordinated edit of both the bytes and the manifest passes. The trust anchor is the signed commit history of this repository.
- `pinned_commit` and `source_path` cannot be re-checked offline.
- `pinned_date` is not validated as a date.
- UTF-8 is not enforced (open: SC-GATE-017).

## 6. Conformance Matrix

Positive and negative controls listed here come only from the named test functions. "Gap" lists rule paths that no listed test exercises.

| Rule ID | Package | Positive control | Negative control | Gap |
|---|---|---|---|---|
| SC-ARCH-001 | internal/runtimeplane | TestGateCoreLiveRepoPasses | TestGateCoreRejectsLeaksAndBudget | Loader-side isolation is not tested |
| SC-ARCH-002 | internal/runtimeplane | TestGateCoreLiveRepoPasses | TestGateCoreRejectsLeaksAndBudget | CORE_EMPTY |
| SC-ARCH-003 | internal/resolver | TestResolveLiveDeveloperWriter (N=12) | TestResolveNegativeControls (unnumbered paragraph) | Non-consecutive numbering, two markers, title only |
| SC-ARCH-004 | internal/runtimeplane | TestGateSkillLiveRepoPasses | TestGateSkillRejectsEvalRoutingAndEvalFiles | SKILL_BUDGET_EXCEEDED |
| SC-ARCH-005 | internal/contracts | TestContractIDPattern | TestContractIDPattern (`T-209`, lowercase) | — |
| SC-ARCH-006 | internal/resolver | TestResolveLiveDeveloperWriter | TestResolveNegativeControls (description too long, ambiguous) | Duplicate key or ID, INVALID_CONTRACT_ID, TAXONOMY_KEY_INVALID, INVARIANT_COUNT_MISMATCH |
| SC-ARCH-007 | internal/cases, internal/resolver | TestValidateDirLiveCases (36) | TestValidateDocumentRejectsBadLabelAndContractField; TestResolveNegativeControls (ID in prompt) | DUPLICATE_CASE_ID, CASES_MISSING |
| SC-ARCH-008 | internal/cases, internal/casesamples | TestCaseSamplesLiveDeveloperWriter (6 pairs, 4 held out) | — | MALFORMED_SAMPLE, DUPLICATE_SAMPLE_ID |
| SC-ARCH-009 | internal/wordchoice | TestWordChoiceEdgeCasesAndRefusals (LoadPolicy) | — | All POLICY_* paths |
| SC-ARCH-010 | internal/resolver | TestResolveLiveDeveloperWriter (12/12) | TestResolveNegativeControls (no report on error) | Byte equality with the committed `coverage.json` |
| SC-ARCH-011 | internal/fixtures | TestVerifyLiveBlogFixtures (14); TestVerifyNegativeControls (valid baseline) | TestVerifyNegativeControls | — |
| SC-ARCH-012 | internal/fixtures | — | — | Pinning untested |
| SC-ARCH-013 | all | By construction | — | No network-denial test |
| SC-ARCH-014 | — | — | — | Open |
| SC-GATE-001 | internal/runtimeplane | TestGateCoreLiveRepoPasses; TestGateSkillLiveRepoPasses | TestGateCoreRejectsLeaksAndBudget; TestGateSkillRejectsEvalRoutingAndEvalFiles | Sort-order assertion |
| SC-GATE-002 | internal/runtimeplane | TestGateCoreLiveRepoPasses | TestGateCoreRejectsLeaksAndBudget | Skill budget |
| SC-GATE-003 | internal/runtimeplane | — | — | CORE_MISSING/READ_ERROR, SKILL_MISSING/READ_ERROR |
| SC-GATE-004 | internal/resolver | TestResolveNegativeControls (valid mini core) | TestResolveNegativeControls (UNKNOWN_KEY, INCOMPLETE_CONTROL_COVERAGE, CONTRACT_ID_IN_CASE, TAXONOMY_AMBIGUOUS) | TAXONOMY_MISSING |
| SC-GATE-005 | internal/wordchoice | TestWordChoiceEdgeCasesAndRefusals (front matter, code, blockquote) | TestWordChoiceEdgeCasesAndRefusals | Links, HTML, autolinks |
| SC-GATE-006 | internal/wordchoice | TestWordChoiceFixtures | TestWordChoiceEdgeCasesAndRefusals (FENCE_UNCLOSED, TARGET_SCRIPT_NOT_DOMINANT, PROSE_EMPTY) | LANGUAGE_*, TEXT_* |
| SC-GATE-007 | internal/wordchoice | TestWordChoiceFixtures (ru-canonical: 0); TestWordChoiceEdgeCasesAndRefusals (masks, names, identifiers) | TestWordChoiceFixtures (ru-gratuitous: 5); TestWordChoiceEdgeCasesAndRefusals (emphasis, compounds, lowercase names) | — |
| SC-GATE-008 | internal/wordchoice | TestWordChoiceEdgeCasesAndRefusals | — | Invalid-entry refusal |
| SC-GATE-009 | internal/casesamples | TestCaseSamplesLiveDeveloperWriter | TestCaseSamplesCatchesDroppedFigureAndLeakedSymptom (LANGUAGE_COVERAGE, HELD_OUT_MISSING, SYMPTOM_LEAKED, TERM_DROPPED) | SCRIPT_MISMATCH, TEXTS_IDENTICAL, SYMPTOM_ABSENT, WORD_CHOICE_VIOLATION |
| SC-GATE-010 | internal/casesamples | — | — | All refusals |
| SC-GATE-011 | — | Procedural | — | Not mechanically enforced |
| SC-GATE-012 | internal/fixtures | TestVerifyNegativeControls (valid baseline) | — | All MANIFEST_* and FILE_ENTRY/PATH codes |
| SC-GATE-013 | internal/fixtures | TestVerifyLiveBlogFixtures | TestVerifyNegativeControls (UNMANIFESTED_FILE) | FILE_MISSING, SYMLINK_NOT_ALLOWED |
| SC-GATE-014 | internal/fixtures | TestVerifyLiveBlogFixtures | TestVerifyNegativeControls (SHA256_MISMATCH) | SIZE_MISMATCH |
| SC-GATE-015 | internal/fixtures | — | — | Pinning untested |
| SC-GATE-016 | — | — | — | Open, not implemented |
| SC-GATE-017 | — | — | — | Open, not implemented |
| SC-GATE-018 | cmd/semcore | — | — | Not covered by the listed `internal/*` tests |

---

### SPEC-002: Developer-Writer Semantic Core (developer-writer)

- **Key:** `SPEC-002` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Depth:** `1` · **Revision:** `r2` (`rev_po4ua32pg3qt5xqypjvcqp7hai`)
- **Grounded On:** `AXIOM-001`
- **Supports:** `CONF-002`, `CONF-003`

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

---

### SPEC-003: Runtime Delivery — Per-Core Skills, Writer Context Packages & Lockfile Ownership

- **Key:** `SPEC-003` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Depth:** `2` · **Revision:** `r2` (`rev_biwkzzfmbgssareud3na2rerhe`)
- **Grounded On:** `SPEC-001`
- **Supports:** `CONF-002`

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

---

### SPEC-004: Pure Go Stdlib CLI (semcore) & Runtime-Plane Budget Gate

- **Key:** `SPEC-004` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Depth:** `2` · **Revision:** `r2` (`rev_qfey7ylzz3qyur5quj33lklidy`)
- **Grounded On:** `SPEC-001`
- **Supports:** `CONF-002`, `CONF-003`, `CONF-004`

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

---

### SPEC-005: Bare-Profile Multi-Harness A/B Evaluation, Blinded Judging & Reversible Diagnostic Markers

- **Key:** `SPEC-005` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Depth:** `1` · **Revision:** `r2` (`rev_drex6faehc22odzeqmfecn734y`)
- **Grounded On:** `AXIOM-001`
- **Supports:** `ADR-004`, `CONF-003`, `SPEC-006`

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

---

### SPEC-006: Universal Writer Semantic Core (writer), Composable Mixins & Reference-Free Four-Stage Evaluation Contract

- **Key:** `SPEC-006` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Depth:** `2` · **Revision:** `r3` (`rev_xrlfwqkejiyukcfpw3ndmp6hle`)
- **Grounded On:** `AXIOM-001`, `SPEC-001`, `SPEC-005`
- **Supports:** `CONF-004`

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

---

## 4. Architectural Decision Records (ADRs)

### ADR-001: Close v27 & Pilot T1/C2 Non-Qualifying, Retire Model Admission Reviewer, Cancel Third Taxonomy Article

- **Key:** `ADR-001` · **Type:** `adr` · **State:** `accepted` · **Support:** `supported` · **Depth:** `1` · **Revision:** `r1` (`rev_vyk34wwmynedaw6vgubaua53ry`)
- **Grounded On:** `AXIOM-001`

Decision (recorded 2026-10-10/11 in docs/research/semantic-core-validation-disposition-20261011.md, cores/developer-writer/reports/v27-bounded-negative-result.md, docs/research/validation-pilot-t1-c2-20261010.md, and docs/research/source-reviewer-diagnosis/report.md):
1. Close developer-writer v27 mutation series as NON-QUALIFYING: 3 admitted docs (run-81, run-84, run-87), 3/3 judge merges rejected by frozen evidence gates (missing numeric tokens 21, 25%, 5; incomplete category_checks), AND verified surviving Rule 5 defect on run-81 (evidence-rollback separated by 3 paragraphs + heading). No core-off baseline was run.
2. Close feasibility pilot T1/C1/C2 (STORY-261005-3o3qnu) as NON-QUALIFYING bounded stop: T1 failed at attempt 2 (Gemini --approval-mode plan + 30k Claude CLI context overhead); C1 failed at attempt 3 (Gemini IneligibleTierError); C2 crossed hard cap at 579,178 > 500,000 input tokens across 26 attempts before fixed executor refused re-entry (c2_cumulative_pool_exhausted). No C3/T2/T3/reroll follows.
3. Retire model-based source-admission reviewer as an admission gate: zero added value in v26 (admitted 8/8 on all 4 rejected sources), inverted absent-support traps, violated frozen adjacency rule, contradicted its own booleans.
4. Cancel premise-gated third taxonomy article (TASK-260927-1cmnk9) as not applicable; preserve honest claims boundary across both semantic-cores and taxonomy-research.

---

### ADR-002: Adequacy Audit & Repository Simplification — Purge Dead Pilot/Ceremony Bloat & Restore Compact Core Discipline

- **Key:** `ADR-002` · **Type:** `adr` · **State:** `accepted` · **Support:** `supported` · **Depth:** `2` · **Revision:** `r2` (`rev_r5ak4qazu5otj6ivtmw6qyphvm`)
- **Grounded On:** `SPEC-001`

Candid adequacy audit findings (2026-11-30) and structural simplification decisions:
1. Purge dead terminated feasibility pilot (13,159 LOC): remove historical pilot artifacts (16 spec files containing leaked local workstation home paths, 5 pilot Python modules totaling 4,716 LOC, 6 pilot test suites totaling 4,983 LOC, and pilot T1 fixtures) — all built exclusively for a closed Oct 2026 pilot that explicitly will never resume. Sanitized historical disposition reports remain in docs/research/ and Git history.
2. Purge repository clutter and privacy leaks: remove committed root review verdict artifacts, legacy CLAUDE.md symlink (enforcing AGENTS.md-only root instructions), hidden .scripts/, untracked legacy dot-dirs, orphan worktrees, transient scratch caches, and obsolete keeper scaffolding. Redact all hardcoded local workstation home paths from tracked public files.
3. Salvage legacy clean-launch prototype onto unmerged archive branch feat/clean-launch-candidate pending supersession by pure Go bare-profile evaluation (SPEC-005), eliminating leaked local home paths and external temp-snapshot tool dependencies.
4. Track remaining high-bloat debt for immediate remediation:
   - CORE.md 3x bloat (9,130 B vs 3,114 B baseline; rubric patches leaking into runtime) -> resolved under SPEC-002 (compressed to 3,904 / 4,096 B).
   - SKILL.md eval contamination (71.6% / 3,533 B eval-harness routing + 30 KB evaluation-protocol.md) and missing runtime budget gate -> resolved under SPEC-003 & SPEC-004 (compressed to 1,280 / 2,048 B).
   - Obsolete 85 KB 144-UNRUN-vector docs/protocol.md and 4,971-LOC v27 mutation harness -> removed under ADR-003 and replaced by SPEC-004 & SPEC-005.

---

### ADR-003: Replace Python Tooling with Pure Go Stdlib CLI & Delete Dead v27 Harness / 144-Vector Protocol

- **Key:** `ADR-003` · **Type:** `adr` · **State:** `accepted` · **Support:** `supported` · **Depth:** `2` · **Revision:** `r2` (`rev_vrgpv3zngw47caz3n6vqsujroe`)
- **Grounded On:** `SPEC-001`

Decision (2026-11-30, Founder Mandate):
- Rewrite all living deterministic gates, runtime loader, and bare-profile A/B harness in pure Go stdlib (cmd/semcore + internal/*, go.mod github.com/relux-works/semantic-cores).
- Delete ALL Python files (tools/*.py, tests/*.py, docs/research/source-reviewer-diagnosis/check_premises.py), the dead 228 KB tools/evaluate_mutations.py + launchers/schemas/4,488L tests, and the obsolete 85 KB 144-UNRUN-vector docs/protocol.md.
- Retire the unmerged Python branch feat/clean-launch-candidate once semcore eval supersedes it with cross-harness bare-profile isolation.
- Tradeoff: historical v27 mutation-harness code remains preserved in Git history (tag archive-2026-10-27 / commit 2ed7db6) rather than burdening active development with 487s test runs and 10K lines of dead Python.

---

### ADR-004: Strong-Model Bare-Profile A/B Eval Roster & Effort Guardrails

- **Key:** `ADR-004` · **Type:** `adr` · **State:** `accepted` · **Support:** `supported` · **Depth:** `2` · **Revision:** `r2` (`rev_mew77el2njkaboyk6qlnilzbpa`)
- **Grounded On:** `SPEC-005`

Decision (2026-11-30; evolved 2026-12-01 under SPEC-005):
- Require current-generation models at effort >= high for primary bare-profile A/B evaluation across enabled external model execution providers (abstract interface defined in SPEC-005; non-normative examples: Claude Code, Codex CLI, Antigravity CLI, and local OpenAI-compatible HTTP endpoints).
- Initial Round 1 flagship selection paired Claude claude-opus-5-5 (high), Codex gpt-6.1-sol (high), and Antigravity gemini-4-neon-xhigh (xhigh) based on host runtime tier classification (e.g., Haligward runtime guide flagship tiers) to avoid confounding model tier with harness or core behavior.
- Empirical evolution: Round 1 observed 3–5+ minute latencies and a 5-minute timeout on gemini-4-neon-xhigh, so Rounds 2–3 standardized the 3-model default roster on effort=high using gemini-4-argon-high alongside claude-opus-5-5 and gpt-6.1-sol, while retaining explicit --roster full / extension / full13 and --model / --effort overrides to evaluate the full 13-model roster (including gemini-4-neon-high, gemini-4-neon-xhigh, gemini-4-carbon-high, gemini-4-hydrogen-high, and local qwen3.8-27b with --local-no-think).

---

## 7. Executable Conformance Suites

### CONF-001: Legacy Python Conformance Suite (Deprecated — Superseded by CONF-002)

- **Key:** `CONF-001` · **Type:** `conformance` · **State:** `deprecated` · **Support:** `supported` · **Depth:** `2` · **Revision:** `r2` (`rev_yy2cr4fbwdxtoqwarnjlqazree`)
- **Grounded On:** `SPEC-001`

# CONF-001: Legacy Python Conformance Suite (Deprecated — Superseded by CONF-002)

Status: Deprecated (superseded by pure Go stdlib conformance suites CONF-002 and CONF-003 under ADR-003).

Historical scope (preserved at Git archive commit 2ed7db6):
- Verified legacy Python stdlib implementations of SPEC-001 and SPEC-003 via `python3 -m unittest discover -s tests` (offline, zero live calls):
  - `tests/test_gates.py`: runtime-plane, case validation, resolver, word-choice, and case-samples gates.
  - `tests/test_core_skills.py`: skill discovery, runtime isolation, and Skillfile lockfile ownership guards.
  - `tests/test_profile_packages.py`: writer profile manifest schema and CORE.md byte-copy parity.
  - `tests/test_fixtures.py`: offline SHA-256 fixture verification and unsafe-path refusal.

All Python test suites were removed under ADR-003 and replaced by the pure Go stdlib `-race` conformance suites in CONF-002 and CONF-003 executed by TOOL-006 (`semcore`).

---

### CONF-002: Go Offline Two-Plane, Resolver, Delivery & CLI Conformance Suite

- **Key:** `CONF-002` · **Type:** `conformance` · **State:** `accepted` · **Support:** `supported` · **Depth:** `3` · **Revision:** `r2` (`rev_6njsxdm5vazy6h2hfoih7co2s4`)
- **Grounded On:** `SPEC-001`, `SPEC-002`, `SPEC-003`, `SPEC-004`

# CONF-002: Go Offline Two-Plane, Resolver, Delivery & CLI Conformance Suite

Executable pure Go 1.25 standard-library conformance suite (zero third-party dependencies, zero live model calls) verifying SPEC-001, SPEC-002, SPEC-003, and SPEC-004.

## Runner & Invocation
- **Runner Tool:** `TOOL-006` (`cmd/semcore` + `go test -race -count=1 ./...`) via `TECH-002` (Go 1.25 stdlib).
- **Commands:**
  - `go vet ./...`
  - `go test -race -count=1 ./internal/contracts ./internal/runtimeplane ./internal/cases ./internal/resolver ./internal/wordchoice ./internal/casesamples ./internal/profiles ./internal/skills ./internal/fixtures ./cmd/semcore`
  - `go run ./cmd/semcore check --project . --core developer-writer`

## Vector Inventory & Refusal Coverage Matrix

| Package / Vector Path | Governing SPEC(s) | Executable Tests & Positive/Negative Controls |
| --- | --- | --- |
| `internal/contracts/contracts_test.go` | SPEC-001, SPEC-004 | `TestContractIDPattern`: positive `DEV-WRITER-01` vs negative `T-209`, lowercase IDs |
| `internal/runtimeplane/gate_test.go` | SPEC-001, SPEC-002, SPEC-003, SPEC-004 | `TestGateCoreLiveRepoPasses`, `TestGateCoreRejectsLeaksAndBudget` (`CONTRACT_ID_LEAK`, `EVAL_METADATA_LEAK`, `RUNTIME_BUDGET_EXCEEDED`), `TestGateSkillLiveRepoPasses`, `TestGateSkillRejectsEvalRoutingAndEvalFiles` (`SKILL_EVAL_FILE_LEAK`, `EVAL_METADATA_LEAK`) |
| `internal/cases/cases_test.go` | SPEC-001, SPEC-002 | `TestValidateDirLiveCases` (all 36 case files in `cores/developer-writer/cases/`), `TestValidateDocumentRejectsBadLabelAndContractField` (`INVALID_CASE_LABEL`, `CONTRACT_ID_IN_CASE`) |
| `internal/resolver/resolver_test.go` | SPEC-001, SPEC-002, SPEC-004 | `TestResolveLiveDeveloperWriter` (`12/12` coverage, 36 cases), `TestResolveNegativeControls` (`UNKNOWN_KEY`, `INCOMPLETE_CONTROL_COVERAGE`, `CONTRACT_ID_IN_CASE`, `TAXONOMY_DESCRIPTION_TOO_LONG`, `TAXONOMY_AMBIGUOUS`, `CORE_INVARIANTS_INVALID`) |
| `internal/wordchoice/gate_test.go` + `testdata/ru-{canonical,gratuitous}.md` | SPEC-001, SPEC-002 | `TestWordChoiceFixtures` (`ru-canonical.md` 0 violations; `ru-gratuitous.md` 5 violations), `TestWordChoiceEdgeCasesAndRefusals` (`FENCE_UNCLOSED`, `TARGET_SCRIPT_NOT_DOMINANT`, `PROSE_EMPTY`, masks, compounds, emphasis, exact names, identifiers) |
| `internal/casesamples/gate_test.go` | SPEC-001, SPEC-002 | `TestCaseSamplesLiveDeveloperWriter` (6 pairs, 4 held-out), `TestCaseSamplesCatchesDroppedFigureAndLeakedSymptom` (`SAMPLE_LANGUAGE_COVERAGE`, `SAMPLE_HELD_OUT_MISSING`, `SAMPLE_SYMPTOM_LEAKED`, `SAMPLE_TERM_DROPPED`) |
| `internal/profiles/gate_test.go` | SPEC-002, SPEC-003 | `TestGateLiveProfilesPass` (treatment + baseline manifests & byte parity), `TestGateCatchesCoreDriftAndDuplicateKeys` (`CORE_DRIFT`, `MANIFEST_INVALID`) |
| `internal/skills/skills_test.go` | SPEC-003, SPEC-004 | `TestDiscoverAndLoadLiveRuntimeContext` (default 1-file CORE.md load, nil Evaluation, `Prompt()` unchanged under `--evaluation`) |
| `internal/fixtures/verify_test.go` + `fixtures/blog/manifest.json` | SPEC-001, SPEC-004 | `TestVerifyLiveBlogFixtures` (14 pinned files, SHA-256), `TestVerifyNegativeControls` (`SHA256_MISMATCH`, `UNMANIFESTED_FILE`) |
| `cmd/semcore/main_test.go` | SPEC-004 | `TestCLICheckAndSubcommands` (8-stage `check`, `resolver --output`, `runtime --json`, `discover`, dry-run `eval run`) |

## Explicit Conformance Gaps Tracked Honestly
- Uncovered negative test paths are cataloged transparently in SPEC-001 §6, SPEC-003 §6, and SPEC-004 §6 (including `SKILL_BUDGET_EXCEEDED`, `CORE_EMPTY`, `--role-guidance` traversal, symlink refusal in `profiles`, and atomic `0600` output writes under SC-CLI-013).

---

### CONF-003: Go Bare-Profile Eval Isolation, Local Adapter & Reversible Marker Diagnostics Conformance Suite

- **Key:** `CONF-003` · **Type:** `conformance` · **State:** `accepted` · **Support:** `supported` · **Depth:** `3` · **Revision:** `r1` (`rev_hsn2o2bp3jgwcirxirinckfm3u`)
- **Grounded On:** `SPEC-002`, `SPEC-004`, `SPEC-005`

# CONF-003: Go Bare-Profile Eval Isolation, Local Adapter & Reversible Marker Diagnostics Conformance Suite

Executable pure Go 1.25 standard-library conformance suite (zero live external provider calls, loopback httptest server only) verifying SPEC-005 (and CLI dispatch in SPEC-004 / suite fixtures in SPEC-002).

## Runner & Invocation
- **Runner Tool:** `TOOL-006` (`cmd/semcore` + `go test -race -count=1 ./internal/eval ./internal/markers ./cmd/semcore`) via `TECH-002` (Go 1.25 stdlib).
- **Commands:**
  - `go test -race -count=1 ./internal/eval ./internal/markers ./cmd/semcore`
  - Dry-run CLI verification: `go run ./cmd/semcore eval run --suite cores/developer-writer/eval-suite.json --roster full13 --out /tmp/semcore-dry --core developer-writer`
  - Dry-run marker verification: `go run ./cmd/semcore markers run --suite cores/developer-writer/eval-suite.json --out /tmp/semcore-markers-dry --core developer-writer`

## Vector Inventory & Refusal Coverage Matrix

| Package / Vector Path | Governing SPEC(s) | Executable Tests & Positive/Negative Controls |
| --- | --- | --- |
| `internal/eval/eval_test.go` | SPEC-005, SPEC-002 | `TestScrubEnvStripsAmbientAgentVars` (allowlist env scrubbing stripping ambient/legacy agent prefixes + per-adapter overrides) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestPrepareIsolationBareAndCleanup` (`0700` scratch isolation, `AGENTS.md` core-only parity across `codex`/`agy`, complete cleanup teardown) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestValidateSpecGuardrails` (positive controls for `default`/`full`/`extension`/`full13` + 8 negative refusals for `UNSUPPORTED_MODEL`, `UNSUPPORTED_EFFORT`, `UNSUPPORTED_HARNESS`, `INVALID_LOCAL_URL`) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestFullRosterUniquePairIDs` (unique `pair_id` disambiguation across multi-model harnesses and `local`) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestDryRunSuiteAndBlindUnblindRoundTrip` (zero live calls, `crypto/rand` blind assignment, `blind-key.json`, unblinding & Markdown report rendering) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestExtractAgyJSONAndUsage` (JSON text extraction + `thinking_tokens` telemetry parsing) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestExecuteLocalSerializedAndUsageParsing` (local `httptest` OpenAI-compatible server: max in-flight=1 mutex serialization, `<think>` stripping & `reasoning_chars`, HTTP 500 partial-failure recording under `--continue-on-error`) |
| `internal/markers/markers_test.go` | SPEC-005, SPEC-002 | `TestTagCoreReversibleAndPinnedRealCore` (byte-exact `[DW-01..DW-12]` round-trip & SHA-256 pinning on live `cores/developer-writer/CORE.md`; negative refusals `SOURCE_ALREADY_TAGGED`, `NON_CONSECUTIVE_INVARIANT`) |
| `internal/markers/markers_test.go` | SPEC-005 | `TestVerifyResponsePlantedCalibrationControls` (positive control with valid `links: []` abstention + planted negative controls catching `CROSS_ARM_LINK`, `PHANTOM_MARKER_ID`, `SOURCE_QUOTE_MISMATCH`, `MARKER_LEAK_IN_PROSE`) |
| `internal/markers/markers_test.go` | SPEC-005 | `TestUsageParsersClaudeAndCodex`, `TestRunDiagnosticDryRunSmoke` (3-arm `clean-prod`/`clean-seg`/`tagged-seg` dry-run + blind parity packet emission) |
| `cores/developer-writer/eval-suite.json` | SPEC-002, SPEC-005 | Canonical 3-task EN/RU benchmark fixture (`en-draft-cache`, `ru-edit-token-study`, `en-edit-modcon`) |

## Explicit Conformance Gaps Tracked Honestly
- Remaining uncovered negative paths are cataloged transparently in SPEC-005 §6 (`SCRATCH_HOME`/`SCRATCH_GIT`, `PAIR_ID_MISMATCH`/`UNKNOWN_PAIR`, `DUPLICATE_SEGMENT_LINK`, `EMPTY_SOURCE_QUOTE`, `INVALID_PREFIX`, and open items `SC-EVAL-009`/`015`/`018`/`019`, `SC-MARK-017`).

---

### CONF-004: Universal Writer Core, Mixins & Reference-Free Four-Stage Evaluation Conformance & Calibration Suite

- **Key:** `CONF-004` · **Type:** `conformance` · **State:** `accepted` · **Support:** `unsupported` · **Depth:** `3` · **Revision:** `r2` (`rev_7m2d4vvf4uyctbbcxspcvh5olu`)
- **Grounded On:** `SPEC-004`, `SPEC-006`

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

---

