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

### Runtime plane — `cores/<core>/CORE.md`

- What the model actually reads when producing text.
- Plain language only: the invariants as a writer would explain them to
  another writer.
- The runtime artifact has an optional title followed by consecutively numbered
  invariant paragraphs; each paragraph must contain exactly one marker at its
  start. Unnumbered rule paragraphs and multiple markers in one paragraph are
  invalid because they cannot be assigned coverage safely.
- No contract IDs, no taxonomy references, no coverage data, no eval
  metadata of any kind. If a string in `CORE.md` matches the contract ID
  pattern (defined once in the shared eval tooling and reused everywhere an ID
  needs recognizing), that is a defect in the runtime plane, not a feature.
- Nothing here is meaningful to a test harness. It is meaningful only to a
  model or a human writer.

### Eval plane — `cores/<core>/taxonomy.json`, `cores/<core>/cases/`, `cores/<core>/reports/`

- `taxonomy.json` gives every invariant a **stable contract ID** (the
  identity that survives edits and renames) and a **readable key** (the
  human-facing name used everywhere outside the taxonomy itself), plus a
  short description.
- `cases/` holds labelled examples — inputs and expected judgments — that
  reference invariants **by readable key only**. A case's `label` is either
  `positive` or `negative`; every invariant needs both controls. A case file
  never contains a contract ID.
- `reports/` holds resolver coverage output (which contracts have cases,
  which do not) and comparison reports produced against pinned fixtures.
- None of this plane reaches the model. It exists to let a test harness
  check that the core's invariants are actually exercised and that rewrites
  produced with the core hold up against originals.

The boundary is intentional and load-bearing: it lets the taxonomy be
restructured, renamed, and extended without ever touching what the model
sees, and it lets `CORE.md` be edited by a writer with no knowledge of IDs
without silently breaking eval.

## 3. Joining cases to taxonomy: the resolver, fail-closed

Cases carry readable keys, not IDs, so something has to join the two at
report time. That something is the resolver (`tools/resolver.py`): it loads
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
  by `tools/verify_fixtures.py` before use. A protocol run against a moving
  source (an unpinned repo, a live scrape) is not reproducible and is not
  evidence.
- **A stated protocol document.** The comparison procedure — for a specific
  core against a specific fixture corpus — is written down before any
  rewrite is produced (for example `docs/protocol.md` for a given
  comparison effort), and reviewed before the run starts. "We'll decide the
  judging criteria after looking at the outputs" invalidates the comparison.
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
cores/<core>/cases/           eval plane: labelled cases, readable keys only, no contract IDs
cores/<core>/reports/         eval plane: resolver coverage reports and comparison reports
```

### Top level

```
docs/research/                 writing best-practice research per target text kind
docs/method.md                 how to extract, test and compare a core
fixtures/<corpus>/              pinned, offline-verifiable snapshot of originals + manifest.json
tools/                         resolver and fail-closed gates (stdlib only, no third-party deps)
tests/                         gate tests: a positive control and a known-violation negative control per gate
```

Further cores are added as additional `cores/<core>/` directories with the
same internal layout; nothing above is core-specific.
