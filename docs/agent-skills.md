# Project-local per-core skills

Each writing role has one project-local skill source and one runtime core:

| Role request | Skill source | Default runtime file |
| --- | --- | --- |
| Developer writing, technical articles, engineering write-ups, or developer documentation | `agents/skills/semantic-core-developer-writer/SKILL.md` | `cores/developer-writer/CORE.md` |

The role skill is deliberately small. Its default workflow selects the mapped
`CORE.md` and does not read sibling cores or evaluation files. `taxonomy.json`,
`cases/`, and `reports/` stay outside the default prompt.

## Setup and installation

From the project root, run:

```bash
python3 tools/core_skills.py install --project "$PWD"
```

If the project also uses the shared local agent runtime, use the normal
syncing setup path first and then run the project installer:

```bash
agents-infra setup local "$PWD"
python3 tools/core_skills.py install --project "$PWD"
```

The installer discovers every direct `cores/<name>/CORE.md` in sorted order
and requires a matching `agents/skills/semantic-core-<name>/SKILL.md`. It
creates relative symlinks in both `.claude/skills/` and `.codex/skills/`, so
the skill body has one source of truth and a rerun produces no duplicate
copies. Existing non-managed files are never overwritten; a collision fails
closed.

The generated `.claude/` and `.codex/` surfaces are local runtime state. The
tracked source is under `agents/skills/`, and adding a future core only
requires its own core directory and matching skill directory; an existing
skill body does not need to change.

## Curator declaration

`Skillfile.json` declares the same skills for Curator: a `path` source over
`agents/` and a collection of every directory under `agents/skills/`, so a new
core's skill is picked up without editing the declaration. Each skill package
carries an `agent-skill.json` manifest; the role skills run no scripts and
reach no network, so their capabilities are empty.

## Project instructions

The project instruction source is `agents/instructions/PROJECT.md`, which is
versioned. The root `AGENTS.md` (Codex) and `CLAUDE.md` (Claude) are versioned
relative links to it, so every checkout, including task-board Story worktrees,
gives agents the same instructions from one source.

The shared local agent runtime also reads the source as
`.agents/.instructions/PROJECT.md` (Claude through `@PROJECT.md`, Codex
through the rendered `.codex/AGENTS.md`). `.agents/` is generated runtime
output, so link the tracked file there instead of editing a copy:

```bash
ln -sf ../../agents/instructions/PROJECT.md .agents/.instructions/PROJECT.md
```

## Context paths

The runtime loader is the production entry point used by the documented
workflow:

```bash
python3 tools/core_skills.py runtime --project "$PWD" --core developer-writer
```

With no extra flags, it reads exactly the selected
`cores/developer-writer/CORE.md`. Role guidance is opt-in and ordered by the
caller. Replace the clearly marked placeholder below with an existing
project-relative guidance file before running it:

```bash
python3 tools/core_skills.py runtime \
  --project "$PWD" \
  --core developer-writer \
  --role-guidance path/to/existing-role-guidance.md
```

Evaluation loading is a separate explicit path for tools that need it:

```bash
python3 tools/core_skills.py runtime \
  --project "$PWD" \
  --core developer-writer \
  --evaluation --json
```

The loader reports the paths it read in JSON and keeps evaluation documents
out of the runtime `prompt` field. Callers that request evaluation receive the
documents separately through the Python `RuntimeContext.evaluation` value.
