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
| `developer-writer` | A strong developer writing technical publications | Blog articles, engineering write-ups | planned (first) |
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
agents/instructions/PROJECT.md
                               project instruction source for agent runtimes (versioned)
AGENTS.md, CLAUDE.md           root instruction entrypoints: versioned links to agents/instructions/PROJECT.md
.claude/skills/ and .codex/skills/
                               generated source-linked agent surfaces (ignored)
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
| `task-board` | Local file-backed board for tracked work | `task-board tree`, `task-board validate` | `.task-board/` (ignored) |
| `curator` | Install the project skills declared in `Skillfile.json` and verify them against `Skillfile.lock.json` | `curator project resolve .`, `curator install .`, `curator status . --check` | `.agents/skills/`, `.codex/skills/` (ignored); `Skillfile.lock.json` (versioned) |
| `agents-infra` | Previous project-local agent runtime; its residue stays until a later cleanup, do not re-run its local setup here (see `docs/agent-skills.md`) | — | `.agents/`, `.claude/settings.json`, `.codex/hooks.json`, `.local/` (ignored) |
| `curl` | Bounded primary-source retrieval when the browser reader cannot open a research URL | `curl -L --fail --silent --show-error URL -o .temp/<task>/source.html` | `.temp/` (ignored) |
| `tools/resolver.py` | Join readable case keys to taxonomy contract IDs and report coverage | `python3 tools/resolver.py cores/developer-writer` | JSON coverage report on stdout |
| `tools/gate_runtime_plane.py` | Reject contract IDs and eval metadata in `CORE.md` | `python3 tools/gate_runtime_plane.py cores/developer-writer` | Gate result on stdout/stderr |
| `tools/validate_cases.py` | Validate case shape and enforce readable keys only | `python3 tools/validate_cases.py cores/developer-writer/cases` | Gate result on stdout/stderr |
| `tools/gate_word_choice.py` | Fail closed on gratuitous foreign words in a target-language text; admit only listed canonical terms, exactly-listed names, identifiers by shape, and blockquoted quotations; refuse unclosed fences and wrong-language texts | `python3 tools/gate_word_choice.py path/to/article.md --language ru` | Located violations and a measured foreign-word ratio on stdout/stderr; `--format json` for the report |
| `tools/gate_case_samples.py` | Check the integrity of a core's contrastive controls: one language per pair, declared symptom present on the violating text and gone from the rewrite, figures and identifiers preserved, rewrite clean under the word-choice gate, more than one language and a held-out subject per case. It does not judge readability and is never run against an article | `python3 tools/gate_case_samples.py cores/developer-writer` | Located control defects and measured pair counts on stdout/stderr; `--format json` for the report |
| `tools/evaluate_mutations.py` | Validate frozen whole-text mutation series, build editor-isolated contexts and exact-quote judge prompts (including bounded full-text judgment slices), derive only lossless ID-map shape artifacts, preflight authorized live calls, preserve attempts, and evaluate semantic judgments with per-class denominators | `python3 tools/evaluate_mutations.py validate-series --manifest <manifest> --runs-dir <runs>` | Fail-closed JSON validation/evaluation reports; live outputs belong under `.temp/` |
| `tools/gate_profiles.py` | Validate the [writer context packages](docs/profiles.md), their exact manifests and identity lines, and the runtime CORE byte copy; every core change updates the copy in the same change | `python3 tools/gate_profiles.py` | Named defects on stderr; exits 1 on drift |
| `tools/core_skills.py` | Discover per-core skills and load one runtime core; its link installer refuses with `CURATOR_DECLARED` while `Skillfile.json` exists | `python3 tools/core_skills.py runtime --project "$PWD" --core developer-writer` | Selected runtime context on stdout |
| `.scripts/pin-blog-fixtures.sh` | Reproduce the offline blog corpus from an exact upstream commit | `.scripts/pin-blog-fixtures.sh <commit-hash>` | `fixtures/blog/` |
| `tools/verify_fixtures.py` | Verify fixture inventory, pinned commit shape, sizes and SHA-256 hashes offline | `python3 tools/verify_fixtures.py fixtures/blog` | Verification result on stdout/stderr |
| `tools/corpus_contract.py` | Offline stage-2 corpus contract for preregistration v1.2: materialize the frozen v27 study core from `076f020` by hash, validate a corpus manifest (closed schema, pairing, cell counts, seeded domain partition, 8-gram contamination, holdout commitment), blind human-label returns, the finite call ledger and the owner authorization record. Makes no model call | `python3 tools/corpus_contract.py materialize-frozen --out .temp/frozen` then `python3 tools/corpus_contract.py preflight --auth <record.json> --frozen .temp/frozen` | JSON report on stdout, `REFUSE <code>` on stderr |
| `tools/pilot_contract.py` | Offline adapter for the accepted feasibility pilot v1.3: pinned spec digest, owner authorization preflight (tranche, cells, cap, models/efforts, credential references, labeller independence, isolated output root, roster), hash-chained append-only call ledger with per-tranche and global caps, closed tranche records and mechanical §8 advance-or-stop gates. A tranche k+1 `preflight` recomputes the tranche k report from the ledger prefix the tranche k records are bound to (`--prior-auth`, `--prior-records`, optional `--prior-intake-report`/`--prior-report`); the owner release must hash that recomputed report, and only a non-null observed token overrun may be owner-accepted. `record-budget --init` starts the ledger (tranche 1 only); a missing or emptied ledger is refused, and an unreported usage figure blocks further attempts. `record-budget` for tranche N>1 runs the same release recomputation as `preflight` (same `--release`/`--prior-*` arguments), so a stopped tranche cannot be followed by spending. Both `preflight` and `record-budget` require `--anchor`: the ledger must extend the externally anchored head (seq + line digest), and a missing anchor is never a genesis one; the only backend is `toy-file:PATH` outside `--root`, reported as `anchor_trust: toy-untrusted`. Stated bounds: evidence-invalid rate = invalid/(valid+invalid) final slots, so incomplete slots count only through the complete-units gate; the `fail_closed_parser_bypass` trigger is an owner input, not computed; `twin: adjudicated` is refused because the frozen return schema has no adjudication record; owner signatures are format-checked only and prove no human authority; the toy anchor detects a deleted, emptied, truncated or rewritten ledger but not a reset of the anchor file itself, so it proves no tamper resistance. Live use still needs an owner-held append-only anchor backend behind `--anchor` (owner intake, not yet provided), an evidence-span validator, frozen prompts and a call executor. Never releases a tranche and makes no model call | `python3 tools/pilot_contract.py dry-run --tranche 1 --frozen .temp/frozen`; `authorization-template`, `preflight`, `record-budget [--init]`, `validate-ledger`, `validate-intake`, `validate-records`, `advance-or-stop` (each with `--frozen`) | JSON on stdout; ledger at `.temp/STORY-261005-3o3qnu/pilot/ledger.jsonl`; `REFUSE <code>` on stderr |
| `tools/pilot_prompts.py` | Frozen offline prompt templates and evidence-binding validator for the accepted feasibility pilot v1.3 (§9 prerequisite). Builds the exact prompt for every slot of the 21-call unit within the §7 byte budgets (author, label, oracle; v1.2 §6.1 editor base; evaluator 2.3 `SOURCE_FACT_PROMPT` plus a pilot addendum for `derived_from` placement and `numeric_owners`), loads the frozen evaluator 2.3 by digest without editing it, and refuses any context that leaks the twin, core, cell, author note or (editor, outside the core block) a taxonomy key/ID/description. `validate-evidence` binds oracle, label and fact-inventory responses fail closed to the exact document ID and SHA-256: duplicate/unknown keys, wrong or unknown document, missing, paraphrased, ambiguous or heading-only quotes, missing/duplicate invariants, undelegated numbers in broad spans and misplaced `derived_from` are refused. `call-plan` maps tranche 1 to exactly 73 calls (3×21 + 10) under the 100 cap with no hidden call; `estimate` gives approximate input ranges (reasoning tokens unknown); `owner-packet` is an unsigned intake proposal that is never live-ready. Stated bounds: a pass proves binding, not truth; the preservation audit prompt is the evaluator's `build_counterpart_audit_prompt` and is only mapped, not rebuilt; quote uniqueness is overlap-aware; editor slots are a closed allowlist (`v-on`, `v-off`, `t-on`, `t-off`, else `unknown_slot`); `build_prompt`/`assert_blind` are a prompt builder and leak validator not yet wired to any executor or CLI subcommand (no executor exists by design), so blindness is proven by direct calls only; no model call is made | `python3 tools/pilot_prompts.py templates --frozen .temp/frozen`; `call-plan`, `estimate`, `owner-packet` (with `--tranche N`); `validate-evidence --kind oracle\|labels\|facts --documents REG --document-id ID --response FILE [--target KEY]` | JSON on stdout; `REFUSE <code>` on stderr; mutant report at `.temp/TASK-261006-1rb2zw/mutants.json` |
| `tools/pilot_dry_run.py` | Offline dry-run executor for pilot v1.3 tranche 1: drives the accepted prompt builder (`pilot_prompts.build_prompt`/`build_output_oracle_prompt`), spending gates (`pilot_contract.preflight`/`record_budget`, toy-file anchor) and evidence validator (`validate_evidence`) over the 73-call manifest (cap 100) on toy fixtures with a deterministic simulated transport. Every budget attempt is recorded before its simulated response; one transport retry is allowed and counted; refused evidence stays invalid with no reroll; records go through `validate_records` and `advance`. `--live` is always refused; the toy authority is never live-ready; simulated tokens are labeled not observed (`simulated_tokens_per_unit`). Preservation-control verdicts are parsed from the auditor responses (`missed` propagates; unparseable = `controls_not_evaluated`); the accepted advance report is emitted only as `simulated_advance`, always `eligible_for_owner_release: false`, with human intake `not-evaluated`. Bounds: auditor prompts not built; author/editor/auditor responses are shape-checked only | `python3 tools/pilot_dry_run.py run --frozen DIR --workdir NEW_DIR [--scenario valid\|faults]`; `owner-packet --frozen DIR` | JSON on stdout; `REFUSE <code>` on stderr; ledger/anchor under `--workdir` |
| Python `unittest` | Exercise passing and fail-closed controls for every eval-plane gate | `python3 -m unittest discover -s tests` | Test result on stdout/stderr |

Scratch output, logs and worktrees go under `.temp/` (ignored).

## Authors

Alexis Grigoryev and Ivan Oparin, Relux Works. Licensed under the Apache License, Version 2.0 (see `LICENSE` and `NOTICE`).
