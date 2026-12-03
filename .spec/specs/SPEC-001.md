<!-- axiloom-spec-sync: key=SPEC-001 type=spec state=accepted rev_no=2 rev_id=rev_3oh7mywf5y63blmlgor6s36g4m -->

> **Key:** `SPEC-001` · **Type:** `spec` · **State:** `accepted` · **Support:** `supported` · **Revision:** `r2` (`rev_3oh7mywf5y63blmlgor6s36g4m`)
> **Grounded On:** [AXIOM-001](./AXIOM-001.md)
> **Supports:** [ADR-002](./ADR-002.md), [ADR-003](./ADR-003.md), [CONF-001](./CONF-001.md), [CONF-002](./CONF-002.md), [SPEC-003](./SPEC-003.md), [SPEC-004](./SPEC-004.md), [SPEC-006](./SPEC-006.md)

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
