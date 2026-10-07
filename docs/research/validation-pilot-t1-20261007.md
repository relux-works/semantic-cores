# Validation pilot T1 — execution report (2026-10-07)

Task: TASK-261007-engkzz (STORY-261005-3o3qnu). Executor: reviewed `tools/pilot_t1.py` from
TASK-261007-2vuja3 rev2 at checkpoint `0824e89198693206235f756ecaf1468ed08f333e`, unmodified.

**Disposition: INCOMPLETE — stopped fail-closed after 2 of 73 planned attempts.**
No efficacy, accuracy, agreement or qualification claim is made. Pilot output is
pilot-ineligible for core qualification.

## Freeze (before any governed call)

| Field | Value |
| --- | --- |
| Output root | `/Users/alexis/src/semantic-cores/.temp/PILOT-T1-TASK-261005-3avqf4-20261007` (new; first use) |
| Freeze time | 2026-10-07T11:09:05Z |
| `manifest_sha256` | `3e6b0b59d85e5e82505f9a51ea49b4749e240012c1ae6d4d08ec9bddd1b0d0b5` |
| Planned slots | 73 (author 3, fact_inventory 6, labeller_L1 6, labeller_L2 6, editor 12, preservation_auditor 16, oracle 24) |
| Pools | 100 attempts / 500000 input / 200000 billed output / 7200 operator s |
| Planned reservation | 455500 input / 192000 output (editor revision 7000 input) |
| Frozen digests | CORE.md `3a9bbe4b…`, taxonomy.json `ad18e4be…`, evaluator `5fd5e906…` (verified by the accepted loader during `freeze`) |
| Owner provenance | `owner-model-only-autonomous-20261007.md`, sha256 `4e96d9ac…` |

Routes (inspected in the manifest before dispatch; all match the brief):

| Role | Model | Effort | Transport | Credential ref |
| --- | --- | --- | --- | --- |
| author | claude-sonnet-5-5 | medium | claude CLI 2.1.292 | claude-cli-login |
| fact_inventory | claude-sonnet-5-5 | low | claude CLI | claude-cli-login |
| preservation_auditor | claude-sonnet-5-5 | medium | claude CLI | claude-cli-login |
| oracle | claude-opus-5-5 | medium | claude CLI | claude-cli-login |
| editor | gpt-6-luna | medium | codex CLI | codex-chatgpt-login |
| labeller_L1 | gemini-3.5-flash | (no axis) | gemini CLI 0.29.5 | gemini-oauth-personal |
| labeller_L2 | muse-spark-1.3 | low | rwh (6 steps) | works.relux.rwh.muse-login |

Manifest and freeze receipt were attached as task resources before `run`.

## Execution

One `run --max-dispatch 3` invocation, 11:09:25Z–11:09:59Z (session wall 33 s).

| # | Attempt | Outcome | Usage |
| --- | --- | --- | --- |
| 1 | `en-01.author.author` | ok, exit 0, slot **valid** (`author_shape`) | input 30117 (2 uncached + 29584 cache-creation + 531 cache-read), output 3082 incl. 1521 thinking; list-price telemetry USD 0.149 (subscription, not a fee) |
| 2 | `en-01.labeller_L1.v` | **transport_failure**, exit 1 after 4.2 s | unknown → whole reservation (6500/2000) consumed per policy |

Ledger entry seq 7: `stop unknown_usage: en-01.labeller_L1.v: whole reservation consumed; further spend stops`.
No retry was applied (the single spec retry is for transport failures with *known* usage).
No rerun, root reset, flag change or hand-consumption was performed.

### Root cause (read-only diagnosis)

Gemini CLI stderr:

```
Error: Approval mode "plan" is only available when experimental.plan is enabled.
```

`tools/pilot_t1.py:325` invokes `gemini ... --approval-mode plan`; the installed gemini CLI 0.29.5
refuses that mode without `experimental.plan` in its settings. This is a reviewed-executor /
local-transport mismatch, not a model result. Repair belongs to the owning leaf
(TASK-261007-2vuja3 line) under separate review; it was not patched here.

## Counts

| Measure | Value |
| --- | --- |
| Attempts spent (of 100) | 2 |
| Native process starts | 2 (ledger `native_visible_calls` 1+1); hidden retries unknown |
| Observed provider responses | 1 (Claude author). The Gemini process exited at CLI config load; no evidence any Gemini model was invoked |
| Slots completed / valid | 1 / 1 (author en-01) of 73 |
| Labeller slots evaluated | 0 of 12 (L1 0/6, L2 0/6 — Muse never dispatched) |
| Input tokens | 30117 known (2 uncached + 29584 cache-creation + 531 cache-read) + unknown (L1) |
| Input charged to pool | 36617 = 30117 known + 6500 whole L1 reservation (unknown usage) |
| Billed output incl. reasoning | 3082 known (already includes 1521 thinking; not double-counted) + unknown (L1) |
| Output charged to pool | 5082 = 3082 known + 2000 whole L1 reservation |
| Additional metered fees | none observed (no invoice inspected; not asserted as a measured zero); routes use existing subscription logins; subscription quota consumed: unknown (≠ free); Claude `total_cost_usd` 0.1492662 is list-price telemetry, not a fee |
| Native session wall | 33 s (ledger `session`) |
| Operator labor | ESTIMATE ~10 min (freeze inspection, diagnosis, report); not measured, distinct from native wall and from total worker elapsed time (not recorded) |

## Not evaluated

Model agreement (L1/L2/oracle), preservation control sensitivity (4 controls, 12 audits), editor
outputs, core-on/off diagnostics, twin-pair contrasts, Muse telemetry: **NOT EVALUATED** — no
attempts reached them.

## Cost finding that matters more than the bug

**Observed reservation defect (measured):** the one Claude CLI call used 30117 input tokens
against a 2500-token reservation (prepared estimate 717) — a 12× underestimate. The CLI's own
system/tool context (29584 cache-creation tokens) dominates.

**Inference, not measurement:** this is ONE sample from ONE role. *If* every one of the 49
Claude-routed slots carried similar overhead, the plan would need ~1.47M input (~3× the 500000
pool) and the input-pool stop would fire after roughly 15 Claude calls. Overhead may differ by
role, model, prompt size, or cache state (later calls might hit cache-read instead of
cache-creation); the reviewed accounting counts cache reads as input either way. This
projection is conditional and was not observed.

## Smallest next feasibility decision

1. Owning-leaf fix (separately reviewed): make the gemini route work with the installed CLI
   (drop `--approval-mode plan` or use a mode it accepts) **and** stop the Claude routes from
   loading ~30k of CLI context (for example, a bare/no-tools system prompt), or re-baseline
   reservations to observed overhead.
2. Any new dated root / continuation is a **distinct operative decision** for the owner or
   orchestrator; acceptance of this evidence report does not authorize it. This root is stopped
   and immutable. Spend carried against the T1 ceiling: 2 attempts, 36617 input charged
   (30117 known + 6500 unknown reservation), 5082 output charged (3082 known + 2000 unknown
   reservation). No reroll of the en-01 author slot and no budget increase.
3. If CLI overhead cannot be cut, the honest option is a smaller tranche (fewer oracle slots)
   under the existing pool, not a bigger budget.

## Evidence

Task resources (actual attached bytes; sha256 reproduces the native files in the root):

| Resource | Content | sha256 |
| --- | --- | --- |
| `TASK-261007-engkzz_t1-manifest.json` | frozen manifest | `3e6b0b59…d0b5` |
| `TASK-261007-engkzz_freeze-receipt.txt` | pre-call freeze receipt | — |
| `TASK-261007-engkzz_t1-hash-index.txt` | sha256 index of root files | — |
| `TASK-261007-engkzz_t1-raw-evidence.txt` | inline ledger, native stdout/stderr/exit (no prompts/artifact) | — |
| `TASK-261007-engkzz_t1-prompt-en-01-author.txt` | author `prompt.txt` | `507a1f1d…fa27a` |
| `TASK-261007-engkzz_t1-prompt-en-01-labeller-L1.txt` | L1 `prompt.txt` | `1105bf6d…0c0f3b` |
| `TASK-261007-engkzz_t1-artifact-unit-en-01.json` | `artifacts/unit-en-01.json` | `bf66b38a…e44a` |

A byte-exact archive of the root exists only **locally** in the gitignored path
`.temp/TASK-261007-engkzz/TASK-261007-engkzz_t1-raw-evidence.tgz` (sha256
`250651e646445d6fc131e8b57cce50c5521212509f4fc175a5a1db588eaa205f`, 12278 B). It is **not**
attached: the board refuses binary resources (`resource_binary_refused`). Its text members are
all attached individually above.
