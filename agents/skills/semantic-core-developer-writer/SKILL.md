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
- Treat the reference as a proposed protocol. Do not invent or report live
  evaluation results, and do not expose taxonomy IDs, identifier maps, private
  manifests, anchors, or expected judgments to the editing agent.

When the request is underspecified, ask one bounded question before expanding
the scope. End with the concrete consequence, decision, warning, or next step
that the text supports.
