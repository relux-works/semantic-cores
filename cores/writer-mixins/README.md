# Composable Voice & Evidence Micro-Granules (`cores/writer-mixins/`)

Small overlays (`<= 800` UTF-8 bytes each, untagged, consecutively numbered) designed to compose on top of [`cores/writer/CORE.md`](../writer/CORE.md) without modifying canonical writing craft or bloating the base core. Mixins are designed to be orthogonal (not yet separately benchmarked in automated A/B runs).

## Composition & Precedence Rule

Layer **1 or 2** micro-granules after `cores/writer/CORE.md` (for example, one voice mixin + one evidence mixin):

1. **Base core always wins on any conflict:** mixins only add register or evidence-layout constraints and never relax cold-reader orientation, first-mention glossing, AI-tic bans, genre structure, or strict source fidelity.
2. **Opening order:** base Rule 1 opening orientation comes first, followed by the base core's selected genre order; `evidence-benchmarks` places its comparison table after orientation (only when a baseline is supplied), and voice mixins adjust register without reordering genre moves.

| Mixin | Path | Role | Budget |
| --- | --- | --- | --- |
| `voice-systems-engineer` | [`voice-systems-engineer/CORE.md`](voice-systems-engineer/CORE.md) | Dry systems-engineering restraint: mechanisms, failure modes, supplied trade-offs, zero hype. | `<= 800 B` |
| `evidence-benchmarks` | [`evidence-benchmarks/CORE.md`](evidence-benchmarks/CORE.md) | Benchmarks-first presentation: compact baseline-vs-candidate table with supplied units, denominators, conditions, signed deltas, and regressions after orientation. | `<= 800 B` |
| `voice-field-notes` | [`voice-field-notes/CORE.md`](voice-field-notes/CORE.md) | Candid practitioner account: supplied dead ends, broken assumptions, concrete constraints, and fixes within the selected genre order. | `<= 800 B` |

## Verification

All mixins are enforced by `go test ./cmd/semcore/...` (`<= 800 B` runtime-plane gate + consecutive invariant count + negative oversized control), and can also be checked directly:

```bash
go run ./cmd/semcore gate-runtime-plane --max-bytes 800 cores/writer-mixins/voice-systems-engineer/CORE.md
go run ./cmd/semcore gate-runtime-plane --max-bytes 800 cores/writer-mixins/evidence-benchmarks/CORE.md
go run ./cmd/semcore gate-runtime-plane --max-bytes 800 cores/writer-mixins/voice-field-notes/CORE.md
```
