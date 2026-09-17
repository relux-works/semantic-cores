# Reviewer verdict: TASK-260917-jfp1w5, CR revision 2

- **verdict:** `changes_requested`
- **repeat-of:** `CR-TASK-260917-jfp1w5-1#finding-6` (the revision-1 English/inference-defect finding)
- **route:** `analysis`
- **reviewer run:** `RUN-260917-3bf33d`
- **change request:** `CR-TASK-260917-jfp1w5-2`, revision `2`
- **base:** `dd28e4d6eef23b4761a915db806db5269262b719`
- **candidate:** `d5ebc7805764e0afdc557d8ab79ea5aa2a3eac90`

## Decision

Do not accept this revision. The three documents exist and satisfy the
shape-level sections and source-count checks, but the candidate still contains
a repeated textual defect and several claims that are not yet reliable enough
to serve as the invariant baseline for the three downstream Stories.

## Findings requiring rework

1. **A prior finding is still present.**
   `docs/research/marketing-articles.md:284` still says Fried's piece “ends
   by closes by returning”. This is the same class and the same defect called
   out as revision-1 finding 6. The next revision must include a named
   regression for this class (for example,
   `marketing_prose_is_grammatical`) and a narrowing mutant that excludes the
   marketing document; the regression must fail when the malformed phrase is
   restored in that document. This is a required rework check, not a request
   for a new research leaf or a separate harness.

2. **The Handley scannability claim is false as written.**
   `docs/research/marketing-articles.md:240-246` says scannability devices
   are structurally absent from personal-essay-register marketing writing,
   including Handley. The cited [Ann Handley article](https://annhandley.com/ai-slop/)
   contains an authored numbered question list and an authored bullet list.
   Narrow the invariant to the absence of a *heavy* section/list scaffold, or
   remove Handley from this negative example, and update the audit table,
   anti-pattern discussion, and decision text that depend on it.

3. **The blog header observation contradicts the corpus.**
   `docs/research/blog-posts.md:95-96` calls Clear the only post besides
   Graham's with internal headers. The same document says at line 47 that
   Graham has no section headers, and at line 136 records Manson's section
   headers. The [Clear piece](https://jamesclear.com/identity-based-habits),
   [Graham piece](https://paulgraham.com/greatwork.html), and [Manson
   piece](https://markmanson.net/question) should be reconciled in the
   observation and any dependent invariant/audit entry.

4. **Godin's length is internally inconsistent.**
   `docs/research/blog-posts.md:62` reports approximately 300 words, while
   lines 236 and 265 report approximately 380 words. Reconcile the count and
   revise the length/scaffolding comparisons that use it. If the count is an
   estimate, state the measurement basis consistently.

5. **Two marketing anti-patterns lack counterexamples.**
   The entries at `docs/research/marketing-articles.md:264-267` and
   `:286-289` name markers but do not provide a concrete `Counterexample:`
   (or an equivalently explicit counterexample) as required by the task.
   Add one for each, using a cited primary piece, and keep the distinction
   between the marker and the counterexample explicit.

6. **The artifact-level budget report is incomplete for revision 2.**
   The verification sections report only the initial 17m37s checkpoint
   (`blog-posts.md:376-389`, `long-form-articles.md:407-412`, and
   `marketing-articles.md:408-413`). The revision-2 producer log and board
   notes report an additional 14m34s rework window, approximately 32m11s
   combined observed worker time. The total remains under the 120-minute
   budget, but the documents must report the cumulative figure (or clearly
   label initial and rework time) so the acceptance record is auditable.

## Checks performed

- The candidate tree was reviewed against the exact CR base and candidate
  OIDs. `git diff --check` passed.
- The repository board validated successfully (`449/449` rows).
- The supplied structural validator passed with source counts 7/7/8,
  observations 7/7/8, invariants 7/8/6, required sections, and verdict
  markers.
- The validator was attacked with in-memory mutants. Replacing a real source
  URL with an invalid URL while preserving the URL token still passed, and
  removing an invariant's audit citations while preserving `Verdict:` still
  passed. Therefore that gate establishes document shape only; it does not
  establish URL validity, date accuracy, citation support, or semantic truth.
- Direct source checks independently exposed the Handley counterexample above.
  Source-access limitations disclosed by the producer (including ICN's 403)
  were not treated as evidence of absence. The Aeon source was available in
  the producer's bounded HTTPS capture.
- The three required outcome documents are attached to the task and their
  attached-resource hashes match the candidate documents. The language,
  artifact-count, source-count, technical-difference, limits, and overall
  budget requirements are otherwise substantially present.

The task should return to analysis for the six corrections above, then undergo
another reviewer cycle.
