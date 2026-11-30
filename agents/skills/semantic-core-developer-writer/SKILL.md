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

- Read `cores/developer-writer/CORE.md` before drafting or revising.
- Apply its behavioral invariants while preserving the author's technical facts,
  requested format, target language, and intended audience.
- Keep runtime context limited to that selected core; do not load sibling cores
  or evaluation artifacts during ordinary writing.
- When the request is underspecified, ask one bounded question before expanding
  scope, and end with the concrete consequence, decision, warning, or next step
  the text supports.
