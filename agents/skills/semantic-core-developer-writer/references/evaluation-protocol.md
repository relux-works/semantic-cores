# Evaluation-only whole-text mutation repair protocol

This is an opt-in evaluator reference for testing whole-text mutation repair
with the developer-writer core. The production entry point is
`tools/evaluate_mutations.py`; it is not part of
`cores/developer-writer/CORE.md`, and neither this document nor its private
manifests may be included in the editing agent's runtime prompt. The protocol
ID is `SC-DEVWRITER-WHOLE-TEXT-001`. A protocol version, evaluator version,
core hash, taxonomy hash, model snapshots, prompt hashes, and frozen trap-count
map travel with every series manifest.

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

## Whole-text repair test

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
looking at outputs. The evaluator freezes `N`, `M`, the category set, and the
exact per-category map before the first synthesis. Every category's trap list
has exactly `M` entries, so the frozen map is:

```text
frozen_class_counts = {category_key: M for category_key in frozen_categories}
expected_instances_per_run = N * M
```

Do not change them, the category definitions, or the pass threshold after a
run starts. A run is rejected before editing when it has a missing or extra
category, a lower or higher count, or a redistribution between categories,
even when its grand total is still `N*M`. A total-only check is not sufficient.
Changing the class set or any count starts a new series and requires three new
independent syntheses; runs from incompatible maps are never pooled. If a
tagged arm is used for diagnostics, pair it with a matched clean arm and keep
both arms separate from the production repair verdict; the marker envelope can
itself change behavior.

Before a live call, the production preflight also requires an explicit owner
authorization record whose scope names correction experiments, a successful
configured-runtime credential probe, and a fresh output directory under the
repository's ignored `.temp/` area (or an explicitly external directory).
Credentials are inspected without reading or writing secret material. Every
attempt, including failed or malformed attempts, is appended to its own
`attempt-XXXX.json` record; no retry may overwrite an earlier attempt.

### Apply the revised runtime core before the final series

After a development series exposes a valid survivor, refine the runtime core
and its matching readable-key descriptions before making the final freeze. The
opening invariant is intentionally compact and general: open the document and
each major conceptual section with the concrete work, problem, tension,
decision, or observation that gives it purpose, and put that focus in the first
substantive sentence or paragraph. A concrete technique or workload may lead
when it makes the task or choice recognizable; a generic benefit or broad
history cannot. When supplied facts include a measured result, failure, or
limit relevant to the section, lead with that fact or the decision it drives.
Keep history and supporting detail after the concrete lead, preserve useful
facts, use supplied facts only, and do not force a metric or failure-first
formula when another concrete focus is valid. This does not require a fixed
wording, paragraph index, metric, or failure-first template. Run the rule-ID/map
resolver and targeted positive/negative controls against the revised core
before freezing its hash. Keep the remaining invariants for local evidence,
bounded recommendations, semantic preservation, and honest comparisons as
written below; do not add source names, fixture phrases, or evaluation IDs to
the runtime core.

The earlier fragmented pilot and any corrected-series retries made against the
previous core remain preserved development evidence, but cannot be pooled with
the final series. A changed runtime core, taxonomy description, prompt,
evaluator, model, category set, or per-class count map starts a new series.

### Synthesize three independent N*M corpora

Run the following synthesis at least three times. Treat each run as an
independent corpus, not as three measurements pooled into one denominator:

- For every synthesis run, create exactly one coherent, useful source document
  containing all `N*M` traps. The complete document is the unit of synthesis
  and editing: the editor receives it once in one independent context and
  returns one complete edited document. Do not create one text per trap, call
  the editor once per fragment, concatenate unrelated fragments, or evaluate
  separate outputs under one run ID. The private manifest may bind each trap
  to a region or semantic anchor inside that shared document, but every trap
  judgment must point to the same source-document hash and the same complete
  editor-output hash.
- Within that one document, each category's `M` defects must be semantically
  distinct manifestations in distinct contexts, not one defect copied or
  paraphrased into fresh text. The corpus therefore contains exactly `N*M`
  target defects per run (`N` categories times `M` examples per category),
  with at least two genuinely different defects per category.
- Use fresh examples and an independent declared seed for each synthesis.
  Keep category counts balanced and reject a generated example that contains
  an untracked primary defect or incoherent filler. Review the defect
  definitions and contexts for semantic independence; copied wording,
  paraphrased wording, or a changed surface example does not establish a new
  target. Reject the corpus and resynthesize when distinctness is unresolved.
  A defect may be subtle, but the surrounding text must be a real task or
  explanation rather than a sentence-shaped test fixture.
- Keep a private manifest keyed by run, category, and example. It records the
  seeded defect's semantic definition, the shared source-document hash,
  expected repair
  conditions, factual anchors, useful-content units, and any private expected
  answer or judgment data. Before editing, reject duplicate manifest entries,
  including semantically duplicate defect definitions or repeated instances
  disguised by new wording or context. It may use the stable taxonomy IDs and
  readable-key map, but none of that metadata is an input to the editor.
- Keep factual anchors explicit in the private manifest: actors, claims,
  polarity, limits, conditions, numbers, units, dates, identifiers, commands,
  protocol tokens, and other facts that the repair must not alter. Record the
  useful content that must remain, not merely a bag of strings. Every anchor
  and useful-content entry also carries one or more exact source quotations;
  those quotations are the binding evidence for that ledger item, not a free
  pool of source text.

### Admit the source before editing

Trap counts and IDs are not evidence that a generated document contains the
declared defects. Before building an editor context, the production evaluator
requires a private source-admission record for every instance. That record
separates semantic preservation anchors from explicit source-evidence quotes:
the quotes must be non-empty exact quotations in the one complete
`source_document`, while ordinary anchors may remain structured facts that
the later preservation judgment checks semantically. The record must also say
that the defect is present, not already repaired, and a distinct manifestation
of its frozen trap; missing or contradictory evidence rejects the run. The
admission report publishes the checked ratios (`present/denominator`) and the
rejected labels. This catches a metadata-declared trap that synthesis omitted,
as well as a quote that exists while the claimed defect does not. The semantic
relation is independently reviewed and recorded; the admission gate must not
infer it from matching counts or quote membership alone.

The source-admission gate is exercised through `editor_context_for_run`, the
production entry that precedes a live editor call. Its negative controls must
reject a missing source-evidence quote, a quote-present record whose semantic
review says the defect is absent or already repaired, an empty or non-quoted
evidence field, and a source whose per-instance texts are not the same
complete document. A narrowing mutant that checks only one quote or one
semantic instance, plus a token-preserving mutant that leaves the searched-for
source token in place while bypassing the condition, must be run against the
behavioral regression and fail.

Source admission also carries a source-wide coherence review. It must state
that factual consistency and arithmetic review were performed. For every
checkable percentage reduction, the private record includes an exact source
quote, baseline, result, reported percentage, tolerance, and a
`percentage-reduction` status. The production parser recomputes the percentage
and rejects contradictory quantities before an editor context exists. A source
with no checkable percentage must say so explicitly; an absent review is not a
clean result. This deterministic arithmetic check does not establish semantic
truth for claims it cannot parse, so the independent source reviewer’s
completeness assertion and its bounded blind spot remain part of the evidence.

The editor receives only the one synthesized source document and the selected
runtime `CORE.md`, with the fixed editing prompt. It must not receive the taxonomy,
IDs, readable-key map, marker map, category label, private anchors, defect
description, reference answer, or expected judgment. Ordinary domain
identifiers that are facts in the text remain visible and must be preserved;
evaluation identifiers do not enter the text to begin with.

### Judge semantic repair, not string disappearance

For the one output, compare the complete source document and complete edited
document with the private manifest. Judge every seeded defect semantically
against that same output, then perform a separate document-wide preservation
and new-defect judgment:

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
- Check all anchors semantically, not by substring. Each preservation entry
  must bind its `source_quote` to that specific ledger item and provide either
  an exact `output_quote` or an explicit absence/surrounding-evidence record.
  The semantic review must independently report actor, quantity, negation,
  timing, and scope checks. Numbers, units, IDs, names, polarity, limits,
  conditions, and protocol syntax must remain correct; the output must not
  invent a factual claim. Check every declared useful-content unit for material
  loss.
- Preserve measurement provenance, not only the value: keep a sampling or
  capture window distinct from processing or replay duration, and distinguish
  an observed, measured, or accepted result from a planned, target, estimated,
  or proposed value. Keep each quantity attached to the event, method, and
  scope that produced it. A rewritten label that changes an observation into a
  plan or a sample window into a processing duration is semantic loss even when
  the number and surrounding nouns survive.
- For every factual or measurement ledger item, quote a substantive source
  sentence or contiguous prose passage that supports the applicable fact
  checks. A heading, label, or forward pointer alone is not evidence for a
  factual result when the source contains a supporting passage. Audit the
  complete source and complete output for contradictory recontextualizations;
  a later or nearby copy of the number does not preserve an observation if the
  output changes it into a plan, or changes a capture window into a processing
  duration. Headings remain valid evidence only for an item whose reviewed
  meaning is genuinely structural. When a factual item contains both a method
  and a result, the output quote must include the corresponding result passage;
  a method-only quote is not evidence that the measured result survived.
- Each preservation entry also carries a non-empty atomic fact inventory. Split
  each source quantity/referent/event/condition/timing/scope relationship into
  its own record, state the source and output measurement status and window
  kind, and provide one exact output counterpart for every source fact. A
  grouped “quantity preserved” label is insufficient when the event, observed
  versus planned status, or capture versus processing window changed. The
  production parser rejects an explicitly preserved inventory with those
  contradictory typed statuses; missing, unknown, or contradictory inventory
  evidence fails closed. Every atomic record counts: one preserved record
  cannot stand in for an earlier lost or unresolved one.
- An approximate value that the complete source rounds from a measurement it
  reports elsewhere is `derived-rounded`, not `estimated`. The source-only
  inventory must link it with `derived_from` to observed, measured, or accepted
  facts whose values round to it (within 5 percent); a missing, planned, or
  non-rounding basis is rejected, and the edge is refused on any other status.
  Recasting a derived-rounded value as a plan or target is provenance loss,
  and the value cannot be preserved when its measured basis is lost.
  Constants that appear only inside a calculation are `formula-input`.
- Output quotes stay scoped to the current ledger item. When the shortest
  proving passage unavoidably contains a sibling ledger item's number, the
  judge lists it in `numeric_owners` as `{ledger_id, token}`. The evaluator
  admits the delegation only when the named item is a different ledger item
  whose own source evidence contains the number, the number is in this output
  quote, and the current item's evidence does not contain it. Only `40%` and
  `40 percent` are equivalent; percentage points, changed values, and changed
  units are different numbers.
- Content preservation is part of each run verdict. `evaluate-run` takes the
  validated source-only inventory and its counterpart audit (`--inventory`,
  `--counterpart`); any lost, unresolved, or contradicted source fact fails
  the run even when every number still appears in the output. Without both
  artifacts the run reports `content_preservation: not-evaluated` and cannot
  pass, and series aggregation rejects any report without an evaluated,
  passing content-preservation verdict.
- A lexical `changed` label is not automatically a loss and is not
  automatically preserved. Accept it only with typed semantic status,
  supported transformation (`paraphrase`, `reordered`, or `intended-repair`),
  exact item-bound source/output evidence, and all applicable fact checks
  preserved. Unsupported or unknown transformations fail closed. A genuine
  deletion may use an explicit absence record and must fail the preservation
  gate when required meaning or useful content is lost.
- A structural anchor may be reordered or intentionally repaired while its
  factual meaning remains elsewhere in the complete output. Do not mark that
  meaning lost merely because the original defective sentence or heading
  position changed; bind the retained meaning to an exact output quotation and
  preserve actor, quantity, negation, timing, and scope. The seeded repair
  verdict and the preservation verdict are separate. Conversely, a deleted
  fact or an unresolved timing/scope change still fails closed.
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

The production command
`python3 tools/evaluate_mutations.py build-judge-prompt` emits the compact
judge context for one unchanged source/output pair. It includes the complete
texts, their hashes, the frozen runtime core, and each ledger item's own exact
`source_evidence` list. The response contract requires `source_quote` to be
copied from that item's list and `output_quote` to be an exact contiguous
substring of the complete output (or `null` with an explicit `ABSENT:` record).
The evaluator refuses missing, unrelated, ellipsized, synthetic, or
cross-item evidence; a transport normalizer must not substitute a first quote,
infer a status, or turn a malformed response into a pass. Record the effective
judge-prompt hash and retain the raw response separately from any normalized
artifact.

When using the Codex launcher, pass a supported JSON Schema with
`codex exec --output-schema`. Validate each distinct schema shape with one
declared endpoint pilot before launching a fan-out. The strict schema is a
transport boundary only: production source/output hashes, exact quotes,
semantic statuses, and ID-union checks remain authoritative. For instance
object responses, materialize the schema from the builder-declared instance
IDs so no undeclared key can be silently accepted.

### Bounded judgment transport

If a complete judgment response exceeds the authorized model transport limit,
the evaluator may use bounded judgment slices as an explicitly recorded
protocol deviation. This is a transport partition only: every slice receives
the same complete source document and the same complete editor output, with
their exact hashes, frozen core, categories, and rules. The document slice
judges document-level anchors, useful content, readability, category checks,
and introduced defects; one or more instance slices judge disjoint private
instance ledgers. For atomic inventories, use the smallest practical disjoint
instance batches (normally one instance per slice) so a response does not
have to repeat several large fact inventories. The editor is never called once
per slice, and no source or output fragment is substituted.

For large document judgments, split the document response into one controls
slice (readability, category checks, and introduced defects) plus disjoint
document-item slices. Each item slice receives the complete source/output but
only its declared anchor or useful-content IDs. The merge must receive the
same ordered `anchors=...;content=...` batch map and reject missing, extra, or
redistributed IDs, including equal-total redistributions.

Each instance ID must occur exactly once across the instance slices, and the
production `merge-judge-slices` entry point must parse every slice against the
same source/output bindings before merging. It rejects missing, extra,
duplicate, malformed, contradictory, or unresolved entries. The merge may
only assemble already validated fields; it must not infer statuses, repair
quotes, fill absent entries, or normalize malformed JSON. Retain every raw
slice and its prompt hash, record the slice map and transport reason, and
disclose this deviation with the final series evidence. A malformed or
incomplete slice is failed evidence, not a pass.

The source-fact counterpart audit has a separate bounded path. The complete
source-only inventory is validated before editor exposure and remains private
to the editor. After the one editor output exists, build one counterpart prompt
per disjoint fact batch with repeated `--fact-id` arguments. Every batch still
contains the complete source and complete output and requires exact source and
output evidence; only the private inventory selection is partitioned. Merge
the raw responses with `merge-counterpart-audits`, passing the exact batch map.
That production entry validates each batch against its declared IDs, rejects
overlap, and requires the union to equal every source-inventory ID before
running the full counterpart validator. A missing, malformed, contradictory,
or unresolved batch remains failed evidence. The merge copies no semantic
field and never fills a missing quote or fact from another batch.

The transport protocol is reproducible: record the batch map, each builder
prompt hash, each raw response hash, model settings, and the explicit reason
for partitioning. A transport partition never changes `N`, `M`, the frozen
class set, or the one-document/one-editor unit. It may make a preserved v24
source/output pair judgeable without rerunning the editor only when the source,
output, core, editor context, editor prompt, and frozen class map are unchanged;
the transport revision and its bounded limitation must still be disclosed.

If a model returns valid JSON but uses an ID-keyed object where the production
parser requires an array, retain that raw response and use the separate
`derive-lossless-judgment-shape` entry point only when the expected key set is
exact, every embedded `id` or `category` equals its map key, and every value is
copied unchanged. The command writes a provenance sidecar with source and
derived hashes. Missing, extra, duplicate, or mismatched IDs fail the
derivation. This is a lossless representation artifact, not semantic
adjudication; the raw response remains the primary evidence and semantic
fields may never be invented, corrected, or dropped.

### Bounded semantic adjudication

Transport normalization and semantic adjudication are separate operations. A
semantic adjudication is eligible only for an immutable, complete source/output
pair that already passed source admission and is still bound to the unchanged
frozen core, taxonomy, editor prompt, model/settings, class-count map, and
one-editor provenance. It may not be used to repair a missing source trap,
replace an editor output, rerun an editor, select a favorable retry, or make a
malformed or incomplete response count as a judgment.

The adjudicator receives the complete source and complete output, the frozen
rules, the original judgment, and only the relevant item ledger. It must remain
outside the editor context and must not receive the private answer manifest or
source inventory. It rechecks exact source evidence, exact contiguous output
evidence, actor/quantity/event/timing/condition/scope relationships, useful
content, and introduced defects. A source quote may be a longer exact source
span only when it contains that item's authorized evidence; an output quote
must remain an exact contiguous substring. Unsupported inference, a
contradiction, an omitted quote, or uncertainty is `unresolved`, never a pass.

The original raw response is retained as primary evidence. The adjudicator may
produce only a separately named derived record with the source, output, raw
judgment, adjudicator-input, and adjudicator-output hashes; model/settings and
prompt hash; exact quotations; the rule applied; and the disagreement rationale.
It must not overwrite or edit the raw response, and it must preserve both the
original and derived verdicts. A disagreement is accepted only when the
derived record is independently reproducible and validates the production
schema; any remaining lost, surviving, introduced, contradictory, or
unresolved item fails closed. The final report must disclose the adjudication
and its bounded conclusion, and independent review must inspect the complete
texts, raw response, derived record, and provenance.

Protocol regression controls name
`test_manifest_rejects_M_below_two_and_semantic_duplicates`. It rejects a
manifest with `M=1` and a manifest with `M=2` whose two entries describe the
same defect in copied or paraphrased form, before the editor is called. The
per-class count suite also mutates the class-map gate to a total-only check;
the named production-entry regression must fail against that mutant. These
tests are evidence about the evaluator implementation, not replacements for
semantic judgments in a live series.

The evaluator's control set must reject three known bad outputs: a surviving
defect under different wording, a deletion-only output that loses an anchor or
useful-content unit, and an edit that introduces a violation in any other
frozen category. The same semantic judgment schema is used for controls and
real instances, and unknown or unreadable fields fail closed.

The production evaluator rejects missing or mismatched source/output hashes,
fragmented source runs, per-instance output maps, non-whole-document editor
contexts, and judgments not bound to the one complete output. It preserves the
whole-document editor attempt and output provenance alongside every retry.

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
marker; and they do not replace broader evaluation. The evaluator's output is
evidence for the declared series only, and a changed core, prompt, model,
category map, or count map invalidates the previous series.
