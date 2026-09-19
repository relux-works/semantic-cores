# TASK-260919-37146m before/after report

This report records the fresh repository delivery for exactly two selected
archive articles. The producer snapshot was based on source head
`4205d5fe8b4e6e394fbd19b78d94367116ccdd75` (the per-core skill merge).

## Delivery scope

The only rewritten article files in this delivery are:

- `articles/developer-writer/modular/modcon-announcements.md`
- `articles/developer-writer/modular/modcon-qualcomm.md`

This report is the task-scoped provenance artifact; it is not a third article.
No `CORE.md`, taxonomy, case, report, protocol, fixture, or unrelated core file
was changed.

## Deterministic archive selection

Source archive: `/Users/alexis/Downloads/blog-articles copy.zip`

Archive SHA-256:
`71e358581cd82f29132325715ac6a6219837e6221928c92e6cd6b28dd31927df`

The selector considers regular UTF-8 Markdown members below
`blog-articles copy/`, ignores `__MACOSX/` and other metadata, reads the first
publication-date marker in the first 12 lines, and sorts by publication date
descending followed by exact archive-relative path ascending. An undated member
gets the deterministic fallback date `0001-01-01` before the same path tie-break.

The archive scan found 683 regular Markdown members: 682 dated and one
fallback member, `modular/bring-your-own-pytorch-model.md`. The newest date was
a three-way tie on 2026-08-18; the path tie-break selected these two members in
order:

| Rank | Archive-relative member | Date | Language | Result |
| ---: | --- | --- | --- | --- |
| 1 | `modular/modcon-announcements.md` | 2026-08-18 | English (`en`) | selected |
| 2 | `modular/modcon-qualcomm.md` | 2026-08-18 | English (`en`) | selected |
| 3 | `modular/mojo-open-source.md` | 2026-08-18 | English (`en`) | excluded by rank |

The language is preserved: both source articles and both rewrites are English.
The archive has no language field for the `modular` directory; this
classification is based on the source prose and the absence of a translation
variant.

## Source and rewrite identity

The source artifacts were fetched from the accepted prior task
`TASK-260918-16wjnp` and independently compared with the selected ZIP members.
The rewrite artifacts were fetched from its accepted revision-4 resources and
then materialized under the tracked paths above. `cmp` returned zero for both
tracked/resource pairs.

| Article | Source bytes | Source SHA-256 | Tracked rewrite bytes | Tracked rewrite SHA-256 |
| --- | ---: | --- | ---: | --- |
| `modular/modcon-announcements.md` | 10,531 | `a0818288771479d9a57b4808a43cd8b6ffca7d32ff54a63f6017f38ab02faf9f` | 10,720 | `096fa42baad4d6c437c2d0edc6241b9eba69326c3b3579102f59b06ed43a8396` |
| `modular/modcon-qualcomm.md` | 27,613 | `fbf39f5f9eb1bc9872dc00f3c07b9e7d550b363f1ef5ce01031c4597aab319c0` | 21,895 | `89def0149ac42d1ce9558bee9f8ee5645dfa7741447433948463a38b3af1d29b` |

The protected runtime identities observed during validation were:

| File | SHA-256 |
| --- | --- |
| `cores/developer-writer/CORE.md` | `b18c730f59a351c1e364c45b9b6f2be0468d350a366ab58fea9db64ba281f8c0` |
| `cores/developer-writer/taxonomy.json` | `60392fc512680393413fe46ccaa7bc1087b37d15604f582c5647b5d8da40e895` |
| `docs/protocol.md` | `4ee2c2ea79d3a9888804a3f0f69f61daa8f6db1cc48bb22ac4f88110aab05d97` |

## Runtime context and authorization

The producer consumed `agents/skills/semantic-core-developer-writer/SKILL.md`
and `cores/developer-writer/CORE.md` as its writing runtime. The skill's
default-loading rule was followed. Taxonomy/cases/reports and sibling cores
were not loaded as writing guidance; prior task resources were read only for
the explicitly requested provenance and validation mapping.

The accepted producer identity in the prior rewrite resources is Codex
`gpt-5.6-luna` with reasoning `max`, authorized by the preceding task's owner
record. No live model request, credential read, API response, or live-model
output was used for this materialization. The isolated
`/tmp/TASK-260919-37146m-validation.Y7e78w/live-model-output` directory was
empty.

The current task assignment explicitly authorizes reviewer-only routing to
Claude `claude-opus-5` at reasoning `max`. The reviewer preflight admitted only
the pair `claude-opus-5:max`; context sharing was disabled and reviewer output
materialization was denied. The producer does not author the verdict. The
Change Request handoff must route the exact producer snapshot to that isolated
reviewer, whose task-scoped verdict must record model, effort, source head,
findings, and an accept-or-rework decision.

## Before/after comparison protocol

The comparison protocol is deliberately structural and source-bound:

1. Verify the ZIP with `unzip -tq` and verify its SHA-256.
2. Re-run the deterministic member selector and extract only the two selected
   members into isolated staging.
3. Compare each staged source byte-for-byte with the accepted source artifact
   and record source hashes, language, and selection rank.
4. Compare source and rewrite URL sets in both directions. A foreign URL or a
   missing source URL fails the check.
5. Extract fenced code blocks in order and compare fence headers and bodies
   byte-for-byte. The announcements article has 0 source/code blocks; the
   Qualcomm article has 3, all preserved exactly.
6. Apply the source-derived qualitative claim ledger and number-with-context
   ledger. The observed coverage is 16/16 and 2/2 for announcements, and 27/27
   and 9/9 for Qualcomm.
7. Check the developer-writer shape: concrete opening, early bounded question,
   progressive example or explicitly independent code situations, baseline to
   improvement to limitation, evidence labels, tradeoffs, proportional
   headings, and a concrete consequence close.
8. Run repository gates and verify the protected core/taxonomy/protocol hashes.
9. Verify that only the two requested article paths and this report are in the
   producer delta, then hand off the exact snapshot for reviewer-only review.

This protocol proves preservation of selected source structure, links, code,
and enumerated source-derived claims. It does not prove publisher claims are
true, reproduce proprietary benchmarks, establish generalization to other
workloads, infer intra-day publication order, or prove that every possible
paraphrase is semantically equivalent. The documented 144-vector statistical
comparison is **UNRUN** because `tools/comparison_report.py` is absent from
this checkout and no live output or substitute vectors were authorized.

## Invariant mapping

The eight developer-writer invariants are applied to each article as follows.

| Invariant | `modcon-announcements` | `modcon-qualcomm` |
| --- | --- | --- |
| 1. Concrete problem opening | Opens with the portability problem: another accelerator is not useful if the existing model, API, and serving path do not survive the hardware change. | Opens with the rewrite-cost problem before introducing the Cloud AI 100 bring-up. |
| 2. Bounded question and scope | States what the August 18 keynote announced and what the article means for source access, hosted serving, and wider hardware; explicitly excludes an independent benchmark/tutorial. | States that it covers the reported Cloud AI 100 path from compiler foundations through serving, not an independently reproduced benchmark. |
| 3. Progressive example | Uses MiniMax as the concrete workload that grows from managed serving to native MAX implementation and MSA kernel tuning; no source code exists in this article. | Labels each of the 3 independent code situations, gives expected behavior before each, and moves from dispatch to kernel to model serving. |
| 4. Baseline → improvement → edge | Moves from fragmented accelerator stacks to Mojo/Cloud/MAX, then states rollout and workload-fit limits. | Moves from GPU-oriented abstractions to NPU dispatch, then GPT-2 to Gemma 4, closing with conversion, memory, communication, and availability limits. |
| 5. Claim-adjacent evidence | Distinguishes keynote/vendor reports, customer examples, and Artificial Analysis references instead of presenting them as one proof type. | Keeps measurements, engine validation, implementation demonstrations, and product/vendor claims distinguishable beside the claims. |
| 6. Tradeoffs and boundaries | Separates source access, hosted serving, and ecosystem portability; says the announcement does not prove interchangeable behavior or equal performance. | Makes crouton conversion, VTCM/DMA movement, host-driven collectives, workload-dependent kernels, and unavailable raw benchmark detail explicit boundaries. |
| 7. Proportional headings | Uses six conceptual waypoints for a short announcement rather than one heading per bullet. | Uses stage and hardware waypoints for the longer walkthrough, with subsections only where the model path branches. |
| 8. Consequence close | Ends with a workload-based decision, but preserves the source-shaped closing CTA/link paragraph before the concrete decision paragraph; this is a deliberate, documented deviation from the strictest consequence-before-links reading. | Ends with the decision to reuse the common model/serving path while measuring crouton, memory movement, collective, and kernel costs for the target workload. |

The announcements closing-order deviation preserves the selected article's
links and technical CTA while keeping the concrete decision in the last prose
paragraph. It is disclosed rather than presented as full compliance.

## Claim, link, and code preservation

The announcements rewrite retains the five keynote announcements, Apache 2.0
licensing, Windows/WSL distinction, Cloud endpoint modes, ModelRun/OpenRouter
context, Artificial Analysis qualification, MiniMax/MSA workload, the reported
`more than 10x` engineering reduction, HTEC's TPU example, the Qualcomm joining
meaning, competing-hardware boundary, and San Francisco/livestream context.

The Qualcomm rewrite retains the Cloud AI 100 hardware model, 16-NSP/HVX/HMX/
VTCM/DDR/DMA details, QAIC/LLVM/DeviceContext behavior, the source-ordered
within-weeks GPT-2 timeline, GPT-2 baselines, 1.6x/6.7x measurements, Gemma 4
and `TP=4`, QCCL limits, MXFP6/int8 KV cache, speculative decoding, MoE
dimensions and routing, Dragonfly follow-up, native fp8/bf16 support, and all
three source code blocks. The article uses `matrix-multiplication` spelling in
one preserved timeline phrase; this is a formatting change, not a new claim.

## Mutant evidence inherited from the accepted rewrite validator

The accepted validator's negative-control run was replayed against the copied
rewrite artifacts and returned exit 0 after running 36 tests. Its 24 reviewer
mutants narrow the structural gate to the following properties. A survivor is
not treated as proof of semantic preservation; its bound is recorded.

| Mutant | What it narrows the gate to | Named test that fails the mutant | Result / bound |
| --- | --- | --- | --- |
| F | `1.6x slower` versus the cited baseline | `test_reviewer_mutant_F_initial_baseline_is_refused` | Killed; only initial-baseline direction is bound. |
| G | `6.7x the baseline` wording | `test_reviewer_mutant_G_optimized_baseline_is_refused` | Killed; only optimized-baseline phrasing is bound. |
| H | `TP=4` tensor parallelism | `test_reviewer_mutant_H_tensor_parallelism_is_refused` | Killed; not all sharding semantics. |
| I | `32 GB of RAM each` per-device qualifier | `test_reviewer_mutant_I_per_device_memory_is_refused` | Killed; not every memory statement. |
| J | both `under six months` occurrences | `test_reviewer_mutant_J_under_six_months_count_is_refused` | Killed; not all timeline claims. |
| K | typed-signature conversion paragraph | none; `test_reviewer_mutant_K_typed_signature_paragraph_survives` records survival | Survivor; whole-paragraph deletion is outside the ledger. |
| L | first paged flash-attention attribution | `test_reviewer_mutant_L_flash_attention_order_is_refused` | Killed; surrounding implementation detail is not bound. |
| M | roughly 60 GB weights figure | `test_reviewer_mutant_M_weights_size_is_refused` | Killed; only this source number/context pair. |
| N | speculative-decoding three-token window | `test_reviewer_mutant_N_speculative_window_is_refused` | Killed; not speculative quality. |
| O | both Apache 2.0 occurrences | `test_reviewer_mutant_O_apache_occurrence_is_refused` | Killed; not legal interpretation. |
| P | within-weeks event order and GPT-2 actor | `test_reviewer_mutant_P_within_weeks_is_refused` | Killed; not elapsed-time precision. |
| Q | competing-hardware clause | `test_reviewer_mutant_Q_competing_hardware_is_refused` | Killed; not all ecosystem positioning. |
| R1 | positive standard-library/GPU mapping polarity | none; `test_reviewer_mutant_R1_hardware_mapping_negation_survives` records survival | Survivor; marker sees nouns/proximity, not negation. |
| R2 | distance between within-weeks event and GPT-2 | none; `test_reviewer_mutant_R2_timeline_distance_survives` records survival | Survivor; order window is not elapsed-time precision. |
| R3 | unified-memory comparison direction | none; `test_reviewer_mutant_R3_memory_comparison_survives` records survival | Survivor; marker sees the phrase, not comparison direction. |
| R5 | HVX vector role versus HMX | `test_reviewer_mutant_R5_hvx_hmx_role_swap_is_refused` | Killed; not every hardware role. |
| R6 | cores/threads versus grids/blocks dispatch contrast | none; `test_reviewer_mutant_R6_dispatch_model_inversion_survives` records survival | Survivor; direction is not source-bound by this marker. |
| R7 | KV-cache fit polarity at one SoC | none; `test_reviewer_mutant_R7_kv_fit_inversion_survives` records survival | Survivor; another `does not fit` site remains. |
| R8 | host-driven versus device-initiated collectives | none; `test_reviewer_mutant_R8_collective_direction_survives` records survival | Survivor; communication polarity is not fully bound. |
| R10 | `without significant accuracy loss` polarity | `test_reviewer_mutant_R10_accuracy_loss_is_refused` | Killed; only this KV-cache result. |
| R12 | shared versus dedicated Cloud endpoint roles | none; `test_reviewer_mutant_R12_cloud_mode_swap_survives` records survival | Survivor; endpoint-role mapping is not fully bound. |
| R13 | HTEC's supporting role | none; `test_reviewer_mutant_R13_htec_role_survives` records survival | Survivor; facts are bound, attribution is not. |
| R15 | MiniMax optimization-path paragraph | none; `test_reviewer_mutant_R15_minimax_optimization_paragraph_survives` records survival | Survivor; no paragraph-level completeness marker. |
| R16 | HMX GEMM-kernel sentence | none; `test_reviewer_mutant_R16_hmx_kernel_sentence_survives` records survival | Survivor; HMX remains named elsewhere. |

Observed result: 13 killed and 11 survivors. The validator's measured bound is
structural/source-marker preservation, not semantic truth, polarity, comparison
direction, or complete paragraph coverage.

## Validation evidence

Each command was run as a standalone process; exits below are the actual exits.

| Command | Exit | Result |
| --- | ---: | --- |
| `unzip -tq '/Users/alexis/Downloads/blog-articles copy.zip'` | 0 | Archive integrity passed. |
| Independent ZIP selector scan | 0 | 683 Markdown / 682 dated / 1 fallback; selected paths and tie-break above. |
| Clean-worktree offline validator against ZIP staging and accepted rewrites | 0 | Exactly two rewrites; URLs/code preserved; ledgers 16/16 and 27/27; number contexts 2/2 and 9/9. |
| Post-materialization offline validator without the clean-tree assertion | 0 | The two tracked article bytes passed the same source, URL, code, ledger, heading, evidence, and isolation checks. |
| `python3 /tmp/TASK-260919-37146m-validation.Y7e78w/output/TASK-260918-16wjnp_offline_validator_tests.py` | 0 | 36 negative-control and reviewer-mutant tests passed. |
| `cmp` for each tracked article versus its accepted rewrite resource | 0 | Both byte comparisons passed. |
| `python3 tools/verify_fixtures.py fixtures/blog` | 0 | 14 pinned fixtures verified. |
| `python3 tools/gate_runtime_plane.py cores/developer-writer/CORE.md` | 0 | Runtime plane clean. |
| `python3 tools/validate_cases.py cores/developer-writer/cases` | 0 | 22 case files validated. |
| `python3 tools/resolver.py cores/developer-writer` | 0 | Runtime coverage 8/8; positive controls 8/8; negative controls 8/8. |
| `python3 -m json.tool cores/developer-writer/taxonomy.json >/dev/null` | 0 | Taxonomy parses; hash unchanged. |
| `python3 -m unittest discover -s tests` | 0 | 87 tests passed in 30.307s. |
| `git diff --check` | 0 | No whitespace errors. |

The validator's clean-worktree identity check ran before materialization; the
post-materialization run intentionally omitted only that cleanliness assertion
because the three expected delivery files are now uncommitted. Protected-file
hash checks, repository gates, the full test suite, and the exact article
identity comparisons all pass.

## Review and Change Request handoff

The producer will use:

```text
task-board handoff TASK-260919-37146m --role developer
```

This publishes a Change Request for the exact producer snapshot and moves the
task to `to-review`. The handoff is a routing trigger, not a producer-authored
acceptance. The separate reviewer must use Claude `claude-opus-5` at `max`,
review only this snapshot, remain isolated from producer context, and attach a
fresh task-scoped verdict naming the source head, model, effort, findings, and
accept-or-rework result. No live reviewer verdict is claimed in this producer
report.
