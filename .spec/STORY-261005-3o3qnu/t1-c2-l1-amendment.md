# TASK-261009-363xcm — additive T1 C2 L1 substitution amendment

Date: 2026-10-09
Status: **OWNER-APPROVED OFFLINE RELEASE; NO PROVIDER CALL.** This packet is a
release-boundary record, not a C2 authority record, model call, or semantic
result.

## Successor provenance — TASK-261008-173zrs, surface A only

This successor explicitly inherits the pending, unaccepted CRrev9
implementation baseline `4c03029e007a4dcef6aba552402783dee9dd7541` from
`TASK-261007-37zjcq`; inheritance is provenance, not global review or release
acceptance. The inherited candidate blobs were source
`515190db014ec83a75c377b7c9808653126a7b36b0fbf0c1660037337be8ec2a`, tests
`cf5674c52f8a445285ccebcfa3c518ede830eb32dc3196cbf2dda3866b4e6110`, and
amendment `d03ca0e882aeb126578c6a3dff71b6546475129589a2b285cf698a55e4f9a487`.
This successor changes only the surface-A historical binary binding and its
offline evidence. The pending surface-B/C/E bypasses remain unresolved,
separately tracked, and prohibit any live C2 use; no global CRrev9 acceptance
is implied.

## Decision boundary

The accepted Gemini individual-account stop is retained. This amendment does
not restore Gemini access and does not assert that the account, entitlement,
provider request, quota, invoice, or native Codex telemetry is available. The
owner-approved release authorizes one additive L1-only provider substitution
for C2, with the governed editor and replacement L1 both bound to
`gpt-6-luna/max`, subject to independent review and a genuine separate C2
authority record.

The original T1 root and the stopped C1 root remain permanent stops and are
read-only inputs. No historical manifest, ledger, route, selection,
preregistration, CORE, taxonomy, evaluator, or gate is rewritten. No C3,
general continuation chain, T2/T3 release, semantic reroll, live probe,
subscription change, account change, login, or credential read is permitted.

## Exact additive roster change

Only this role is amended for the eventual C2 child:

| Role | Model | Effort | Transport | Credential reference |
| --- | --- | --- | --- | --- |
| `labeller_L1` | `gpt-6-luna` | `max` | existing Codex CLI | `codex-chatgpt-login:~/.codex/auth.json` |

The L1 reservation remains the frozen `6500` input / `2000` billed-output
tokens per request. The executor reuses the accepted editor's Codex
read-only, ephemeral, JSON, native-output and usage envelope; native overhead
is still unknown and is never treated as free.

All other roles and controls remain byte/meaning unchanged:

| Role | Model / effort | Transport | Credential reference |
| --- | --- | --- | --- |
| `author` | `claude-sonnet-5-5` / `medium` | Claude CLI | `claude-cli-login:~/.claude` |
| `fact_inventory` | `claude-sonnet-5-5` / `low` | Claude CLI | `claude-cli-login:~/.claude` |
| `preservation_auditor` | `claude-sonnet-5-5` / `medium` | Claude CLI | `claude-cli-login:~/.claude` |
| `oracle` | `claude-opus-5-5` / `medium` | Claude CLI | `claude-cli-login:~/.claude` |
| `editor` | `gpt-6-luna` / `max` | Codex CLI | `codex-chatgpt-login:~/.codex/auth.json` |
| `labeller_L2` | `muse-spark-1.3` / `low` | exact production `/Users/alexis/.local/share/rwh/bin/rwh`, max 6 steps / 2m | `works.relux.rwh.muse-login` |

The editor and C2 L1 are the same Codex model/family. This is an
explicit editor/L1 dependence: separate prompts and processes do not make
the observations statistically independent. Claude author/oracle-side roles
and Muse L2 remain separate model families, but three model families are not
three human judges.

## Surface A historical binary binding

The persisted `binary` member is part of every original and C1 historical
route envelope, alongside its role, model, effort, transport, credential
reference, and reservation. Before creating a C2 child, the public
`prepare-c2` entry resolves each declared transport in the explicit execution
environment and requires the persisted binary to match that resolved
executable. A missing, forged, or otherwise drifted historical binary refuses
before child creation and provider dispatch. This is an offline executable
identity check; it does not call a model or infer provider success.

The original and C1 route objects remain read-only inputs. Their historical
editor route remains `gpt-6-luna/medium`; C2 derives a new editor envelope with
the same model, Codex transport, credential reference and binary, changing only
its approved effort to `max`. It changes the declared `labeller_L1`
model/effort/transport/credential envelope from Gemini to the same Codex max
release, with the L1 binary bound to the accepted editor Codex executable. An
ambient executable upgrade is route drift, not permission to rewrite a pinned
historical route.

The 73 planned slots, four preservation controls, validators, stopping rules,
agreement-only label claim, no-human-reference-accuracy claim, and
pilot-ineligible-for-core-qualification disposition are unchanged.

## Bounded C2 import and cumulative pools

C2 imports the stopped C1 state after independently revalidating the pinned
original T1 and pinned C1 roots. The original author native envelope and
`unit-en-01.json` are revalidated byte-for-byte; the original Gemini failure
and C1 repaired Gemini failure must each have readable empty stdout and no
`last_message.txt`/`rwh` side channel. Any output, partial/unreadable
envelope, route drift, unsupported parent shape, changed root, or missing
decision refuses before provider dispatch.

Pinned inputs: original manifest
`3e6b0b59d85e5e82505f9a51ea49b4749e240012c1ae6d4d08ec9bddd1b0d0b5`, original
ledger `8cfbe1efa4e862ffa1e0ba12711d08a7ecf3b6736a133798fb35ae256daed2cd`,
C1 manifest
`31c77ffb1ac7b78c6f6e1f37e6ab5dd7e70ec570826032b5bb5791e2d4767008`, and C1
ledger `2e8d2bb7d8c07b939c0a13e05ea8f1df0b7c0677ca1c4af2369f966340ed6e1d`.

The C1 ledger total is carried exactly once:

| Pool | C1 carry into C2 | Original finite pool | Headroom before planned C2 slots |
| --- | ---: | ---: | ---: |
| Native starts | 3 | 100 | 97 |
| Charged input tokens | 43,117 | 500,000 | 456,883 |
| Billed output incl. reasoning | 7,082 | 200,000 | 192,918 |
| Operator seconds | 613 | 7,200 | 6,587 |

The imported author leaves 72 observed slots. Their unchanged reservations
total 453,000 input / 186,000 billed output, leaving 25 attempt slots,
3,883 input tokens and 6,918 billed-output tokens before any native overhead
or retry reservation. The C2 child does not reset, increase, or release any
historical charge. The USD 10 additional-metered-fee stop remains an operator
stop; subscription invoice/quota use is unknown and not claimed observed.

The eventual output root is exactly:

`/Users/alexis/src/semantic-cores/.temp/PILOT-T1-TASK-261005-3avqf4-20261007-C2`

This root is a reserved release binding only and is not created or populated
by this offline task.

## Separate authority and release packet

The old C1 `CONTINUATION-DECISION` marker is not C2 authority. A genuine,
separate owner C2 decision is required after review and must bind the exact
new C2 manifest digest with:

`C2-CONTINUATION-DECISION <C2 manifest sha256>`

The decision file must not be the original owner provenance or the C1 decision
file. Mechanical marker/hash binding is not a human verdict. This packet
contains no C2 decision and grants no model call.

The exact offline release packet is therefore: the pinned original and C1
manifest/ledger digests above, the amended roster table above, the cumulative
carry/headroom table above, credential references only, the reserved output
root above, and a pending separate C2 authority record. A governed C2 release
is not ready until independent review, checkpointing, and that genuine
authority record exist. No semantic qualification or accuracy conclusion may
be attached to this packet.

## Honest unknowns and bounds

Unknown: Codex ChatGPT-login entitlement for `gpt-6-luna`, provider-side
request/inference status, native system-prompt overhead, hidden retries,
subscription quota/invoice usage, eventual outputs, label agreement, human
accuracy, preservation outcomes, and core effect. The offline fake transport
tests only import/carry/refusal mechanics and do not evidence any of these.
