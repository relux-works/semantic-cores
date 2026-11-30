# semantic-cores

Writing semantic cores for language models: per-writer, per-purpose sets of
behavioral invariants instead of universal "good writing" rule lists.

A semantic core describes how a specific kind of human writer builds a text:
what they preserve, what they cut, how they order evidence and claims, where
they stop. The core stays small and lives in runtime context. Evaluation
metadata (stable contract IDs, case-to-invariant taxonomy, coverage matrices,
reports) stays in an eval-only plane and never reaches the model. The method
and its evidence are described in
[A Semantic Core Instead of a Phrasebook](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/)
and [relux-works/taxonomy-research](https://github.com/relux-works/taxonomy-research).

## Cores

| Core | Writer | Target texts | Status |
| --- | --- | --- | --- |
| `developer-writer` | A strong developer writing technical publications | Blog articles, engineering write-ups | draft (usable prompt artifact; validation closed non-qualifying — see disposition) |
| `blogger` | A blogger with a personal voice | Blog posts, newsletters | planned |
| `article-writer` | A long-form article writer | Feature articles, essays | planned |
| `marketing-writer` | A marketing writer | Marketing articles, landing copy | planned |

Further cores for other purposes are added as separate directories under
`cores/` with the same layout.

## Layout

```
cores/<core>/CORE.md          runtime plane: plain-language behavioral invariants, no IDs, no eval metadata
cores/<core>/taxonomy.json    eval plane: stable contract IDs + readable keys + short descriptions
cores/<core>/cases/           eval plane: labelled cases, readable keys only, no contract IDs; optional contrastive text pairs
cores/<core>/word-choice.json eval plane: per-language canonical foreign terms and proper names admitted by the word-choice gate
cores/<core>/reports/         eval plane: resolver coverage reports and comparison reports
agents/skills/semantic-core-<core>/SKILL.md
                               project-local role skill source; one body per core
agents/skills/semantic-core-<core>/agent-skill.json
                               skill package manifest (empty capabilities)
Skillfile.json                 Curator declaration of the project skills (path source agents/, collection skills/*)
Skillfile.lock.json            Curator lock of the declared skills (versioned)
AGENTS.md                      canonical project instruction file for agent runtimes (versioned)
docs/research/                writing best-practice research per target text kind
docs/method.md                how to extract, test and compare a core
fixtures/<corpus>/            pinned, offline-verifiable snapshot of originals + manifest.json
tools/                        resolver and fail-closed gates (stdlib only, no third-party deps)
tests/                        gate tests: a positive control and a known-violation negative control per gate
```

The full method — why a core stays small, the runtime/eval plane boundary,
the resolver's fail-closed rules, the extraction criterion, and the
comparison protocol requirements — is in [`docs/method.md`](docs/method.md).

Project-local per-core skills and their context boundary are documented in
[`docs/agent-skills.md`](docs/agent-skills.md).

## Validation records

The final [semantic-core validation disposition](docs/research/semantic-core-validation-disposition-20261011.md)
records the non-qualifying v27 and C2 outcomes, the cancelled third taxonomy
article, and the exact claims boundary.

The bounded, non-qualifying C2 continuation outcome is recorded in
[`docs/research/validation-pilot-t1-c2-20261010.md`](docs/research/validation-pilot-t1-c2-20261010.md).

## Working sequence per core

1. Research writing best practices for the target text kinds.
2. Extract the semantic core into `CORE.md`.
3. Write the eval taxonomy, cases, resolver and gates; prove each gate fails on
   a known violation.
4. Rewrite the original texts with the core and compare against the originals
   under a stated protocol, reporting models, repetitions, controls and limits.

## Tools

| Tool | Purpose | Run | Outputs |
| --- | --- | --- | --- |
| `git` | Author-signed history, PR delivery to `relux-works/semantic-cores` | `git status --short --branch` | `.git/` |
| `curator` | Install the project skills declared in `Skillfile.json` and verify them against `Skillfile.lock.json` | `curator project resolve .`, `curator install .`, `curator status . --check` | `.agents/skills/`, `.codex/skills/` (ignored); `Skillfile.lock.json` (versioned) |
| `tools/resolver.py` | Join readable case keys to taxonomy contract IDs and report coverage | `python3 tools/resolver.py cores/developer-writer` | JSON coverage report on stdout |
| `tools/gate_runtime_plane.py` | Reject contract IDs and eval metadata in `CORE.md` | `python3 tools/gate_runtime_plane.py cores/developer-writer` | Gate result on stdout/stderr |
| `tools/validate_cases.py` | Validate case shape and enforce readable keys only | `python3 tools/validate_cases.py cores/developer-writer/cases` | Gate result on stdout/stderr |
| `tools/gate_word_choice.py` | Fail closed on gratuitous foreign words in a target-language text; admit only listed canonical terms, exactly-listed names, identifiers by shape, and blockquoted quotations; refuse unclosed fences and wrong-language texts | `python3 tools/gate_word_choice.py path/to/article.md --language ru` | Located violations and a measured foreign-word ratio on stdout/stderr; `--format json` for the report |
| `tools/gate_case_samples.py` | Check the integrity of a core's contrastive controls: one language per pair, declared symptom present on the violating text and gone from the rewrite, figures and identifiers preserved, rewrite clean under the word-choice gate, more than one language and a held-out subject per case. It does not judge readability and is never run against an article | `python3 tools/gate_case_samples.py cores/developer-writer` | Located control defects and measured pair counts on stdout/stderr; `--format json` for the report |
| `tools/evaluate_mutations.py` | Validate frozen whole-text mutation series, build editor-isolated contexts and exact-quote judge prompts (including bounded full-text judgment slices), derive only lossless ID-map shape artifacts, preflight authorized live calls, preserve attempts, and evaluate semantic judgments with per-class denominators | `python3 tools/evaluate_mutations.py validate-series --manifest <manifest> --runs-dir <runs>` | Fail-closed JSON validation/evaluation reports; live outputs belong outside tracked paths |
| `tools/gate_profiles.py` | Validate the [writer context packages](docs/profiles.md), their exact manifests and identity lines, and the runtime CORE byte copy; every core change updates the copy in the same change | `python3 tools/gate_profiles.py` | Named defects on stderr; exits 1 on drift |
| `tools/core_skills.py` | Discover per-core skills and load one runtime core; its link installer refuses with `CURATOR_DECLARED` while `Skillfile.json` exists | `python3 tools/core_skills.py runtime --project "$PWD" --core developer-writer` | Selected runtime context on stdout |
| `tools/pin-blog-fixtures.sh` | Reproduce the offline blog corpus from an exact upstream commit | `tools/pin-blog-fixtures.sh <commit-hash>` | `fixtures/blog/` |
| `tools/verify_fixtures.py` | Verify fixture inventory, pinned commit shape, sizes and SHA-256 hashes offline | `python3 tools/verify_fixtures.py fixtures/blog` | Verification result on stdout/stderr |
| Python `unittest` | Exercise passing and fail-closed controls for every eval-plane gate | `python3 -m unittest discover -s tests` | Test result on stdout/stderr |

Scratch output and temporary caches go under `$TMPDIR` or `/tmp` (never in tracked paths).

## Authors

Alexis Grigoryev and Ivan Oparin, Relux Works. Licensed under the Apache License, Version 2.0 (see `LICENSE` and `NOTICE`).
