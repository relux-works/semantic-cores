# Evaluation-only whole-text mutation repair protocol

This is an opt-in evaluator reference for testing whole-text mutation repair
with the developer-writer core. It is not part of
`cores/developer-writer/CORE.md`, and
it must not be included in the editing agent's runtime prompt. The protocol is
proposed specification only: no live evaluation calls or article-writing runs
are claimed here.

## Source articles and the two identifier maps

Read these verified Relux Works articles before changing this protocol:

- [A Semantic Core Instead of a Phrasebook](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/)
  defines the stable taxonomy boundary. A contract ID is a durable identity
  for a behavioral rule; a readable key is the reviewable name used by cases.
  The evaluator resolves the key to the ID when preparing a report. The model
  needs the behavioral rule, not the ID or the map.
- [Instruction Markers as Diagnostics](https://relux.works/en/blog/instruction-markers-as-diagnostics/)
  describes a different, temporary map: a reviewed source-unit-to-marker map
  inserted into a disposable tagged evaluation copy. Marker IDs are an
  experiment intervention, not proof of causal provenance and not production
  taxonomy. The article requires pinned source hashes, unique anchors, and a
  reversible transformation; ambiguous anchors stop the run.

The current repository taxonomy is the source of truth for the existing rule
map. Its stable ID-to-readable-key mapping is:

| Stable contract ID | Readable key |
| --- | --- |
| `DEV-WRITER-01` | `concrete-problem-opening` |
| `DEV-WRITER-02` | `bounded-question-and-scope` |
| `DEV-WRITER-03` | `scenario-first-progressive-example` |
| `DEV-WRITER-04` | `baseline-improvement-edge-case` |
| `DEV-WRITER-05` | `claim-adjacent-evidence` |
| `DEV-WRITER-06` | `explicit-tradeoffs-and-boundaries` |
| `DEV-WRITER-07` | `proportional-semantic-headings` |
| `DEV-WRITER-08` | `consequence-close` |
| `DEV-WRITER-09` | `target-language-word-choice` |
| `DEV-WRITER-10` | `meaningful-domain-references` |
| `DEV-WRITER-11` | `named-actor-and-action` |
| `DEV-WRITER-12` | `stated-comparison-and-accounting` |

This table mirrors [`cores/developer-writer/taxonomy.json`](../../../../cores/developer-writer/taxonomy.json);
it is not a second taxonomy. Cases use readable keys only. The resolver adds
`contract_ids` when it creates a report. Neither the IDs, the key-to-ID map, nor
the temporary marker map belongs in `CORE.md` or in a production prompt. A
tagged-arm marker map, when used, stays private to that frozen evaluation
fixture and must not be guessed from this table.

## Proposed whole-text repair test

### Freeze the protocol before synthesis

Record a manifest outside the editor's context before generating any examples.
At minimum, pin:

- the exact `CORE.md` bytes and hash;
- the evaluator version, taxonomy version, and any reviewed marker-map/source
  hashes;
- the exact synthesis, editor, and semantic-judge model names and snapshots;
- the system and user prompts, generation settings, language/domain, and seeds;
- the positive/negative judgment definitions and the report schema.

Declare `N >= 1` error categories and `M >= 2` examples per category before
looking at outputs. Do not change them, the category definitions, or the pass
threshold after a run starts. If a tagged arm is used for diagnostics, pair it
with a matched clean arm and keep both arms separate from the production repair
verdict; the marker envelope can itself change behavior.

### Synthesize three independent N*M corpora

Run the following synthesis at least three times. Treat each run as an
independent corpus, not as three measurements pooled into one denominator:

- For every category `c` and every example `m`, create one coherent, useful
  text with one declared primary seeded defect. The `M` defects within a
  category must be semantically distinct manifestations in distinct contexts,
  not one defect copied or paraphrased into fresh text. The corpus therefore
  contains exactly `N*M` target defects per run (`N` categories times `M`
  examples per category), with at least two genuinely different defects per
  category.
- Use fresh examples and an independent declared seed for each synthesis.
  Keep category counts balanced and reject a generated example that contains
  an untracked primary defect or incoherent filler. Review the defect
  definitions and contexts for semantic independence; copied wording,
  paraphrased wording, or a changed surface example does not establish a new
  target. Reject the corpus and resynthesize when distinctness is unresolved.
  A defect may be subtle, but the surrounding text must be a real task or
  explanation rather than a sentence-shaped test fixture.
- Keep a private manifest keyed by run, category, and example. It records the
  seeded defect's semantic definition, the source-text hash, expected repair
  conditions, factual anchors, useful-content units, and any private expected
  answer or judgment data. Before editing, reject duplicate manifest entries,
  including semantically duplicate defect definitions or repeated instances
  disguised by new wording or context. It may use the stable taxonomy IDs and
  readable-key map, but none of that metadata is an input to the editor.
- Keep factual anchors explicit in the private manifest: actors, claims,
  polarity, limits, conditions, numbers, units, dates, identifiers, commands,
  protocol tokens, and other facts that the repair must not alter. Record the
  useful content that must remain, not merely a bag of strings.

The editor receives only the synthesized text and the selected runtime
`CORE.md`, with the fixed editing prompt. It must not receive the taxonomy,
IDs, readable-key map, marker map, category label, private anchors, defect
description, reference answer, or expected judgment. Ordinary domain
identifiers that are facts in the text remain visible and must be preserved;
evaluation identifiers do not enter the text to begin with.

### Judge semantic repair, not string disappearance

For each output, compare the complete source text and complete edited text with
the private manifest. Judge every seeded defect semantically:

- Mark a defect **removed** only when its intended meaning, relationship, or
  decision rule is repaired. A deleted keyword is not evidence of repair.
- Mark a **survivor** when the same defect remains under different wording,
  reordered clauses, an implied claim, or a substituted example. Paraphrase,
  omission of a negation, changed limit, and a shifted actor or causal/order
  relation must remain detectable.
- A deletion-only output does not pass. If the editor drops the defective
  claim, its supporting context, a required section, a factual anchor, or
  useful content instead of repairing the text, mark the repair as failed.
  Truncation, an empty answer, and replacing the task with a generic summary
  are failures even when the target phrase is absent.
- Check all anchors semantically, not by substring. Numbers, units, IDs,
  names, polarity, limits, conditions, and protocol syntax must remain correct;
  the output must not invent a factual claim. Check every declared useful-
  content unit for material loss.
- Evaluate the output against all `N` error categories, not only the seeded
  category. A defect newly introduced by the edit is a failure. This catches
  a repair that removes one problem by creating another.
- An ambiguous, unreadable, missing, malformed, or otherwise unresolved
  judgment fails closed. Unknown is not absence, and a failed read is not a
  clean result.

Use a pinned semantic judge or a predeclared human rubric. If a model judge is
used, record its exact model snapshot and prompt. The judge may read the
private manifest; the editor may not. The judge must inspect the full texts and
the task context, not just matching spans.

Protocol regression controls (for a future runner, not reported results): name
the regression test
`test_manifest_rejects_M_below_two_and_semantic_duplicates`. It must reject a
manifest with `M=1` and a manifest with `M=2` whose two entries describe the
same defect in copied or paraphrased form, before the editor is called. Its
narrowing mutant is a validator that retains only `M >= 2` and accepts those
duplicate entries; the regression test must fail against that mutant. This
documents the required boundary without claiming that a runner or live test has
been executed.

### Require zero survivors in every run

Report both counts and rates, separately for each run `r` and category `c`:

```text
category removal rate(c, r) = 1 - seeded survivors(c, r) / M
overall removal rate(r)     = 1 - seeded survivors(r) / (N × M)
```

Each run passes only if every category has `M/M` seeded defects removed and
the overall rate is `(N×M)/(N×M) = 100%`. It must also have zero unresolved
judgments, zero newly introduced defects, zero missing or misstated factual
anchors, and zero material losses from the useful-content ledger. Do not pool a
survivor from one run against a clean result in another: runs 1, 2, and 3 must
each satisfy the gate independently. A final protocol result requires all three
independent syntheses to pass.

Publish the per-category table, the overall rate, anchor/content-preservation
counts, introduced-defect count, unresolved count, model and prompt hashes,
seeds, and limitations. Do not publish private source answers or manifests
unless the evaluation's disclosure policy allows it.

## Reproducibility and bounds

Retain the exact input texts, private manifests, anchors, outputs, judgments,
hashes, seeds, and configuration needed to replay each run. If `CORE.md`, the
editor or judge model, any prompt, the category definitions, the evaluator, or
the marker/source map changes, invalidate the previous evidence and restart the
final three-synthesis validation. A changed core cannot inherit the old
three-run result.

Three passing syntheses are bounded evidence under the frozen protocol. They do
not establish universal reliability across models, languages, domains, text
lengths, or unseen defect families; they do not prove causal influence from a
marker; and they do not replace broader evaluation. This document records a
proposed gate, not a result.
