# Project-local per-core skills

Each writing role has one project-local skill source and one runtime core:

| Role request | Skill source | Default runtime file |
| --- | --- | --- |
| Developer writing, technical articles, engineering write-ups, or developer documentation | `agents/skills/semantic-core-developer-writer/SKILL.md` | `cores/developer-writer/CORE.md` |

The role skill is deliberately small. Its default workflow selects the mapped
`CORE.md` and does not read sibling cores or evaluation files. `taxonomy.json`,
`cases/`, and `reports/` stay outside the default prompt.

## Setup and installation

Curator installs the project skills from the versioned declaration. From the
project root, run:

```bash
curator project resolve .   # freeze agents/ into Skillfile.lock.json
curator install .           # materialize .agents/skills and the agent adapter links
curator status . --check    # compare the installed state against the lock
```

`Skillfile.json` declares a `path` source over `agents/` and a collection of
every directory under `agents/skills/`, so a new core's skill is picked up
without editing the declaration. Each skill package carries an
`agent-skill.json` manifest; the role skills run no scripts and reach no
network, so their capabilities are empty. `Skillfile.lock.json` is versioned;
after changing a skill body run `curator project refresh .` and then
`curator install .`. A directory under `agents/skills/` without a valid
`SKILL.md` makes resolve fail with `source_member_invalid`.

`curator status . --check` also checks the optional `curator-run` and
`curator-session` subcommand providers. On a host where only `curator` itself
is installed, it exits non-zero with `provider run/session: missing
(subcommand_provider_missing)` even when every skill row is `up-to-date`.
task-board spawns do not use those providers: they launch through the
`curator env resolve` fragment. Read the skill rows to judge installation
state.

Curator owns `.agents/skills/` and the generated adapter links (for example
`.codex/skills/`). Do not place hand-made entries there: a project install
replaces that directory with exactly the declared skills. The older
`python3 tools/core_skills.py install` link installer refuses with
`CURATOR_DECLARED` while `Skillfile.json` exists, so the two installers never
own the same links. Adding a future core still only requires its own core
directory and matching skill directory.

## Project instructions

The project instruction source is `agents/instructions/PROJECT.md`, which is
versioned. The root `AGENTS.md` (Codex) and `CLAUDE.md` (Claude) are versioned
relative links to it, so every checkout, including task-board Story worktrees,
gives agents the same instructions from one source.

## Local residue from the previous agent runtime

Checkouts set up with the shared local agent runtime (`agents-infra setup
local`) keep files that are neither instruction nor skill surfaces and that
Curator does not own: `.claude/settings.json` (a link into
`.agents/.configs/`), `.claude/settings.local.json`, `.codex/hooks.json`,
`.codex/rules/`, the rest of `.agents/` and `.local/bin/`. They are left in
place for a later cleanup. Do not re-run `agents-infra setup local` in a
Curator-installed checkout: it regenerates the old instruction chain
(`.claude/CLAUDE.md`, `.claude/instructions`, `.codex/AGENTS.md`) and its own
skill links, which loads the project instructions twice and adds unmanaged
entries under Curator-owned directories.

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
