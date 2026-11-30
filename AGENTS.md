# semantic-cores — Agent Instructions

## What this repository is

`relux-works/semantic-cores` is a **public** repository of writing semantic cores for language models: compact, per-writer, per-purpose sets of behavioral invariants rather than universal "good writing" phrasebooks.

The method and public evidence come from:
- [A Semantic Core Instead of a Phrasebook](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/)
- [Instruction Markers as Diagnostics](https://relux.works/en/blog/instruction-markers-as-diagnostics/)
- [`relux-works/taxonomy-research`](https://github.com/relux-works/taxonomy-research)

## Non-negotiable boundaries

1. **Public repository hygiene:** Never commit personal machine paths, internal hostnames, private notes, credentials, or local scratch artifacts. Keep `.axiloom.json`, `.env*`, and transient files out of Git; place temporary build/cache/log output under `$TMPDIR` or `/tmp`.
2. **Strict two-plane separation:**
   - **Runtime plane (`cores/<core>/CORE.md`):** Plain-language, consecutively numbered behavioral invariants only. Keep it compact so it fits in runtime context without competing with the task. Never embed contract IDs, taxonomy keys, coverage data, or evaluation-harness instructions in `CORE.md` or writer skills.
   - **Eval plane (`cores/<core>/{taxonomy.json,cases/,word-choice.json,reports/}`):** Stable contract IDs, readable keys, short descriptions, labelled positive/negative cases, word-choice policy, and reports. Never load eval-plane files into default writer runtime prompts.
3. **Extraction criterion:** Only rules that observably change produced text belong in `CORE.md`. Generic advice and rubric patches stay out.
4. **Honest claims & no implicit live model calls:** Nothing in this repository authorizes live model calls by default; any live run requires explicit opt-in, credentials, and an isolated output directory outside tracked paths. Never claim "better" or "not worse" without reproducible pinned-fixture controls and reported limitations. See [`docs/research/semantic-core-validation-disposition-20261011.md`](docs/research/semantic-core-validation-disposition-20261011.md) for the current claims boundary on `developer-writer`.
5. **Single canonical instruction file:** Maintain this `AGENTS.md` as the only root agent instruction file; do not add `CLAUDE.md` or `GEMINI.md`.

## Working sequence & verification

1. **Orient:** When an Axiloom board is bound locally (via ignored `.axiloom.json`), run `axiloom guide --with-status` and `axiloom validate --strict` before making changes.
2. **Verify offline gates & tests before committing:**
   ```bash
   python3 tools/gate_runtime_plane.py cores/developer-writer
   python3 tools/validate_cases.py cores/developer-writer/cases
   python3 tools/resolver.py cores/developer-writer >/dev/null
   python3 tools/gate_case_samples.py cores/developer-writer
   python3 tools/gate_profiles.py
   python3 tools/verify_fixtures.py fixtures/blog
   python3 tools/core_skills.py runtime --project "$PWD" --core developer-writer >/dev/null
   python3 -m unittest discover -s tests
   ```
3. **Keep profile byte-copies in sync:** Whenever `cores/developer-writer/CORE.md` changes, copy it verbatim to `agents/profiles/semantic-cores-devwriter/context/CORE.md` in the same change and verify `python3 tools/gate_profiles.py`.
4. **Signed commits:** Sign every commit (`git commit -S`) and verify with `git verify-commit HEAD`. Do not include AI co-author trailers.
