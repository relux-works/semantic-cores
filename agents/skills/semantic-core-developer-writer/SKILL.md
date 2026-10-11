---
name: semantic-core-developer-writer
description: >
  Apply the developer-writer semantic core when writing, editing, or reviewing
  technical articles, engineering write-ups, developer documentation, and
  implementation explanations, or when explicitly evaluating, comparing, or
  repairing whole texts against that core. English triggers: developer writing,
  technical article, engineering write-up, developer documentation, semantic
  evaluation, repair testing. Russian triggers: техническая статья,
  инженерный текст, документация для разработчиков, написать техническую
  статью, отредактировать инженерный текст, evaluation, проверка ремонта.
---

# Developer-writer semantic core

Use this skill for technical writing that explains an implementation, decision,
or engineering lesson.

Default loading:

- Read `cores/developer-writer/CORE.md` before drafting or revising.
- Apply the core's invariants while preserving the user's technical facts,
  requested format, and intended audience.
- Keep the default context limited to that selected runtime core. Read other
  role guidance only when the user explicitly requests it.
- Do not load evaluation material or another core unless the user explicitly
  asks for evaluation, comparison, or repair testing.

Evaluation routing (explicit opt-in):

- For whole-text evaluation or repair testing, read
  [`references/evaluation-protocol.md`](references/evaluation-protocol.md) as
  evaluator guidance. It is not runtime context and must never be appended to
  the editor's prompt.
- Keep `CORE.md` on the runtime plane. Load `taxonomy.json`, `cases/`, and
  `reports/` only through the evaluation path; the normal runtime loader must
  continue to read only the selected `CORE.md` unless a caller explicitly opts
  into evaluation.
- The proposed repair gate requires `N >= 1`, `M >= 2`, and semantically
  distinct defect manifestations within each category; reject duplicate
  manifest entries before the editor run.
- Each qualifying synthesis is one coherent document containing all `N*M`
  traps, and the editor is called once with that complete document. Per-trap
  fragments, independent editor calls, and aggregated outputs are non-
  qualifying pilot evidence.
- Treat the reference as a frozen protocol. Report live evaluation results only
  from the fail-closed evaluator artifacts, and do not expose taxonomy IDs,
  identifier maps, private manifests, anchors, or expected judgments to the
  editing agent.
- Build judge contexts through the production `build-judge-prompt` entry point.
  Bind every source quote to its own ledger item and every output quote to the
  same complete editor output; missing or malformed quote evidence is
  unresolved, never a guessed pass.
- If judge transport requires bounded slices, use `build-judge-prompt
  --slice-kind` and merge only through the production `merge-judge-slices`
  entry point. Every slice must retain the complete source and output, use a
  disjoint exact ledger, and preserve raw responses; slicing is a disclosed
  transport deviation, not permission to judge fragments or infer evidence.
  Use the supported `codex exec --output-schema` path through
  `tools/run_judge_slices.py`; run one endpoint-green pilot for each schema
  shape before fan-out. Document controls and document-item slices must be
  merged by their exact anchor/content ID map, and instance schemas must
  declare the selected instance keys exactly.
  Prefer one private instance ledger per slice when atomic fact inventories
  make a broader response unstable. The launcher accepts an explicit repeated
  `--instance-suffix` plan and refuses missing, extra, or misnamed prompts.
- Counterpart preservation uses the same bounded transport discipline. Build
  source-only inventory batches with repeated `--fact-id` arguments, keeping
  the complete source and complete editor output in every prompt. Merge only
  through `merge-counterpart-audits` with a declared, non-overlapping batch
  map; it must validate the exact union of source-fact IDs and then rerun the
  full counterpart gate. A missing, duplicated, malformed, or contradictory
  fact is failed evidence, never a reason to infer preservation. Use the
  supported strict counterpart schema and preserve all-null output facts only
  for an explicitly lost or unresolved absent counterpart; never fill them in.
- A valid-JSON object/array mismatch may be represented separately through
  `derive-lossless-judgment-shape` only after exact key and embedded-ID checks;
  retain the raw response and provenance, and never use this path to repair
  semantic evidence.

When the request is underspecified, ask one bounded question before expanding
the scope. End with the concrete consequence, decision, warning, or next step
that the text supports.
