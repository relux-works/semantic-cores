<!-- axiloom-spec-sync: key=CONF-003 type=conformance state=accepted rev_no=1 rev_id=rev_hsn2o2bp3jgwcirxirinckfm3u -->

> **Key:** `CONF-003` · **Type:** `conformance` · **State:** `accepted` · **Support:** `supported` · **Revision:** `r1` (`rev_hsn2o2bp3jgwcirxirinckfm3u`)
> **Grounded On:** [SPEC-002](./SPEC-002.md), [SPEC-004](./SPEC-004.md), [SPEC-005](./SPEC-005.md)

# CONF-003: Go Bare-Profile Eval Isolation, Local Adapter & Reversible Marker Diagnostics Conformance Suite

Executable pure Go 1.25 standard-library conformance suite (zero live external provider calls, loopback httptest server only) verifying SPEC-005 (and CLI dispatch in SPEC-004 / suite fixtures in SPEC-002).

## Runner & Invocation
- **Runner Tool:** `TOOL-006` (`cmd/semcore` + `go test -race -count=1 ./internal/eval ./internal/markers ./cmd/semcore`) via `TECH-002` (Go 1.25 stdlib).
- **Commands:**
  - `go test -race -count=1 ./internal/eval ./internal/markers ./cmd/semcore`
  - Dry-run CLI verification: `go run ./cmd/semcore eval run --suite cores/developer-writer/eval-suite.json --roster full13 --out /tmp/semcore-dry --core developer-writer`
  - Dry-run marker verification: `go run ./cmd/semcore markers run --suite cores/developer-writer/eval-suite.json --out /tmp/semcore-markers-dry --core developer-writer`

## Vector Inventory & Refusal Coverage Matrix

| Package / Vector Path | Governing SPEC(s) | Executable Tests & Positive/Negative Controls |
| --- | --- | --- |
| `internal/eval/eval_test.go` | SPEC-005, SPEC-002 | `TestScrubEnvStripsAmbientAgentVars` (allowlist env scrubbing stripping ambient/legacy agent prefixes + per-adapter overrides) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestPrepareIsolationBareAndCleanup` (`0700` scratch isolation, `AGENTS.md` core-only parity across `codex`/`agy`, complete cleanup teardown) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestValidateSpecGuardrails` (positive controls for `default`/`full`/`extension`/`full13` + 8 negative refusals for `UNSUPPORTED_MODEL`, `UNSUPPORTED_EFFORT`, `UNSUPPORTED_HARNESS`, `INVALID_LOCAL_URL`) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestFullRosterUniquePairIDs` (unique `pair_id` disambiguation across multi-model harnesses and `local`) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestDryRunSuiteAndBlindUnblindRoundTrip` (zero live calls, `crypto/rand` blind assignment, `blind-key.json`, unblinding & Markdown report rendering) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestExtractAgyJSONAndUsage` (JSON text extraction + `thinking_tokens` telemetry parsing) |
| `internal/eval/eval_test.go` | SPEC-005 | `TestExecuteLocalSerializedAndUsageParsing` (local `httptest` OpenAI-compatible server: max in-flight=1 mutex serialization, `<think>` stripping & `reasoning_chars`, HTTP 500 partial-failure recording under `--continue-on-error`) |
| `internal/markers/markers_test.go` | SPEC-005, SPEC-002 | `TestTagCoreReversibleAndPinnedRealCore` (byte-exact `[DW-01..DW-12]` round-trip & SHA-256 pinning on live `cores/developer-writer/CORE.md`; negative refusals `SOURCE_ALREADY_TAGGED`, `NON_CONSECUTIVE_INVARIANT`) |
| `internal/markers/markers_test.go` | SPEC-005 | `TestVerifyResponsePlantedCalibrationControls` (positive control with valid `links: []` abstention + planted negative controls catching `CROSS_ARM_LINK`, `PHANTOM_MARKER_ID`, `SOURCE_QUOTE_MISMATCH`, `MARKER_LEAK_IN_PROSE`) |
| `internal/markers/markers_test.go` | SPEC-005 | `TestUsageParsersClaudeAndCodex`, `TestRunDiagnosticDryRunSmoke` (3-arm `clean-prod`/`clean-seg`/`tagged-seg` dry-run + blind parity packet emission) |
| `cores/developer-writer/eval-suite.json` | SPEC-002, SPEC-005 | Canonical 3-task EN/RU benchmark fixture (`en-draft-cache`, `ru-edit-token-study`, `en-edit-modcon`) |

## Explicit Conformance Gaps Tracked Honestly
- Remaining uncovered negative paths are cataloged transparently in SPEC-005 §6 (`SCRATCH_HOME`/`SCRATCH_GIT`, `PAIR_ID_MISMATCH`/`UNKNOWN_PAIR`, `DUPLICATE_SEGMENT_LINK`, `EMPTY_SOURCE_QUOTE`, `INVALID_PREFIX`, and open items `SC-EVAL-009`/`015`/`018`/`019`, `SC-MARK-017`).
