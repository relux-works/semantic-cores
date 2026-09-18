---
name: semantic-core-developer-writer
description: >
  Apply the developer-writer semantic core when writing, editing, or reviewing
  technical articles, engineering write-ups, developer documentation, and
  implementation explanations. English triggers: developer writing, technical
  article, engineering write-up, developer documentation. Russian triggers:
  техническая статья, инженерный текст, документация для разработчиков,
  написать техническую статью, отредактировать инженерный текст.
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
  asks for evaluation or comparison.

When the request is underspecified, ask one bounded question before expanding
the scope. End with the concrete consequence, decision, warning, or next step
that the text supports.
