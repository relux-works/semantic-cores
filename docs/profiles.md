# Writer context packages

The developer-writer package delivers the runtime core as root instructions;
the baseline package delivers only its identity line. Both target `codex_cli`.
They provide the two context arms for future writer runs using the same prompt.

| Package under `agents/profiles/` | Root modules, in order | Identity line |
| --- | --- | --- |
| `semantic-cores-devwriter` | `PROFILE.md`, `CORE.md` | `Profile: semantic-cores-devwriter` |
| `semantic-cores-writer-baseline` | `PROFILE.md` | `Profile: semantic-cores-writer-baseline` |

Each package has an `agent-context.json` manifest with `schema_version: 1`,
its package name, `version: "1.0.0"`, and `context.modules`. Each module has
only `path`, `class: "root"`, and `environments: ["codex_cli"]`. Module files
live under the package's `context/` directory. Each `PROFILE.md` contains
exactly the listed identity line followed by one LF newline.

The manifests declare no other keys, dependencies, skills, or MCP servers.
The writer skill stays outside these profiles: its evaluation routing and
repository-relative runtime path serve a different workflow. The baseline
contains no `CORE.md`.

## Keep the core copy in sync

`agents/profiles/semantic-cores-devwriter/context/CORE.md` is a byte copy of
`cores/developer-writer/CORE.md`. Every runtime core change must update that
package copy in the same change, without adding a header or normalizing
whitespace. From the repository root:

```bash
cp cores/developer-writer/CORE.md agents/profiles/semantic-cores-devwriter/context/CORE.md
python3 tools/gate_profiles.py
python3 -m unittest discover -s tests
```

The gate exits 0 for matching packages and 1 with a named defect for drift,
unexpected or missing keys and files, wrong values or module order, duplicate
JSON keys, read failures, and symlinked package content. It checks only these
two package directories and the runtime core, not other profiles or installed
Curator state. JSON formatting and object key order are immaterial; module
order, file bytes, and JSON value types are checked exactly.

These packages do not change `Skillfile.json` or `Skillfile.lock.json`.
This slice supplies package definitions and offline validation only; it does
not install profiles, change a launch route, or establish that a model run
received clean context. Package use must be pinned to a reviewed commit;
launch and canary evidence belong to the later Story slices.
