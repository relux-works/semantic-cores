# Owner authorization packet: feasibility pilot tranche 1 (unsigned)

This packet authorizes **tranche 1 only** of `SC-DEVWRITER-FEASIBILITY-PILOT`
v1.3 (`feasibility-pilot-v1.3.md`). It is not a blanket approval. It does not
release tranches 2–3 and does not authorize any confirmatory study. Every field
marked `OWNER:` is empty until the owner fills it in. An agent-filled value is
invalid.

## Preconditions (each must be true before signing)

- [ ] v1.3 has an independent review verdict of `accepted`.
- [ ] The author, label and oracle prompt templates are frozen within the §7
      byte budgets and reviewed.
- [ ] `tools/corpus_contract.py` is extended for the pilot frame (§9), and its
      `preflight` passes on this record.

## Fixed by the protocol (not negotiable in this packet)

| Field | Value |
| --- | --- |
| Spec | `SC-DEVWRITER-FEASIBILITY-PILOT` 1.3. Bind the JSON SHA-256 at signing: `OWNER/preflight:` |
| Core | v27 `3a9bbe4b2acf7c04ffd781a3969b923020b1e3aa2ba1b1e6444903408c9e18f4`, taxonomy `ad18e4befc188482aadfdf5821b4e5ec56724dc53458be3c524f57dc653c6fa8` |
| Units / cells | 3 pairs: `en-01`, `ru-05`, `en-11` |
| Planned calls | 73 (63 unit + 6 oracle repeat + 4 preservation controls) |
| Hard cap (≤ 1 transport retry per call, bounded by the 27-call reserve; not one guaranteed retry for every call) | **100** |
| Replacements | 0 |
| Usage logging | Per call: provider-reported input, output and reasoning tokens (or `not_reported`), latency, retry flag |
| Sealing | Not applicable: there is no holdout in the pilot, and pilot texts are never holdout-eligible |

## Owner choices

| Role | Model ID | Reasoning effort | Credential reference (`env:` / `keychain:` / `op:` / `file:`, never a secret) |
| --- | --- | --- | --- |
| author | `OWNER:` | `OWNER:` | `OWNER:` |
| labeller `L1` | `OWNER:` | `OWNER:` | `OWNER:` |
| labeller `L2` (a different family from `L1`, the oracle and the editor) | `OWNER:` | `OWNER:` | `OWNER:` |
| fact inventory | `OWNER:` | `OWNER:` | `OWNER:` |
| oracle | `OWNER:` | `OWNER:` | `OWNER:` |
| editor | `OWNER:` | `OWNER:` | `OWNER:` |
| preservation auditor | `OWNER:` | `OWNER:` | `OWNER:` |

The proposed defaults, which are **not authorized** by this document, carry
over from v1.2 §6.2:

- **Editor:** `gpt-6-luna` with `model_reasoning_effort="medium"`.
- **Oracle and auditor:** a different family, for example
  `claude-opus-5-5`.
- **Labellers:** two families distinct from both of those.

You need to name 4 families in total: editor, oracle/auditor, `L1` and `L2`.
Only 3 families are available locally (LOGBOOK 2026-10-05 1608). The owner
therefore picks one of these:

- a human `L2`;
- a fourth provider; or
- another oracle family.

- **Output root:** `OWNER:` (default `.temp/STORY-261005-3o3qnu/pilot/tranche-1/`)
- **Human labelling:**
  - `OWNER:` `human`, with `labels/human/roster.json` written by the owner; or
  - `model-consensus` (§6 consequence accepted).
- **Labor budget for tranche 1:** `OWNER:` hours. The estimate is about
  2.2–4.3 h.
- **Token or spend ceiling for tranche 1:** `OWNER:`. The approximation is
  90k–264k input and 14k–70k output tokens, excluding reasoning and the 10
  fixed calls.
- **Signature / date:** `OWNER:`

## After tranche 1

The pilot stops. The report shows observed versus estimated tokens, minutes,
the invalid, agreement and twin rates, and the outcome label (§8). Tranche 2
(6 units, cap 138) needs a **new** owner release record that cites that
evidence.
