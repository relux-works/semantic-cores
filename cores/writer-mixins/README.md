# Composable Voice, Lens & Evidence Micro-Granules (`cores/writer-mixins/`)

Small overlays (`<= 800` UTF-8 bytes each, untagged, `4` consecutively numbered positive craft invariants ending with a single 1-clause fidelity boundary) designed to compose on top of [`cores/writer/CORE.md`](../writer/CORE.md) without repeating base bans or flattening authorial voice. Mixins are orthogonal across three axes: **voice**, **analytical lens**, and **evidence layout** (v1.1 de-sterilized positive craft levers; deterministic gates verified, awaiting live blind evaluation).

## Composition & Precedence Rule

Layer **1 or 2** micro-granules from distinct axes after `cores/writer/CORE.md` (for example, `lens-agent-harness` + `evidence-benchmarks`, or `lens-startup-builder` + `voice-field-notes`; avoid pairing `lens-agent-harness` with `voice-systems-engineer` since both emphasize technical costs and failure modes):

1. **Positive levers, single fidelity boundary:** base bans live once in `cores/writer/CORE.md`; each mixin spends its `<= 800 B` budget on positive craft levers (opening angle, rhythm, perspective, analytical focus, or evidence layout) with a single closing clause (`base core fidelity always holds`).
2. **Opening order:** base Rule 1 problem-first orientation comes first (shaped by the chosen voice's opening angle), followed by the base core's selected genre order; `evidence-benchmarks` places its comparison table immediately after opening orientation when a baseline is supplied.

| Mixin | Axis | Path | Role | Size / Budget |
| --- | --- | --- | --- | --- |
| `voice-systems-engineer` | Voice | [`voice-systems-engineer/CORE.md`](voice-systems-engineer/CORE.md) | Systems-engineering register: sharpest constraint/boundary opener, tight causal chains, costs beside guarantees, cool exact authority. | `737 / 800 B` |
| `voice-field-notes` | Voice | [`voice-field-notes/CORE.md`](voice-field-notes/CORE.md) | Candid practitioner voice ("I"/"we"): lived moment of friction opener, honest workbench arc, conversational peer rhythm, observed turning points. | `705 / 800 B` |
| `evidence-benchmarks` | Evidence | [`evidence-benchmarks/CORE.md`](evidence-benchmarks/CORE.md) | Benchmarks-first presentation: compact baseline-vs-candidate table right after orientation with units, denominators, signed deltas, nulls, and regressions inline. | `653 / 800 B` |
| `lens-agent-harness` | Lens | [`lens-agent-harness/CORE.md`](lens-agent-harness/CORE.md) | Agent harness engineer lens: context budgets, token/latency economics, deterministic checks vs stochastic variance, concrete seam failures. | `656 / 800 B` |
| `lens-startup-builder` | Lens | [`lens-startup-builder/CORE.md`](lens-startup-builder/CORE.md) | Pragmatic startup builder lens: shipping stakes, deliberate scope cuts and leverage, resource-tied trade-offs, zero startup slogans. | `696 / 800 B` |

## Verification

All 5 mixins are enforced by `go test ./cmd/semcore/...` (`<= 800 B` runtime-plane gate + consecutive invariant count + negative oversized control), and can also be checked directly:

```bash
for m in voice-systems-engineer voice-field-notes evidence-benchmarks lens-agent-harness lens-startup-builder; do
  go run ./cmd/semcore gate-runtime-plane --max-bytes 800 "cores/writer-mixins/${m}/CORE.md"
done
```
