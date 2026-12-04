# Composable Voice, Lens & Evidence Micro-Granules (`cores/writer-mixins/`)

Small overlays (`<= 800` UTF-8 bytes each, untagged, consecutively numbered) designed to compose on top of [`cores/writer/CORE.md`](../writer/CORE.md) without modifying canonical writing craft or bloating the base core. Mixins are designed to be orthogonal across three axes: **voice**, **analytical lens**, and **evidence layout** (see pairing notes below; not yet separately benchmarked in automated A/B runs).

## Composition & Precedence Rule

Layer **1 or 2** micro-granules from distinct axes after `cores/writer/CORE.md` (for example, `lens-agent-harness` + `evidence-benchmarks`, or `lens-startup-builder` + `voice-field-notes`; avoid pairing `lens-agent-harness` with `voice-systems-engineer` since both emphasize technical costs and failure modes):

1. **Base core always wins on any conflict:** mixins only add register, analytical focus, or evidence-layout constraints and never relax cold-reader orientation, first-mention glossing, AI-tic bans, genre structure, or strict source fidelity.
2. **Opening order:** base Rule 1 opening orientation comes first, followed by the base core's selected genre order; `evidence-benchmarks` places its comparison table after orientation (only when a baseline is supplied), and voice/lens mixins never reorder genre moves.

| Mixin | Axis | Path | Role | Budget |
| --- | --- | --- | --- | --- |
| `voice-systems-engineer` | Voice | [`voice-systems-engineer/CORE.md`](voice-systems-engineer/CORE.md) | Dry systems-engineering restraint: mechanisms, failure modes, supplied trade-offs, zero hype. | `<= 800 B` |
| `voice-field-notes` | Voice | [`voice-field-notes/CORE.md`](voice-field-notes/CORE.md) | Candid practitioner account: supplied dead ends, broken assumptions, concrete constraints, and fixes within the selected genre order. | `<= 800 B` |
| `evidence-benchmarks` | Evidence | [`evidence-benchmarks/CORE.md`](evidence-benchmarks/CORE.md) | Benchmarks-first presentation: compact baseline-vs-candidate table with supplied units, denominators, conditions, signed deltas, and regressions after orientation. | `<= 800 B` |
| `lens-agent-harness` | Lens | [`lens-agent-harness/CORE.md`](lens-agent-harness/CORE.md) | Agent harness engineer lens: context-window budgets, token/latency economics, feedback loops, orchestration seams, and determinism vs LLM stochasticity. | `<= 800 B` |
| `lens-startup-builder` | Lens | [`lens-startup-builder/CORE.md`](lens-startup-builder/CORE.md) | Pragmatic startup builder lens: iteration speed, engineering ROI, cutting dead weight, honest resource constraints, strictly zero startup hype. | `<= 800 B` |

## Verification

All 5 mixins are enforced by `go test ./cmd/semcore/...` (`<= 800 B` runtime-plane gate + consecutive invariant count + negative oversized control), and can also be checked directly:

```bash
for m in voice-systems-engineer voice-field-notes evidence-benchmarks lens-agent-harness lens-startup-builder; do
  go run ./cmd/semcore gate-runtime-plane --max-bytes 800 "cores/writer-mixins/${m}/CORE.md"
done
```
