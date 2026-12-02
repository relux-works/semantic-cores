<!-- axiloom-spec-sync: key=CONF-002 type=conformance state=accepted rev_no=2 rev_id=rev_6njsxdm5vazy6h2hfoih7co2s4 -->

> **Key:** `CONF-002` · **Type:** `conformance` · **State:** `accepted` · **Support:** `supported` · **Revision:** `r2` (`rev_6njsxdm5vazy6h2hfoih7co2s4`)
> **Grounded On:** [SPEC-001](./SPEC-001.md), [SPEC-002](./SPEC-002.md), [SPEC-003](./SPEC-003.md), [SPEC-004](./SPEC-004.md)

# CONF-002: Go Offline Two-Plane, Resolver, Delivery & CLI Conformance Suite

Executable pure Go 1.25 standard-library conformance suite (zero third-party dependencies, zero live model calls) verifying SPEC-001, SPEC-002, SPEC-003, and SPEC-004.

## Runner & Invocation
- **Runner Tool:** `TOOL-006` (`cmd/semcore` + `go test -race -count=1 ./...`) via `TECH-002` (Go 1.25 stdlib).
- **Commands:**
  - `go vet ./...`
  - `go test -race -count=1 ./internal/contracts ./internal/runtimeplane ./internal/cases ./internal/resolver ./internal/wordchoice ./internal/casesamples ./internal/profiles ./internal/skills ./internal/fixtures ./cmd/semcore`
  - `go run ./cmd/semcore check --project . --core developer-writer`

## Vector Inventory & Refusal Coverage Matrix

| Package / Vector Path | Governing SPEC(s) | Executable Tests & Positive/Negative Controls |
| --- | --- | --- |
| `internal/contracts/contracts_test.go` | SPEC-001, SPEC-004 | `TestContractIDPattern`: positive `DEV-WRITER-01` vs negative `T-209`, lowercase IDs |
| `internal/runtimeplane/gate_test.go` | SPEC-001, SPEC-002, SPEC-003, SPEC-004 | `TestGateCoreLiveRepoPasses`, `TestGateCoreRejectsLeaksAndBudget` (`CONTRACT_ID_LEAK`, `EVAL_METADATA_LEAK`, `RUNTIME_BUDGET_EXCEEDED`), `TestGateSkillLiveRepoPasses`, `TestGateSkillRejectsEvalRoutingAndEvalFiles` (`SKILL_EVAL_FILE_LEAK`, `EVAL_METADATA_LEAK`) |
| `internal/cases/cases_test.go` | SPEC-001, SPEC-002 | `TestValidateDirLiveCases` (all 36 case files in `cores/developer-writer/cases/`), `TestValidateDocumentRejectsBadLabelAndContractField` (`INVALID_CASE_LABEL`, `CONTRACT_ID_IN_CASE`) |
| `internal/resolver/resolver_test.go` | SPEC-001, SPEC-002, SPEC-004 | `TestResolveLiveDeveloperWriter` (`12/12` coverage, 36 cases), `TestResolveNegativeControls` (`UNKNOWN_KEY`, `INCOMPLETE_CONTROL_COVERAGE`, `CONTRACT_ID_IN_CASE`, `TAXONOMY_DESCRIPTION_TOO_LONG`, `TAXONOMY_AMBIGUOUS`, `CORE_INVARIANTS_INVALID`) |
| `internal/wordchoice/gate_test.go` + `testdata/ru-{canonical,gratuitous}.md` | SPEC-001, SPEC-002 | `TestWordChoiceFixtures` (`ru-canonical.md` 0 violations; `ru-gratuitous.md` 5 violations), `TestWordChoiceEdgeCasesAndRefusals` (`FENCE_UNCLOSED`, `TARGET_SCRIPT_NOT_DOMINANT`, `PROSE_EMPTY`, masks, compounds, emphasis, exact names, identifiers) |
| `internal/casesamples/gate_test.go` | SPEC-001, SPEC-002 | `TestCaseSamplesLiveDeveloperWriter` (6 pairs, 4 held-out), `TestCaseSamplesCatchesDroppedFigureAndLeakedSymptom` (`SAMPLE_LANGUAGE_COVERAGE`, `SAMPLE_HELD_OUT_MISSING`, `SAMPLE_SYMPTOM_LEAKED`, `SAMPLE_TERM_DROPPED`) |
| `internal/profiles/gate_test.go` | SPEC-002, SPEC-003 | `TestGateLiveProfilesPass` (treatment + baseline manifests & byte parity), `TestGateCatchesCoreDriftAndDuplicateKeys` (`CORE_DRIFT`, `MANIFEST_INVALID`) |
| `internal/skills/skills_test.go` | SPEC-003, SPEC-004 | `TestDiscoverAndLoadLiveRuntimeContext` (default 1-file CORE.md load, nil Evaluation, `Prompt()` unchanged under `--evaluation`) |
| `internal/fixtures/verify_test.go` + `fixtures/blog/manifest.json` | SPEC-001, SPEC-004 | `TestVerifyLiveBlogFixtures` (14 pinned files, SHA-256), `TestVerifyNegativeControls` (`SHA256_MISMATCH`, `UNMANIFESTED_FILE`) |
| `cmd/semcore/main_test.go` | SPEC-004 | `TestCLICheckAndSubcommands` (8-stage `check`, `resolver --output`, `runtime --json`, `discover`, dry-run `eval run`) |

## Explicit Conformance Gaps Tracked Honestly
- Uncovered negative test paths are cataloged transparently in SPEC-001 §6, SPEC-003 §6, and SPEC-004 §6 (including `SKILL_BUDGET_EXCEEDED`, `CORE_EMPTY`, `--role-guidance` traversal, symlink refusal in `profiles`, and atomic `0600` output writes under SC-CLI-013).
