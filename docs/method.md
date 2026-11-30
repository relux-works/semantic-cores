# Method

How a semantic core is extracted, which plane each artifact lives in, how
cases join the taxonomy at report time, and how rewrites made with a core are
compared against their originals.

## 1. What a semantic core is

A semantic core is a small, per-writer, per-purpose set of **behavioral
invariants**: rules that describe how a specific kind of writer builds a
specific kind of text — what they keep, what they cut, how they order
evidence and claims, where they stop, what tone and register they hold.

It is deliberately not a universal "good writing" rule list. A universal list
tries to cover every writer and every purpose at once, so it either grows
without bound or stays so generic that it does not change what a model
writes. A core stays narrow (one writer, one family of target texts) and
stays small enough to live in runtime context, because:

- **Small enough to load whole.** The core has to fit in the prompt alongside
  the task at hand, every time, without competing for context budget with the
  work itself.
- **Small enough to disagree with itself rarely.** A short list of invariants
  can be kept mutually consistent by inspection; a long one accumulates rules
  that quietly contradict each other under some input.
- **Behavioral, not aesthetic.** Every invariant is stated so that following
  it or violating it changes the produced text in a way a reader could point
  to. Rules that only *sound* like good advice but do not change output do
  not belong in a core — see the extraction criterion in §4.

Each core is scoped to one writer and one family of target texts (for
example: a strong developer writing technical publications, or a blogger
writing personal-voice posts) and lives in its own `cores/<core>/` directory.

## 2. The two planes

Every core is split across two planes that never mix at runtime.

### Runtime plane — `cores/<core>/CORE.md` (and `agents/skills/semantic-core-<core>/SKILL.md`)

- What the model actually reads when producing text.
- Plain language only: the invariants as a writer would explain them to
  another writer.
- **Hard size budget:** `CORE.md` must stay `<= 4096` bytes (`RUNTIME_BUDGET_EXCEEDED`),
  and the project-local routing `SKILL.md` must stay `<= 2048` bytes (`SKILL_BUDGET_EXCEEDED`)
  with zero eval-protocol files inside the runtime skill directory (`SKILL_EVAL_FILE_LEAK`).
- The runtime artifact has an optional title followed by consecutively numbered
  invariant paragraphs; each paragraph must contain exactly one marker at its
  start. Unnumbered rule paragraphs and multiple markers in one paragraph are
  invalid because they cannot be assigned coverage safely.
- No contract IDs, no taxonomy references, no coverage data, no eval
  metadata or eval-harness routing of any kind. If a string in `CORE.md` or
  `SKILL.md` matches the contract ID pattern or eval-metadata markers
  (enforced by `semcore gate-runtime-plane`), that is a defect in the runtime
  plane, not a feature.
- Nothing here is meaningful to a test harness. It is meaningful only to a
  model or a human writer.

### Eval plane — `cores/<core>/taxonomy.json`, `cores/<core>/cases/`, `cores/<core>/word-choice.json`, `cores/<core>/reports/`

- `taxonomy.json` gives every invariant a **stable contract ID** (the
  identity that survives edits and renames) and a **readable key** (the
  human-facing name used everywhere outside the taxonomy itself), plus a
  concise short description (`<= 300` runes, decoupled from `CORE.md` prose).
- `cases/` holds labelled examples — inputs and expected judgments — that
  reference invariants **by readable key only**. A case's `label` is either
  `positive` or `negative`; every invariant needs both controls. A case file
  never contains a contract ID. A case may also carry `samples`: contrastive
  pairs of concrete texts, one that violates the invariant and one precise
  rewrite of it in the same language, each pair naming which symptoms of the
  failure class the violating text carries and whether its subject is held out
  from the material the invariant was extracted from. The pairs are validated in
  full whenever they are present (§3b), so a malformed pair is a refusal rather
  than an ignored field.
- `reports/` holds resolver coverage output (which contracts have cases,
  which do not) and comparison reports produced against pinned fixtures.
- `word-choice.json` holds, per target language, the foreign terms that are
  canonical in the core's domain and, across languages, the proper names a
  text may keep untranslated. It is the only exemption list the word-choice
  gate (§3a) consults; an addition to it is a reviewed change, not a
  by-product of running the gate.
- None of this plane reaches the model. It exists to let a test harness
  check that the core's invariants are actually exercised and that rewrites
  produced with the core hold up against originals.

The boundary is intentional and load-bearing: it lets the taxonomy be
restructured, renamed, and extended without ever touching what the model
sees, and it lets `CORE.md` be edited by a writer with no knowledge of IDs
without silently breaking eval.

## 3. Joining cases to taxonomy: the resolver, fail-closed

Cases carry readable keys, not IDs, so something has to join the two at
report time. That something is the Go resolver (`semcore resolver` / `internal/resolver`): it loads
`taxonomy.json` and every case under `cases/`, resolves each case's readable
key to its contract ID, and produces a coverage report. The report contains
one matrix row per runtime invariant, with the readable key, stable ID, and
positive and negative case IDs. Its `8/8`-style ratios are measured from the
runtime invariant count and resolved case labels.

The resolver fails closed. It is wrong for it to silently drop, ignore, or
best-effort-guess past any of the following; each one is a non-zero exit with
a named error, and none of them produce a partial report:

- **Unknown key** — a case references a readable key that does not exist in
  `taxonomy.json`.
- **Duplicate key** — the taxonomy defines the same readable key twice.
- **Duplicate ID** — the taxonomy assigns the same contract ID to two
  entries.
- **Ambiguous taxonomy** — a taxonomy object supplies more than one supported
  entry container, such as both `contracts` and `taxonomy`; the resolver does
  not choose one silently.
- **Malformed case** — a case file does not match the required shape (for
  example, missing required fields, or a contract ID present where only a
  readable key is allowed).
- **Incomplete controls** — an invariant is missing either a positive or a
  negative case.
- **Malformed runtime invariant list** — a non-empty runtime paragraph after
  the optional title is not a consecutively numbered invariant. This keeps an
  unnumbered rule from disappearing from the coverage denominator.

Fail-closed here means: an eval run that cannot establish a clean, unambiguous
join between cases and taxonomy must not proceed to report coverage or
comparison numbers on top of that ambiguity. An unresolved case is a defect
to fix, never a case to skip quietly.

## 3a. Judging a text mechanically: the word-choice gate, fail-closed

Most invariants are judged qualitatively through cases and blinded A/B evaluation (`docs/eval.md`). The word-choice
invariant is also checked mechanically by `semcore gate-word-choice` (`internal/wordchoice`),
because its violation is lexical: a word written in a script other than the
target language's script, sitting in prose. The gate reads one Markdown text
with an explicit `--language`, strips front matter (a leading `---` block
whose first line is a `key:` mapping), fenced and inline code, URLs, link
destinations (no whitespace unless bracketed by `<…>`, plus an optional
quoted title), HTML comments and tags (a tag name followed only by
attributes), and blockquoted lines, and then admits a foreign word only when
it is:

- a canonical term listed for that language in `word-choice.json`, matched as
  a whole word or whole phrase, case-insensitively — `pull request` admits
  neither `pull` nor `pull requests`;
- a proper name listed in `word-choice.json`, matched exactly as listed —
  `GitHub` is a name, `github` and `Github` are not, and capitalization alone
  is not a name claim; a lowercase homograph of a name (`go`, `swift`, `git`)
  is a violation unless it is listed as a canonical term for that language;
- an identifier by shape — it carries a digit, an inner `_`, `#`, `@`, or an
  inner capital (`n_prompts`, `v2.3.1`, `SwiftUI`); a token joined only by
  `/`, `+` or `.` is an identifier when a part is not plain letters or its
  last `.`-part has file-extension shape — short lowercase Latin letters
  (`tools/gate_word_choice.py`, `cores/developer-writer`, `SKILL.md`,
  `e.g.`), never a target-script word (`evidence.логи` is prose) — and
  otherwise its parts are judged as words (`review/rewrite`,
  `evidence+review`, `review.rewrite` are prose); an all-caps word is an
  acronym and must be listed.

A listed term or name that is not letters only — a phrase, or a term with
punctuation or a digit (`pull request`, `Wi-Fi`, `C#`, `C++`, `.NET`,
`e-mail`, `Objective-C`) — is matched whole in the prose before tokenisation,
with a word boundary on each side, because the tokeniser would split it into
pieces that can never match; so `Wi` alone, `e-mailing`, and `visual studio`
for the name `Visual Studio` are not admitted, while `Wi-Fi-роутер` keeps its
whole term. An entry may contain only letters, digits, single spaces and
`.'’-/#@+`; an entry with any other character (a backtick, a double space)
can never be matched and is refused at load (`POLICY_INVALID`, naming the
entry) rather than becoming a silent absence.

Punctuation around or between plain words is never an identifier claim: a
`_` that does not sit between two letters or digits is Markdown emphasis and
is removed before any shape check (`_evidence_`, `__review__`,
`_review/rewrite_` and `evidence-_review_` are the words inside; `n_prompts`
keeps its inner `_`), a hyphen or underscore compound with a target-script
part is split into its parts before any shape check (`runtime-контекст`,
`review/rewrite-обработчика`, `evidence+review-логи`, `review.rewrite-план`
and `evidence_логи` are judged word by word), a hyphen between two foreign
words splits them (`Quick-Fix` is two words), every apostrophe part is a
word of its own (`API'evidence` is `API` and `evidence`), and a mixed-script
piece is judged by its foreign letter runs, so a target-script capital inside
a foreign word is never a camel-case claim (`evidenceЛоги` is judged as
`evidence`, `APIом` as `API`).

Every other foreign word is a located `FOREIGN_WORD_NOT_CANONICAL` violation,
and the summary reports the measured ratio (foreign words, and how many were
admitted as canonical, names, or identifiers) rather than a verdict alone.
The gate refuses rather than reporting clean when it cannot judge: a text
whose prose letters are not majority target-script
(`TARGET_SCRIPT_NOT_DOMINANT`), a text with no prose left (`PROSE_EMPTY`), a
code fence that is never closed and would otherwise blank everything after it
(`FENCE_UNCLOSED`, naming the opening line), an unsupported or unlisted
language (`LANGUAGE_UNSUPPORTED`, `LANGUAGE_NOT_IN_POLICY`), a missing or
malformed policy (`POLICY_MISSING`, `POLICY_INVALID`), including a canonical
entry written in the target script.

Stated bounds: the gate is script-based, so a foreign word transliterated
into the target script (`эвиденс`, `ревью`, `рантайм`) is invisible to it by
construction and belongs to the model-judged cases, not to this checker; an
inline quotation in guillemets or quotation marks is not an exemption — only a
blockquote is — so an unavoidable inline quotation is listed or moved;
inflected foreign forms (`PR-ом`, `APIом`) are judged by their Latin part,
but a masked term keeps its exemption only before a hyphenated ending
(`Wi-Fi-ом`), because the word boundary refuses a glued one (`Wi-Fiом` is
judged as `Wi` and `Fi`); a word
admitted by identifier shape (`e.g.`, `foo.bar`, `eVidence`) is not checked
against the policy; a hyphen compound with no target-script part is an
identifier as a whole when it carries a digit anywhere (`v2-runtime`,
`UTF-8`, `sha-256`) or when a joined part carries the hyphen
(`cores/developer-writer`, and so also `review/rewrite-fast`); a
single-letter apostrophe part (`'s`, `'t`) is a clitic and is not judged; a
repeated or mixed joiner run (`evidence//review`, `evidence...review`,
`evidence++review`, `evidence...и`) leaves an empty part, which is not plain
letters, so the token is an identifier as a whole — write an ellipsis with a
space after it; an all-Latin identifier joined to a target-script word by a
hyphen (`n_prompts-счётчик`) is split like any compound and its Latin parts
are judged as words, a false positive that never yields a clean report; an
unclosed HTML comment is judged as prose rather than hiding what follows it;
front-matter values are not judged whatever they hold, so a leading `---`
block that opens with a `key:` line hides its values, while a leading `---`
followed by anything else is a thematic break and the text after it is
prose; a `<…>` run that is syntactically a tag with bare attributes
(`<evidence review rewrite>`) is blanked as a tag, one holding other prose
is not, and attribute values are not judged; a link title after the
destination is not judged whether it is written in `"…"`, `'…'` or `(…)`; a
4-space indented code block is judged as
prose, which can produce a false positive but never a clean report on
gratuitous prose.

## 3b. Judging the evidence mechanically: the case-sample gate, fail-closed

Some invariants change the text in ways no regular expression can decide.
`named-actor-and-action` and `stated-comparison-and-accounting` are the current
examples: the research note in
[`docs/research/comprehension-failures.md`](research/comprehension-failures.md)
measures the obvious lexical candidate — a placeholder reference expanded by a
relative clause — across this project's own pinned Russian corpus and finds it
in prose that reads perfectly well, at a higher density than in the paragraph
that fails its reader. **No gate in this repository decides whether a text is
readable, and `semcore gate-case-samples` is never run against an article.**

What is decidable is whether the contrastive evidence for such an invariant
holds up. A case's `samples` pairs are that evidence, and the gate checks each
pair through the core's own `cases/` directory:

- the declared `language` is supported and its script dominates **both** texts,
  so a pair always contrasts two texts in one language
  (`SAMPLE_SCRIPT_MISMATCH`, and `SAMPLE_LANGUAGE_UNSUPPORTED` as a refusal);
- every declared symptom is one of the named facets of the failure class —
  `unnamed-referent`, `absent-actor`, `unstated-comparison`,
  `calqued-causal-chain` — and an unnamed one is refused
  (`SAMPLE_SYMPTOM_UNKNOWN`) rather than passing as an unchecked declaration;
- where a symptom is mechanically decidable — only `unnamed-referent` is — the
  violating text must actually carry it (`SAMPLE_SYMPTOM_ABSENT`) and the
  rewrite must not (`SAMPLE_SYMPTOM_LEAKED`);
- every figure and identifier the violating text states — a number, a code
  span, a `snake_case` token, a token with an inner capital — is still present
  in the rewrite (`SAMPLE_TERM_DROPPED`), because a rewrite that reads more
  clearly by dropping a measurement is a different, weaker claim; a digit-group
  space is normalised first, so `12 000` and `12000` are one figure, and a
  figure is matched whole, so a dropped `3` is not found inside `13` or `3,5`;
- the rewrite passes the word-choice gate (§3a) for its language
  (`SAMPLE_WORD_CHOICE_VIOLATION`), so a "clear alternative" cannot smuggle in
  a calque;
- the two sides are not the same text (`SAMPLE_TEXTS_IDENTICAL`);
- per case, the pairs cover more than one language
  (`SAMPLE_LANGUAGE_COVERAGE`) and at least one pair is held out
  (`SAMPLE_HELD_OUT_MISSING`), so an invariant cannot rest entirely on the
  paragraph it was extracted from or on one language's grammar.

A core with no pair at all is refused (`SAMPLES_MISSING`) rather than reported
clean, and a malformed pair is refused by the shared case schema, so the case
validator and this gate cannot disagree about the shape.

Stated bounds. The gate measures pair integrity, not prose quality: a pair whose
every check passes still says nothing about whether either text reads well, and
a text that fails no check may be unreadable. Only one of the four symptoms is
decided from the text; the other three are declarations for a reader or a model
judge, and the gate deliberately does not infer them. The
`SAMPLE_SYMPTOM_LEAKED` rule is a property of a labelled control, not a rule for
prose: published text may legitimately use the placeholder construction, which
is exactly why the check is confined to pairs. Term preservation is one-way and
shape-based — it catches a dropped figure or identifier, not a figure that was
kept and misstated, and a term written only as an ordinary word (`три запроса`)
is invisible to it; an identifier, unlike a figure, is matched as a substring,
so `created_at` surviving inside `created_at_index` counts as kept. Whether a
kept figure is attributed to the right step, or whether the arithmetic between
two kept figures holds, is a reviewer's judgement and not a check here. The
held-out flag is a claim by whoever wrote the pair; the
gate can check that the flag is set on at least one pair, not that the subject is
genuinely unrelated.

## 4. Extraction: from research to `CORE.md`

A core is extracted, not authored from a blank page:

1. **Research** the target writer and target text kind first
   (`docs/research/`) — what that kind of writer actually does, grounded in
   real examples, not general writing advice.
2. **Draft candidate invariants** from that research: statements of what the
   writer preserves, cuts, orders, and stops at.
3. **Apply the extraction criterion** to every candidate (see below) and drop
   anything that fails it.
4. **Write the survivors into `CORE.md`** in plain language, with no eval
   metadata, per §2.
5. **Build the eval plane afterward**: assign each surviving invariant a
   readable key and a stable contract ID in `taxonomy.json`, and write cases
   that exercise it.

### The extraction criterion

**A candidate invariant qualifies for `CORE.md` only if it changes the
produced text.**

Concretely: there must exist at least one realistic input where a rewrite
that follows the invariant and a rewrite that violates it are observably
different — different structure, different content kept or cut, different
ordering, different claims made — not just different in tone-of-voice
description. If two writers can disagree about whether a text "follows" the
candidate rule while producing byte-for-byte (or paraphrase-for-paraphrase)
identical output either way, the rule does not change anything and does not
belong in `CORE.md`.

This excludes:

- Generic quality advice ("be clear", "be concise") that does not commit to
  any specific decision about content.
- Meta-commentary about writing that a writer would never apply as a
  decision procedure.
- Anything already guaranteed by the base model's instruction-following, such
  that stating it changes nothing.

It does not exclude invariants that are hard to check mechanically. Some
text-changing invariants are still judged qualitatively (by a model judge or
a human). Mechanical checkability is a concern for the eval plane's case
design, not a gate on what enters `CORE.md`.

## 5. Comparing rewrites against originals

A core's claim is comparative: text produced with the core is not worse than,
or is better than, the same writer's actual output, under a stated protocol.
That claim needs evidence, and the evidence needs the following in place
before any rewrite is produced:

- **Pinned originals as fixtures.** The corpus being rewritten is checked
  into `fixtures/<corpus>/` as an exact, offline-verifiable snapshot: a
  manifest recording source, pinned commit, and a SHA-256 per file, verified
  by `semcore verify-fixtures` before use. A protocol run against a moving
  source (an unpinned repo, a live scrape) is not reproducible and is not
  evidence.
- **A stated, executable evaluation contract.** The bare-profile strong-model
  A/B evaluation procedure is documented in [`docs/eval.md`](eval.md) and
  executed via `semcore eval` (`internal/eval`) with explicit `--live` opt-in.
- **Named models**, including version/snapshot identifiers, for every
  rewriter and every judge used. A claim that does not name the exact model
  it used does not transfer to a different model.
- **Repetitions.** A single rewrite per text is one sample of a stochastic
  process; the protocol states how many repetitions are run per text per
  model, so variance can be distinguished from a real effect.
- **Controls.** At minimum: the original text itself, and a core-off rewrite
  (same model, same instructions, without the core) — so that any observed
  difference can be attributed to the core rather than to rewriting in
  general.
- **Blinding**, where judges (model or human) do not know which text is the
  original, the core-off rewrite, or the core-on rewrite while judging.
- **Explicit definitions of "not worse" and "better".** These are stated in
  terms of the core's own invariants and the protocol's judging criteria
  before the run, not inferred afterward from whichever outputs looked good.
  "Not worse" means no regression a blinded judge would flag against the
  stated criteria; "better" means a positive, criteria-linked win, not a
  vaguer overall impression.
- **Reported limitations.** Sample size, corpus size and language coverage,
  judge identity and possible bias, and any known gap between the protocol
  and a fully controlled experiment are reported alongside the result, not
  omitted because the result looks favorable.

Live model calls (rewriting and/or judging) are never run implicitly; a
protocol that requires them states that requirement explicitly and the run
is opted into deliberately, not triggered as a side effect of another task.

The output of a comparison run is a report under `cores/<core>/reports/`
(or the fixture-scoped location the protocol names) that carries the raw
judgments, not just a summary verdict, so the claim can be checked
independently of the prose describing it.

## 6. Fixed layout

### `cores/<core>/`

```
cores/<core>/CORE.md          runtime plane: plain-language behavioral invariants, no IDs, no eval metadata
cores/<core>/taxonomy.json    eval plane: stable contract IDs + readable keys + short descriptions
cores/<core>/cases/           eval plane: labelled cases, readable keys only, no contract IDs; optional contrastive text pairs
cores/<core>/word-choice.json eval plane: per-language canonical foreign terms and proper names admitted by the word-choice gate
cores/<core>/reports/         eval plane: resolver coverage reports and comparison reports
```

### Top level

```
go.mod                         Go 1.25 stdlib-only module (zero third-party deps)
cmd/semcore/                   unified Go CLI (gates, resolver, runtime loader, bare-profile A/B eval)
internal/                      fail-closed gate packages, fixture verifier, runtime loader, eval harness, and tests
docs/research/                 writing best-practice research per target text kind
docs/method.md                 how to extract, test and compare a core
docs/eval.md                   bare-profile strong-model A/B evaluation contract
fixtures/<corpus>/             pinned, offline-verifiable snapshot of originals + manifest.json
```

Further cores are added as additional `cores/<core>/` directories with the
same internal layout; nothing above is core-specific.
