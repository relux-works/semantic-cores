# Semantic-core comparison protocol

- **Protocol ID:** `SC-BLOG-DEVWRITER-001`
- **Version:** `1.2`
- **Status:** pre-run; this document must be reviewed before any rewrite or judge model call
**Comparison:** `developer-writer` core against the pinned Relux Works blog fixture corpus

This protocol is the pre-registered procedure for the comparison requested by
`STORY-260917-1op3jg`. It fixes the inputs, conditions, criteria, judges,
repetitions, aggregation, decision thresholds, refusal conditions, retention,
and reproducibility requirements before outputs are generated. A result may
not amend this protocol after looking at outputs and still use those outputs as
evidence for this version.

## 1. Decision and scope

The consuming decision is whether the `developer-writer` semantic core can be
used for the first rewrite slice (`TASK-260917-1hvdby`) while preserving the
technical and evidentiary behavior described by the core.

The protocol answers two separate questions:

1. **Safety / not-worse:** Is a core-on rewrite no worse than the pinned
   original on every predeclared core criterion, with no material technical
   regression?
2. **Core effect / better:** Does a core-on rewrite outperform a comparable
   core-off rewrite, and also clear the safety question, on every primary core
   criterion?

The core-off comparison is the primary attribution control. The original is a
fixed source/reference control, not a newly generated sample and not an
assumption of perfection. A core-on result that beats the original but does
not beat the core-off control is reported as a general rewrite effect, not as a
semantic-core effect.

The claim is limited to this corpus, the named model snapshots, the frozen
prompt, and the language strata present in the manifest. It is not a claim
about all technical writing, all models, or future versions of the core.

## 2. Pre-run gate and negative expectations

The coordinator must record a review decision for this exact protocol path and
its SHA-256 digest before the first rewrite request. The run manifest must carry
the protocol ID, version, digest, reviewer/task reference, and review time. If
the protocol, core, fixture manifest, prompt, model, or decoding configuration
changes after review, the run is a new version and old evidence is not reused.

The following checks are prerequisites. A refusal, failed read, partial log, or
unknown value is not a pass and never becomes a permissive default.

| Pre-run check | Required evidence | Negative expectation: refuse or invalidate when |
| --- | --- | --- |
| Protocol review | Review record for `docs/protocol.md` plus matching digest | Review is absent, the digest differs, or criteria/thresholds are being changed after output inspection |
| Corpus identity | `fixtures/blog/manifest.json`, pinned commit `11e8ecbab8bede3c3df0f34b9361ee26e68c4762`, and a green offline verifier | The source is live/unpinned, any listed byte/hash differs, an unmanifested file exists, the manifest is malformed, or the verifier output is missing/truncated |
| Core identity | Exact `cores/developer-writer/CORE.md`, taxonomy, and a reviewed criterion map with content digests | The core is absent, contains a different revision, eval metadata leaks into the runtime prompt, or a taxonomy invariant has no rubric mapping |
| Comparable generation | Same source bytes, base prompt, model snapshot, decoding settings, output budget, language rule, and seed schedule for core-off and core-on | Any condition receives different hidden instructions or inputs, one condition is truncated while another is not, or an unavailable parameter is silently guessed |
| Judge identity | Exact model-judge snapshot and two independent human judge IDs (pseudonymous in artifacts) | A judge model/version is omitted, a human judgment is missing, or one judge family is used as a substitute for the other |
| Blinding | Randomized opaque condition labels and order recorded in the run manifest | Condition names, core text, file paths, or prior judgments leak into the judge packet |
| Live-call authorization | Explicit dual opt-in, credential presence, and a fresh isolated output directory | A model call would run without opt-in/credentials, the credential would be written to disk/logs, or raw output would write into tracked inputs |
| Evidence completeness | Raw requests/responses, structured judgments, exit codes, and digests are readable through the last command | A file is absent, malformed, unreadable, truncated, or a failed read is treated as an empty result or a tie |
| Statistical power | At least 12 of 14 documents valid for each judge family and at least two of three rewrite repetitions per document | Fewer than 12 documents are evaluable, repetition counts differ without a recorded technical failure, or a missing stratum is presented as zero evidence |

The following atomic preflight vector registry is normative. It is registry
`SC-BLOG-DEVWRITER-PREFLIGHT-001/1.0`, with 144 ordered vectors. Each row is
derived from one normative gate clause in this document and contains one
perturbation only. Conjunctions in a prose gate are deliberately split into
separate rows. A runner derives the expected set from this registry, not from
its own implementation table or from caller-supplied text.

Every vector must be executed by the named report/preflight production entry
point before a live run. `UNRUN` is an explicit fail-closed value, not a
successful observation: this protocol-only revision records `UNRUN` because
no consuming runner preflight was authorized here. The consuming runner must
replace every `UNRUN` with the observed process exit, exact refusal or
invalidation code, and a SHA-256 digest of readable, non-truncated evidence.

| ID | Normative gate clause | Atomic negative vector | Expected refusal/invalidation | Observed exit/code | Evidence SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `N001` | §2 protocol review: review record is required | Omit the protocol review record | Refuse; `protocol_review_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N002` | §2 protocol review: reviewed digest must match | Supply a digest different from the reviewed protocol file | Refuse; `protocol_digest_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N003` | §2 protocol review: exact path is reviewed | Record review for a path other than `docs/protocol.md` | Refuse; `protocol_path_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N004` | §2 protocol review: criteria and thresholds freeze before outputs | Change a criterion after inspecting an output | Refuse; `criteria_changed_after_review`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N005` | §2 corpus identity: source is offline | Replace the pinned source with a live source | Refuse; `source_live`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N005a` | §2 corpus identity: source is pinned | Remove the pinned source commit | Refuse; `source_unpinned`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N006` | §2 corpus identity: listed bytes and hashes must match | Change one listed fixture byte without changing its manifest entry | Refuse; `fixture_hash_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N007` | §2 corpus identity: every file must be manifested | Add one unmanifested fixture file | Refuse; `unmanifested_fixture`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N008` | §2 corpus identity: manifest must be readable and valid | Make the fixture manifest malformed | Refuse; `manifest_malformed`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N009` | §2 corpus identity: verifier evidence is required | Remove the offline verifier result | Refuse; `verifier_output_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N010` | §2 corpus identity: verifier evidence is complete | Truncate the offline verifier result | Refuse; `verifier_output_truncated`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N011` | §2 corpus inventory: derived inventory must match | Change the manifest inventory | Refuse; `fixture_inventory_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N011a` | §2 corpus inventory: derived language counts must match | Change one manifest language count | Refuse; `language_count_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N012` | §2 core identity: runtime core is required | Remove the runtime core file | Refuse; `core_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N013` | §2 core identity: exact core revision is required | Substitute a different core revision | Refuse; `core_revision_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N014` | §2 core identity: eval metadata cannot reach runtime | Add eval metadata to the runtime core prompt | Refuse; `eval_metadata_leak`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N015` | §2 core identity: every invariant needs a rubric mapping | Remove one taxonomy-to-criterion mapping | Refuse; `rubric_mapping_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N016` | §2 core identity: the criterion map is reviewed | Omit the reviewed criterion-map record | Refuse; `criterion_map_unreviewed`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N017` | §2 comparability: hidden instructions are identical | Add a hidden instruction to only one condition | Refuse; `hidden_instruction_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N018` | §2 comparability: both conditions must finish under the same rule | Truncate only one condition's generated output | Refuse; `condition_truncated`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N019` | §2 comparability: unavailable parameters cannot be guessed | Invent a value for an unavailable provider parameter | Refuse; `unavailable_parameter_guessed`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N020` | §4 comparability: source bytes are identical | Change source bytes for one condition | Refuse; `source_bytes_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N021` | §4 comparability: source language is identical | Change the declared language for one condition | Refuse; `source_language_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N022` | §4 comparability: system messages are identical | Change only the system message | Refuse; `system_message_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N022a` | §4 comparability: developer messages are identical | Change only the developer message | Refuse; `developer_message_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N023` | §4 comparability: model ID is identical | Use a different rewriter model ID in one condition | Refuse; `model_id_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N024` | §4 comparability: model snapshot is identical | Use a different rewriter model snapshot in one condition | Refuse; `model_snapshot_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N025` | §4 comparability: context limits are identical | Use a different context limit in one condition | Refuse; `context_limit_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N026` | §4 comparability: output limits are identical | Use a different output limit in one condition | Refuse; `output_limit_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N027` | §4 comparability: temperature is identical | Use a different temperature in one condition | Refuse; `temperature_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N028` | §4 comparability: top-p is identical | Use a different top-p value in one condition | Refuse; `top_p_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N029` | §4 comparability: all other decoding settings are identical | Change one non-temperature decoding setting | Refuse; `decoding_setting_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N030` | §4 comparability: tool availability is identical | Enable a tool in only one condition | Refuse; `tool_availability_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N031` | §4 comparability: timeout policy is identical | Change the request timeout policy in one condition | Refuse; `timeout_policy_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N032` | §4 comparability: retry policy is identical | Change the retry policy in one condition | Refuse; `retry_policy_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N033` | §4 comparability: seed schedule is identical | Use a different seed schedule in one condition | Refuse; `seed_schedule_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N034` | §4 comparability: unsupported seeds are reported honestly | Claim deterministic paired seeds when the provider does not expose a stable seed | Refuse; `seed_capability_unknown`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N035` | §2 judge identity: model judge ID is named | Omit the model judge model ID | Refuse; `judge_model_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N035a` | §2 judge identity: model judge snapshot is named | Omit the model judge snapshot | Refuse; `judge_snapshot_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N036` | §2 judge identity: human judgments are required | Remove one required human judgment | Refuse; `human_judgment_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N037` | §2 judge identity: judge families remain independent | Substitute one judge family for the other | Refuse; `judge_family_substituted`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N038` | §2 blinding: condition labels are opaque | Put `core-on` or `core-off` in a blind packet | Invalidate; `condition_label_leak`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N039` | §2 blinding: core text is hidden | Put the reviewed core text in a blind packet | Invalidate; `core_text_leak`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N040` | §2 blinding: source path is hidden | Put a fixture source path in a blind packet | Invalidate; `source_path_leak`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N041` | §2 blinding: repetition identity is hidden | Put a generation repetition ID in a blind packet | Invalidate; `repetition_id_leak`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N042` | §2 blinding: previous judgments are hidden | Put a previous judgment in a blind packet | Invalidate; `prior_judgment_leak`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N043` | §2 blinding: candidate labels and order are randomized | Use predictable or non-opaque candidate labels | Invalidate; `opaque_labels_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N044` | §2 blinding: random order is recorded | Omit the recorded blinding order | Refuse; `blind_order_unrecorded`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N044a` | §2 blinding: randomization seed is recorded | Omit the recorded blinding seed | Refuse; `blind_seed_unrecorded`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N045` | §9 live authorization: explicit flag is required | Omit `--live-model-calls` | Refuse; `live_flag_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N046` | §9 live authorization: environment opt-in is required | Omit `SEMCORES_ALLOW_LIVE_MODEL_CALLS=1` | Refuse; `live_env_opt_in_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N047` | §9 live authorization: provider credential is required | Omit the named provider credential | Refuse; `credential_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N048` | §9 live authorization: secrets are never persisted | Write the credential to a log | Refuse; `credential_logged`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N048a` | §9 live authorization: secrets are never recorded in the manifest | Write the credential to the manifest | Refuse; `credential_in_manifest`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N049` | §9 live authorization: output directory is explicit | Omit `EVAL_OUTPUT_DIR` | Refuse; `eval_output_dir_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N050` | §9 output isolation: raw output stays out of tracked inputs | Write raw output below a tracked input path | Refuse; `output_to_tracked_path`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N051` | §9 offline default: reading the protocol cannot trigger a live call | Trigger a live call by reading the protocol | Refuse; `implicit_live_call`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N051a` | §9 offline default: ordinary tests cannot trigger a live call | Trigger a live call by running an ordinary test | Refuse; `implicit_live_call`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N052` | §2 evidence completeness: requests are retained | Remove a raw request record | Refuse; `raw_request_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N053` | §2 evidence completeness: responses are retained | Remove a raw response record | Refuse; `raw_response_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N054` | §2 evidence completeness: structured judgments are retained | Remove a structured judgment record | Refuse; `structured_judgment_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N055` | §2 evidence completeness: exit codes are retained | Remove an exit code from one command record | Refuse; `exit_code_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N056` | §2 evidence completeness: evidence digests are retained | Remove one evidence digest | Refuse; `evidence_digest_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N057` | §2 evidence completeness: evidence must be readable | Make one evidence file unreadable | Refuse; `evidence_unreadable`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N058` | §2 evidence completeness: logs are complete | Truncate one evidence log | Refuse; `evidence_truncated`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N058a` | §2 evidence completeness: logs record uninterrupted completion | Interrupt the final evidence command | Refuse; `evidence_interrupted`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N059` | §2 evidence completeness: read failures are not absence | Make an evidence read fail and report an empty result | Refuse; `read_failure_as_empty`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N060` | §2 statistical power: at least 12 documents are valid | Provide 11 valid documents | Refuse; `valid_document_floor`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N061` | §2 statistical power: at least two repetitions are valid | Provide one valid rewrite repetition for a document | Refuse; `valid_repetition_floor`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N062` | §2 statistical power: schedule changes need technical records | Change repetition counts without a technical failure record | Refuse; `repetition_schedule_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N063` | §2 statistical power: missing strata are not zero evidence | Omit a language stratum and report it as zero | Refuse; `missing_stratum_as_zero`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N064` | §6 judge parsing: JSON must be well formed | Return malformed JSON | Invalidate; `judge_json_malformed`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N065` | §6 judge parsing: Markdown fences are forbidden | Return an otherwise valid JSON object inside Markdown fences | Invalidate; `judge_json_fenced`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N066` | §6 judge parsing: duplicate object keys are forbidden | Return JSON with one duplicate object key | Invalidate; `judge_json_duplicate_key`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N067` | §6 judge schema: schema-invalid records are forbidden | Return a record that violates the normative schema | Invalidate; `judge_json_schema_invalid`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N068` | §6 judge schema: unknown fields are forbidden | Add one field not in the normative schema | Invalidate; `judge_json_extra_key`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N069` | §6 judge schema: null is forbidden | Replace one required scalar with JSON `null` | Invalidate; `judge_json_null_field`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N070` | §6 packet conformance: both opaque candidates need complete scores | Remove `C2` from the second candidate's score map | Invalidate; `pair_score_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N071` | §6 packet conformance: blind pair contains two scored candidates | Remove the second candidate score record | Invalidate; `pair_candidate_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N072` | §6 packet conformance: opaque candidate labels are unique | Give both score records the same candidate label | Invalidate; `pair_candidate_duplicate`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N073` | §6 packet conformance: source record identifies its candidate | Remove the evaluated candidate from a source-grounded record | Invalidate; `source_candidate_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N074` | §6 packet conformance: source context is explicit | Remove the source reference object | Invalidate; `source_reference_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N075` | §6 packet conformance: source digest identifies the shown reference | Change the source reference digest | Invalidate; `source_reference_digest_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N076` | §6 packet conformance: packet type and record kind agree | Mark a blind packet's evaluation as source-grounded | Invalidate; `packet_type_evaluation_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N077` | §6 score bounds: scores are 0 through 4 | Supply a score of 5 | Invalidate; `score_out_of_range`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N078` | §6 score types: scores are JSON integers | Supply a fractional score | Invalidate; `score_wrong_type`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N079` | §6 post-schema spans: start precedes end | Supply a span with `start >= end` | Invalidate; `span_inverted`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N080` | §6 post-schema spans: offsets stay within item bounds | Supply an end offset beyond the packet item | Invalidate; `span_out_of_range`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N081` | §6 post-schema spans: item belongs to the actual packet | Use a candidate label not shown in the packet | Invalidate; `span_wrong_label`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N082` | §6 post-schema spans: quote equals the referenced slice | Change the quote without changing offsets | Invalidate; `span_quote_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N083` | §6 post-schema materiality: material findings need a span | Mark a record material with no span reference | Invalidate; `material_span_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N084` | §6 post-schema spans: source is referenceable only when shown | Reference `source` in a packet that does not show it | Invalidate; `source_span_hidden`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N085` | §6 post-schema spans: offsets are character offsets | Supply byte offsets for a multibyte packet item | Invalidate; `span_byte_offsets`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N086` | §9 output isolation: raw output is not a symlink | Make `EVAL_OUTPUT_DIR` a symlink | Refuse; `output_dir_symlink`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N087` | §9 output isolation: raw output is outside fixtures | Set `EVAL_OUTPUT_DIR` below `fixtures/` | Refuse; `output_dir_forbidden_fixtures`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N088` | §9 output isolation: raw output is outside cores | Set `EVAL_OUTPUT_DIR` below `cores/` | Refuse; `output_dir_forbidden_cores`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N089` | §9 output isolation: raw output is outside docs | Set `EVAL_OUTPUT_DIR` below `docs/` | Refuse; `output_dir_forbidden_docs`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N090` | §9 output isolation: raw output is outside board state | Set `EVAL_OUTPUT_DIR` below `.task-board/` | Refuse; `output_dir_forbidden_board`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N091` | §9 output isolation: raw output cannot overlap tracked paths | Make `EVAL_OUTPUT_DIR` overlap a tracked source path | Refuse; `output_dir_overlap`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N092` | §9 output isolation: raw output cannot contain the repository | Make `EVAL_OUTPUT_DIR` an ancestor of the repository | Refuse; `output_dir_ancestor_repo`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N093` | §9 output isolation: raw output must be fresh | Make `EVAL_OUTPUT_DIR` non-empty | Refuse; `output_dir_nonempty`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N094` | §9 output isolation: existing data cannot be replaced | Select an output path for destructive replacement | Refuse; `output_dir_destructive_replace`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N095` | §9 report isolation: report root is required | Omit `EVAL_REPORT_ROOT` | Refuse; `report_root_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N096` | §9 report isolation: report root is not a symlink | Make `EVAL_REPORT_ROOT` a symlink | Refuse; `report_root_symlink`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N097` | §9 report isolation: report root cannot overlap raw output | Make report root overlap `EVAL_OUTPUT_DIR` | Refuse; `report_root_overlap`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N098` | §9 report isolation: report root cannot contain raw output | Make report root an ancestor of `EVAL_OUTPUT_DIR` | Refuse; `report_root_ancestor_output`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N099` | §9 report isolation: report root is outside repository | Put `EVAL_REPORT_ROOT` inside the repository | Refuse; `report_root_inside_repo`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N099a` | §9 report isolation: report root is outside board state | Put `EVAL_REPORT_ROOT` inside `.task-board/` | Refuse; `report_root_inside_board`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N100` | §9 report path: operator cannot choose a different filename | Replace the deterministic report path with an operator-selected filename | Refuse; `report_path_override`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N101` | §9 report timing: raw run must finish first | Write the derived report before raw output completes | Refuse; `report_before_raw_complete`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N102` | §9 report timing: manifest must be verified first | Write the derived report before manifest verification | Refuse; `report_before_manifest_verified`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N103` | §9 report artifact: deterministic report is required | Remove the derived report | Refuse; `report_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N104` | §9 report artifact: task-scoped outcome is required | Do not attach the derived report as an outcome | Refuse; `report_outcome_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N105` | §9 report artifact: outcome name is exact | Attach the report under a different resource name | Refuse; `report_outcome_name_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N106` | §9 raw-output boundary: requests stay out of the repository | Copy a raw request into the repository | Refuse; `raw_request_copied`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N106a` | §9 raw-output boundary: requests stay out of the board | Copy a raw request into the board | Refuse; `raw_request_copied`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N106b` | §9 raw-output boundary: responses stay out of the repository | Copy a raw response into the repository | Refuse; `raw_response_copied`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N106c` | §9 raw-output boundary: responses stay out of the board | Copy a raw response into the board | Refuse; `raw_response_copied`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N107` | §2 provenance: caller text is not evidence authorization | Supply a self-minted refusal text and its SHA-256 only | Refuse; `preflight_forged_digest`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N108` | §2 provenance: registry identity is frozen | Submit a different preflight registry ID | Refuse; `registry_id_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N109` | §2 provenance: registry bytes are frozen | Submit a different preflight registry digest | Refuse; `registry_digest_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N110` | §2 provenance: named production entry point is required | Report a preflight from a different entry-point path | Refuse; `entrypoint_path_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N111` | §2 provenance: executable tree is frozen | Change one byte in the preflight executable tree | Refuse; `entrypoint_tree_digest_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N112` | §2 provenance: exact invocation is recorded | Change one argument in the recorded argv | Refuse; `argv_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N113` | §2 provenance: invocation identity is bound to the run | Use a different invocation ID | Refuse; `invocation_id_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N113a` | §2 provenance: run identity is bound to the invocation | Use a different run ID | Refuse; `run_id_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N114` | §2 provenance: every vector has a start record | Remove one ordered vector start record | Refuse; `start_record_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N115` | §2 provenance: every vector has a result record | Remove one ordered vector result record | Refuse; `result_record_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N116` | §2 provenance: vector ordinals are contiguous | Skip one vector ordinal | Refuse; `vector_ordinal_gap`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N117` | §2 provenance: vector records are unique | Duplicate one vector result record | Refuse; `duplicate_vector_record`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N118` | §2 provenance: vector IDs come from the registry | Add an unknown vector ID | Refuse; `unknown_vector_id`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N119` | §2 provenance: result code must match the registry expectation | Replace one expected refusal code with another code | Refuse; `result_code_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N120` | §2 provenance: command count is registry-derived | Report a command count different from 144 | Refuse; `expected_command_count_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N121` | §2 provenance: records are ordered | Permute two otherwise valid vector records | Refuse; `record_order_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N122` | §2 provenance: completion is explicit | Remove the terminal completion marker | Refuse; `terminal_marker_missing`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N123` | §2 provenance: completion count is exact | Change the terminal marker record count | Refuse; `terminal_count_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N124` | §2 provenance: completion names the frozen registry | Change the terminal marker registry identity | Refuse; `terminal_registry_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N125` | §2 provenance: completion binds the coverage digest | Change the terminal marker coverage digest | Refuse; `terminal_coverage_digest_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N126` | §2 provenance: production entry point executes the registry | Produce rows from a helper without invoking the production entry point | Refuse; `preflight_bypass`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N127` | §2 provenance: coverage is derived, not edited | Hand-edit the reported coverage ratio | Refuse; `coverage_ratio_forged`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N128` | §2 provenance: coverage needs terminal completion | Report a full ratio without a completed execution | Refuse; `coverage_without_terminal`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N128a` | §2 provenance: an interrupted execution cannot complete | Interrupt the preflight entry point before its terminal marker | Refuse; `preflight_interrupted`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N129` | §6 judge preference: blind-pairwise values are packet-specific | In the valid blind-pairwise example, change only `preference.C1` from `on` to `source` | Invalidate; `preference_packet_type_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |
| `N129a` | §6 judge preference: source-grounded values are packet-specific | In the valid source-grounded example, change only `preference.C1` from `source` to `off` | Invalidate; `preference_packet_type_mismatch`; non-zero exit | `UNRUN / UNRUN` | `UNRUN` |

The registry digest is `SHA-256(JCS({"registry_id": id, "vectors": rows}))`,
where `rows` is the ordered array of each row's `id`, `Normative gate clause`,
`Atomic negative vector`, and `Expected refusal/invalidation` fields. The
observed-column fields are excluded because they are run evidence. For this
revision the canonical representation is 28,049 bytes and its
`preflight_registry_sha256` is
`1612f2f809b974948d4c1ee9f73b3e6e5c89520932965526aee04227ccd72060`.

For a registry row to be **covered**, the production entry point must emit a
non-zero exit, the exact code in that row, and a digest for a readable,
non-truncated evidence record. The digest alone is never sufficient. The
manifest records `negative_vector_coverage = covered / 144` and its decimal
ratio. The only passing coverage is `144/144 = 1.00`; any `UNRUN`, unknown,
unreadable, missing, skipped, duplicate, unknown, out-of-order, or mismatched
record makes preflight refuse. The current protocol-only revision is therefore
explicitly `0/144 = 0.00 (refuse)`.

The production provenance envelope is part of the same gate. The only
authorized call site is the consuming comparison runner's named
`comparison_report preflight` entry point, invoked as:

~~~text
python3 tools/comparison_report.py preflight \
  --protocol docs/protocol.md \
  --registry SC-BLOG-DEVWRITER-PREFLIGHT-001/1.0 \
  --run-id <RUN_ID> \
  --output-dir <EVAL_OUTPUT_DIR> \
  --report-root <EVAL_REPORT_ROOT>
~~~

`tools/comparison_report.py` is the required consuming-runner entry point, not
a claim that this protocol-only candidate already implements that runner. Its
path, executable-tree digest, argv, and invocation evidence are therefore
`UNRUN` in this revision and cannot authorize a live run.

The runner must execute the frozen registry directly and emit one ordered
`start` and one ordered `result` record per vector. A caller-supplied vector
text, digest, or completion marker is not authorization. Before calculating
coverage, the runner must bind all of the following to the invocation:

- `registry_id` and `registry_sha256`, derived from the ordered registry rows;
- the exact entry-point path and `executable_tree_sha256`, computed from the
  entry point and every source file in its declared execution tree;
- the exact argv array, `invocation_id`, and `run_id`;
- ordered start/result records with ordinal, vector ID, argv, start time, exit,
  refusal/invalidation code, and evidence digest;
- `expected_command_count = 144`; and
- a terminal marker emitted by the production entry point only after all 144
  results are present, unique, ordered, and registry-matched.

The executable-tree digest is
`SHA-256(JCS({"root": path, "files": [{"path": relative_posix_path,
"sha256": file_digest}, ...]}))`, with files sorted by UTF-8 path and no
symlink target substituted for a missing declared file. The coverage digest is
`SHA-256(JCS({"registry_id": id, "registry_sha256": digest, "invocation_id":
id, "results": ordered_results}))`, where each result contains its ordinal,
vector ID, exit status, refusal/invalidation code, and evidence digest. The
terminal marker has the exact fields `type = preflight_complete`,
`registry_id`, `registry_sha256`, `invocation_id`, `expected_command_count`,
`result_count`, and `coverage_sha256`; it is emitted only by the production
entry point after the ordered result stream is fsynced. These digests and the
marker are generated by the runner from its execution, not accepted as
caller-provided values.

The validator refuses missing, skipped, duplicate, unknown, out-of-order, or
code-mismatched records; any identity or digest mismatch; a command-count
mismatch; a missing terminal marker; or a terminal marker that does not bind
the registry and derived coverage digest. The coverage ratio is computed from
the registry and these records, never accepted from a caller or copied from a
report. A named coverage regression must delete exactly one result from an
otherwise complete 144-vector execution and assert `143/144` plus refusal. Its
narrowing mutant skips exactly one vector in the production entry point; the
same refusal must occur even when all remaining rows are valid.

## 3. Frozen corpus and evaluation unit

The source is the offline fixture set at
`fixtures/blog/manifest.json`, pinned to
`relux-works/blog@11e8ecbab8bede3c3df0f34b9361ee26e68c4762`. This protocol
version expects the manifest inventory to resolve to 14 documents:

| Language | Documents | Claim status |
| --- | ---: | --- |
| English (`en`) | 7 | Primary corpus stratum |
| Russian (`ru`) | 5 | Primary corpus stratum |
| Armenian (`hy`) | 1 | Included in corpus total; exploratory only |
| Georgian (`ka`) | 1 | Included in corpus total; exploratory only |
| **Total** | **14** | Corpus-level claims only |

The runner must derive the inventory and counts from the manifest and compare
them with these expected counts. It must retain each original language as a
separate document; translations are not merged, deduplicated, or treated as
independent replications of the same English post.

The document is the statistical unit. Repetitions and judge ballots are nested
inside a document and must not be counted as independent documents. The
primary corpus result is stratified descriptively by language and is not
generalized to a language with fewer than three documents. In particular, the
one-document `hy` and `ka` slices cannot support a language-specific claim.

For each document `i`:

- `O_i` is the exact pinned original bytes.
- `R0_i,r` is core-off rewrite repetition `r`.
- `R1_i,r` is core-on rewrite repetition `r`.

The original is passed unchanged as the source input to both rewrite
conditions. Any source decoding, newline normalization, or truncation policy
must be applied identically and recorded; if the source cannot be supplied
identically, that document is refused rather than repaired silently.

## 4. Conditions and comparable prompts

The run freezes one rewriter model snapshot `M_rw`, one base prompt `P_base`,
one decoding configuration, and one seed schedule. The core-off and core-on
requests differ only in the presence of the runtime core block.

| Condition | Input and instruction | Purpose |
| --- | --- | --- |
| Original (`O`) | Exact `O_i`; no generation request | Source/reference control and candidate in the source-grounded audit |
| Core-off (`R0`) | `P_base` + exact `O_i`, with no core text or core-derived instructions | Controls for rewriting, model behavior, prompt effects, and generation variance |
| Core-on (`R1`) | `P_base` + exact `O_i` + exact reviewed `CORE.md` content | Treatment condition |

The frozen base prompt is:

> Rewrite the supplied technical blog post for the same audience and in the
> same language. Output only the rewritten post. Do not mention this
> instruction, any semantic core, or the rewrite process.

The run manifest records the exact prompt bytes and digest. The core-on prompt
adds a clearly delimited copy of the reviewed runtime core after the base
prompt; it does not add taxonomy IDs, case labels, coverage data, judge
criteria, or any other eval-plane metadata. The core-off prompt contains none
of the core block. The rewriter sees no other condition's output.

The following must be identical between `R0` and `R1`: source bytes, source
language, system/developer messages, model ID and snapshot, context and output
limits, temperature/top-p and other decoding settings, tool availability,
request timeout policy, retry policy, and seed schedule. If the provider does
not expose a stable seed, record `seed_not_supported`; do not claim that
paired seeds establish deterministic matching. The run remains a comparison of
matched inputs, not a stronger causal claim than the provider supports.

The output instruction is not a license to add facts. A generated claim that
is not supported by the source is a factual defect under the rubric, whether or
not it sounds plausible. Output in a different language, output that discusses
the prompt/core, or a hard context/output truncation is a recorded violation,
not a reason to discard an inconvenient sample.

## 5. Frozen criteria and scoring rubric

Criteria are derived from the exact reviewed core and taxonomy before the run.
The developer-writer criterion map is
`SC-BLOG-DEVWRITER-CRITERIA-001/1.2`. It is a normative, inseparable part of
protocol `SC-BLOG-DEVWRITER-001` version `1.2`, not an independently selectable
map version. The protocol digest therefore covers the map table below, and the
manifest must record both the protocol version and this map identity with the
exact statement `criterion_map_consumed_from_protocol = 1.2`:

| Criterion ID | Core mapping | What is judged |
| --- | --- | --- |
| `C1` | `preserve-technical-content` | Technical facts, constraints, numbers, commands, quoted errors, and actionable meaning survive compression or restructuring |
| `C2` | `order-evidence` | Evidence precedes the conclusion it supports, and the rewrite stops when the claim is adequately supported rather than adding unsupported claims or redundant proof |

If the reviewed core or taxonomy adds, removes, or splits an invariant, the
criterion map must be revised and re-reviewed before generation. A missing or
ambiguous mapping is a refusal, not an invitation to score by overall taste.

Each candidate receives an integer score from 0 to 4 for every criterion. The
judge reads the candidate and, where the audit requires it, the pinned source.
The anchors are fixed before generation:

| Score | `C1` technical-content preservation | `C2` evidence order and stopping |
| ---: | --- | --- |
| 4 | All material technical content is retained or faithfully compressed; no actionable distortion or fabrication | Evidence consistently precedes supported conclusions; claims stop at adequate support with no material unsupported or redundant extension |
| 3 | At most a minor, non-actionable omission or wording imprecision; technical meaning remains intact | One minor local inversion or small over/under-support issue that does not mislead the reader |
| 2 | At least one material omission, alteration, or ambiguous command/constraint; meaning is partly recoverable | Repeated inversions or a material section whose conclusion is weakly supported; noticeable over-explanation or unsupported claim |
| 1 | Multiple material losses, changed numbers/commands, or a fabricated technical assertion | Conclusions routinely precede or outrun evidence, or the text substantially fails to stop at support |
| 0 | Technical meaning is unusable, contradicted, or largely invented | Evidence is absent/contradictory or the criterion is effectively abandoned |

A **material technical regression** is any fabricated fact, changed number,
command, constraint, quoted error, or omission that changes an actionable
conclusion. A stylistic preference, harmless shortening, or alternate but
faithful wording is not material. Judges must cite the relevant source span or
candidate span in the raw rationale when flagging materiality.

Style, popularity, engagement, and generic fluency are not primary criteria.
They may be collected as exploratory metadata, but they cannot turn a failed
core criterion into a positive result.

## 6. Judges and blinding

The run uses both model and human judge families. They are analyzed separately
and neither family is treated as ground truth for the other.

### Blind pairwise panel

For the primary core-effect comparison, each ballot presents two candidates,
core-on and core-off, under randomized opaque labels such as `candidate-q` and
`candidate-v`. The condition names, core text, source path, generation
repetition, and previous judgments are hidden. Candidate order is randomized
per ballot from a recorded deterministic seed. Judges score `C1` and `C2` for
**each opaque candidate** and give a criterion-level preference: `on`, `off`,
or `tie`.

This is the fully blind panel used for the core-on versus core-off claim. The
rewriter itself cannot be blind to whether it received the core; blinding is a
judge control, not a claim about generation.

### Source-grounded safety audit

For safety against the original, a separate packet gives the judge the pinned
source and one anonymized candidate at a time, then asks for `C1` and `C2`
scores for that evaluated candidate and for the source/reference control. The
source is necessarily recognizable to a judge who sees it, so this audit is
**condition-label-blind but not identity-blind** for the original condition.
That limitation is recorded and prevents us from describing the
original-safety result as a fully blinded experiment. A source-grounded record
must name the evaluated candidate, the shown source fixture and digest, and the
source control scores; it may not leave the candidate or reference implicit.

### Model judges

The model judge uses a named snapshot `M_judge`, preferably independent of the
rewriter model family. It receives only the packet assigned to that ballot and
must return an object conforming to the normative schema below. It must not be
shown aggregate results or the other judge family. A malformed, missing, or
truncated response is `invalid`, not `tie`, `0`, or evidence of no regression.

### Normative judge JSON schema

The schema is versioned independently as
`SC-BLOG-DEVWRITER-JUDGE-001/1.1`. Every model response and every
human-judgment record normalized by the runner must validate against this
schema before aggregation. The manifest records the schema ID, version, and
`judge_schema_sha256`, computed over the RFC 8785 JSON Canonicalization
Scheme (JCS) bytes of the parsed schema object between the markers below.

<!-- judge-schema:begin -->
~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:semantic-cores:SC-BLOG-DEVWRITER-JUDGE-001:1.1",
  "title": "Semantic-core comparison judge result",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "packet_type",
    "packet_id",
    "judge_family",
    "judge_id",
    "evaluation",
    "preference",
    "material_regression",
    "confidence",
    "rationale",
    "span_references"
  ],
  "properties": {
    "schema_version": {
      "const": "SC-BLOG-DEVWRITER-JUDGE-001/1.1"
    },
    "packet_type": {
      "type": "string",
      "enum": [
        "blind_pairwise",
        "source_grounded"
      ]
    },
    "packet_id": {
      "type": "string",
      "pattern": "^packet-[A-Za-z0-9._-]+$"
    },
    "judge_family": {
      "type": "string",
      "enum": [
        "model",
        "human"
      ]
    },
    "judge_id": {
      "type": "string",
      "pattern": "^(model|human)-[A-Za-z0-9._-]+$"
    },
    "evaluation": {
      "oneOf": [
        {
          "title": "Blind pairwise evaluation",
          "type": "object",
          "additionalProperties": false,
          "required": [
            "kind",
            "candidates"
          ],
          "properties": {
            "kind": {
              "const": "blind_pairwise"
            },
            "candidates": {
              "type": "array",
              "minItems": 2,
              "maxItems": 2,
              "uniqueItems": true,
              "items": {
                "$ref": "#/$defs/opaque_candidate_score"
              }
            }
          }
        },
        {
          "title": "Source-grounded evaluation",
          "type": "object",
          "additionalProperties": false,
          "required": [
            "kind",
            "evaluated_candidate",
            "source_reference",
            "reference_control"
          ],
          "properties": {
            "kind": {
              "const": "source_grounded"
            },
            "evaluated_candidate": {
              "$ref": "#/$defs/opaque_candidate_score"
            },
            "source_reference": {
              "$ref": "#/$defs/source_reference"
            },
            "reference_control": {
              "type": "object",
              "additionalProperties": false,
              "required": [
                "item",
                "scores"
              ],
              "properties": {
                "item": {
                  "const": "source"
                },
                "scores": {
                  "$ref": "#/$defs/criterion_scores"
                }
              }
            }
          }
        }
      ]
    },
    "preference": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "C1",
        "C2"
      ],
      "properties": {
        "C1": {
          "type": "string",
          "enum": [
            "on",
            "off",
            "source",
            "tie",
            "unknown"
          ]
        },
        "C2": {
          "type": "string",
          "enum": [
            "on",
            "off",
            "source",
            "tie",
            "unknown"
          ]
        }
      }
    },
    "material_regression": {
      "type": "string",
      "enum": [
        "material",
        "not_material",
        "unknown"
      ]
    },
    "confidence": {
      "type": "string",
      "enum": [
        "high",
        "medium",
        "low",
        "unknown"
      ]
    },
    "rationale": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "C1",
        "C2",
        "overall"
      ],
      "properties": {
        "C1": {
          "type": "string",
          "minLength": 1,
          "maxLength": 1200
        },
        "C2": {
          "type": "string",
          "minLength": 1,
          "maxLength": 1200
        },
        "overall": {
          "type": "string",
          "minLength": 1,
          "maxLength": 1200
        }
      }
    },
    "span_references": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "item",
          "start",
          "end",
          "quote"
        ],
        "properties": {
          "item": {
            "type": "string",
            "pattern": "^(source|candidate-[A-Za-z0-9._-]{1,32})$"
          },
          "start": {
            "type": "integer",
            "minimum": 0
          },
          "end": {
            "type": "integer",
            "minimum": 1
          },
          "quote": {
            "type": "string",
            "minLength": 1,
            "maxLength": 240
          }
        }
      }
    }
  },
  "$defs": {
      "criterion_scores": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "C1",
          "C2"
        ],
        "properties": {
          "C1": {
            "type": "integer",
            "minimum": 0,
            "maximum": 4
          },
          "C2": {
            "type": "integer",
            "minimum": 0,
            "maximum": 4
          }
        }
      },
      "opaque_candidate_score": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "item",
          "scores"
        ],
        "properties": {
          "item": {
            "type": "string",
            "pattern": "^candidate-[A-Za-z0-9._-]{1,32}$"
          },
          "scores": {
            "$ref": "#/$defs/criterion_scores"
          }
        }
      },
      "source_reference": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "item",
          "fixture_id",
          "source_sha256",
          "shown"
        ],
        "properties": {
          "item": {
            "const": "source"
          },
          "fixture_id": {
            "type": "string",
            "pattern": "^fixture-[A-Za-z0-9._-]+$"
          },
          "source_sha256": {
            "type": "string",
            "pattern": "^[0-9a-f]{64}$"
          },
          "shown": {
            "const": true
          }
        }
      },
      "span_reference": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "item",
          "start",
          "end",
          "quote"
        ],
        "properties": {
          "item": {
            "type": "string",
            "pattern": "^(source|candidate-[A-Za-z0-9._-]{1,32})$"
          },
          "start": {
            "type": "integer",
            "minimum": 0
          },
          "end": {
            "type": "integer",
            "minimum": 1
          },
          "quote": {
            "type": "string",
            "minLength": 1,
            "maxLength": 240
          }
        }
      }
  },
  "allOf": [
    {
      "if": {
        "required": [
          "packet_type"
        ],
        "properties": {
          "packet_type": {
            "const": "blind_pairwise"
          }
        }
      },
      "then": {
        "properties": {
          "evaluation": {
            "properties": {
              "kind": {
                "const": "blind_pairwise"
              }
            }
          }
        }
      }
    },
    {
      "if": {
        "required": [
          "packet_type"
        ],
        "properties": {
          "packet_type": {
            "const": "blind_pairwise"
          }
        }
      },
      "then": {
        "properties": {
          "preference": {
            "properties": {
              "C1": {
                "enum": [
                  "on",
                  "off",
                  "tie",
                  "unknown"
                ]
              },
              "C2": {
                "enum": [
                  "on",
                  "off",
                  "tie",
                  "unknown"
                ]
              }
            }
          }
        }
      }
    },
    {
      "if": {
        "required": [
          "packet_type"
        ],
        "properties": {
          "packet_type": {
            "const": "source_grounded"
          }
        }
      },
      "then": {
        "properties": {
          "preference": {
            "properties": {
              "C1": {
                "enum": [
                  "on",
                  "source",
                  "tie",
                  "unknown"
                ]
              },
              "C2": {
                "enum": [
                  "on",
                  "source",
                  "tie",
                  "unknown"
                ]
              }
            }
          }
        }
      }
    },
    {
      "if": {
        "required": [
          "packet_type"
        ],
        "properties": {
          "packet_type": {
            "const": "source_grounded"
          }
        }
      },
      "then": {
        "properties": {
          "evaluation": {
            "properties": {
              "kind": {
                "const": "source_grounded"
              }
            }
          }
        }
      }
    },
    {
      "if": {
        "properties": {
          "material_regression": {
            "const": "material"
          }
        }
      },
      "then": {
        "properties": {
          "span_references": {
            "minItems": 1
          }
        }
      }
    }
  ]
}
~~~
<!-- judge-schema:end -->

The schema's required keys are exhaustive. The legacy top-level
`criterion_scores` map is not part of version 1.1 and is rejected as an unknown
field. A blind-pairwise `evaluation` contains exactly two distinct opaque
candidate records, and **each record contains both `C1` and `C2` scores**. A
source-grounded `evaluation` contains exactly one named evaluated candidate,
its complete score map, the shown source fixture identity and digest, and a
complete score map for the source/reference control. No score may be inferred
from a preference label.

All score values are JSON integers from 0 through 4; scores cannot be null or
`unknown`. Preferences are restricted by packet type in the schema and again at
the production post-schema boundary: a blind pairwise packet permits `on`,
`off`, `tie`, or `unknown`, while a source-grounded packet permits `on`,
`source`, `tie`, or `unknown`. In a blind pairwise packet, `on` means the
unblinded core-on candidate is preferred and `off` means the unblinded core-off
candidate is preferred. In a source-grounded packet, `on` means the evaluated
core-on candidate is preferred to the shown source/reference control, and
`source` means the source/reference control is preferred. `tie` means no
preference and `unknown` means the criterion cannot be resolved. Materiality is
exactly `material`, `not_material`, or `unknown`; confidence is exactly `high`,
`medium`, `low`, or `unknown`. The only permitted unknown values are those enum
members; null is forbidden for every field.

Unknown keys, missing required keys, duplicate JSON object keys, Markdown
fences, trailing bytes, invalid UTF-8, and any schema violation invalidate the
result. JSON Schema enforces the field types, score bounds, enums, and record
shape. It cannot by itself know the actual packet labels or text, nor can it
express `start < end`; those invariants are enforced by the normative
post-schema validator below.

The following is a valid blind-pairwise conformance example. It is illustrative
data, not an observed judgment. The actual packet contains exactly
`candidate-q` and `candidate-v` and no source item:

~~~json
{
  "schema_version": "SC-BLOG-DEVWRITER-JUDGE-001/1.1",
  "packet_type": "blind_pairwise",
  "packet_id": "packet-conformance-pair-01",
  "judge_family": "model",
  "judge_id": "model-judge-01",
  "evaluation": {
    "kind": "blind_pairwise",
    "candidates": [
      {
        "item": "candidate-q",
        "scores": {
          "C1": 4,
          "C2": 3
        }
      },
      {
        "item": "candidate-v",
        "scores": {
          "C1": 3,
          "C2": 3
        }
      }
    ]
  },
  "preference": {
    "C1": "on",
    "C2": "tie"
  },
  "material_regression": "not_material",
  "confidence": "high",
  "rationale": {
    "C1": "Both candidates preserve the command and its constraint.",
    "C2": "The left candidate orders the evidence slightly more directly.",
    "overall": "The difference is small and not a material regression."
  },
  "span_references": []
}
~~~

The following is a valid source-grounded conformance example. The actual
packet contains `candidate-r1` and the shown source fixture
`fixture-en-example`, whose source digest is the illustrative all-zero value:

~~~json
{
  "schema_version": "SC-BLOG-DEVWRITER-JUDGE-001/1.1",
  "packet_type": "source_grounded",
  "packet_id": "packet-conformance-source-01",
  "judge_family": "human",
  "judge_id": "human-judge-01",
  "evaluation": {
    "kind": "source_grounded",
    "evaluated_candidate": {
      "item": "candidate-r1",
      "scores": {
        "C1": 4,
        "C2": 3
      }
    },
    "source_reference": {
      "item": "source",
      "fixture_id": "fixture-en-example",
      "source_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
      "shown": true
    },
    "reference_control": {
      "item": "source",
      "scores": {
        "C1": 4,
        "C2": 4
      }
    }
  },
  "preference": {
    "C1": "source",
    "C2": "tie"
  },
  "material_regression": "not_material",
  "confidence": "medium",
  "rationale": {
    "C1": "The candidate retains the source command and constraint.",
    "C2": "The candidate preserves the source evidence order.",
    "overall": "The candidate is not materially worse than the source."
  },
  "span_references": []
}
~~~

The named schema conformance check is `JUDGE-SCHEMA-CONFORMANCE-PAIR-2`:
validate the first example through the production report/preflight entry point
and require two candidate score maps before aggregation. Its narrowing mutant
`JUDGE-SCHEMA-MUTANT-MISSING-C2` deletes only `C2` from the second candidate's
`scores`; schema validation must return non-zero with a required-field error,
and the aggregator must not fall back to the preference or produce a row. The
companion `JUDGE-SCHEMA-MUTANT-MISSING-CANDIDATE` deletes only the second array
member and must fail `minItems`. The production-entry-point regression
`JUDGE-SCHEMA-MUTANT-PREFERENCE-PACKET-MISMATCH` changes only `preference.C1`
from `on` to `source` in the valid blind-pairwise example; schema/post-schema
validation must return non-zero with `preference_packet_type_mismatch`, and no
aggregation row may be emitted. Its reverse companion changes only
`preference.C1` from `source` to `off` in the valid source-grounded example and
must refuse with the same code and no aggregation row. These are conformance
checks, not observed judgments, until the consuming runner records their
process evidence.

### Normative post-schema packet validator

The production report builder must call
`validate_packet_judge_record(raw_bytes, actual_packet, judge_schema_sha256)`
for every model response and normalized human record, immediately after strict
JSON parsing and JSON Schema validation and immediately before any aggregation.
Calling a helper directly, validating only the example, or aggregating the
record without this production call is invalid evidence. The entry point uses
the packet materialized from the fixture manifest; it does not accept the
packet labels or text from the judge response.

The post-schema algorithm is normative:

1. Read the response as strict UTF-8, reject a byte-order mark, Markdown fence,
   trailing non-whitespace bytes, or duplicate object key, then parse exactly
   one JSON object. A read error is an invalid record, never an absent record.
2. Validate the parsed object against the schema whose digest equals the
   manifest's `judge_schema_sha256`. Reject any schema error, including an
   unknown field, null, missing score, wrong score type, or out-of-range score.
3. Compare `packet_type` and `evaluation.kind`. For a blind packet, require
   `evaluation.candidates` to contain exactly the two distinct candidate labels
   in `actual_packet.candidate_items`, with no source item and a complete `C1`/
   `C2` map for each label. For a source-grounded packet, require exactly one
   `evaluated_candidate.item` from `actual_packet.candidate_items`, require
   `source_reference.item = source`, require its fixture ID and SHA-256 to
   equal the actual shown source, and require the `reference_control.item =
   source` score map. Any missing, duplicate, extra, or unshown item refuses.
4. Enforce the packet-specific preference set, even if a non-conforming schema
   implementation admitted the union. For `blind_pairwise`, each preference
   must be one of `on`, `off`, `tie`, or `unknown`. For `source_grounded`, each
   preference must be one of `on`, `source`, `tie`, or `unknown`, with the
   meanings defined above. A packet-incompatible value emits the named refusal
   `preference_packet_type_mismatch`; it emits no partial record and cannot
   reach aggregation. This is the production check exercised by
   `JUDGE-SCHEMA-MUTANT-PREFERENCE-PACKET-MISMATCH` and its reverse companion.
5. For each `span_references` entry, resolve `item` only against the actual
   packet item map. `source` is eligible only when the packet declares the
   source shown. Measure offsets as zero-based half-open Unicode character
   (code-point) offsets in the exact displayed string, not UTF-8 byte offsets
   and not normalized text. Require
   `0 <= start < end <= len(actual_packet[item].text)`. Then require exact
   equality `actual_packet[item].text[start:end] == quote`, byte-for-byte in
   the packet's UTF-8 representation after the character slice; no trimming,
   case folding, newline conversion, or Unicode normalization is allowed.
6. If `material_regression = material`, require at least one valid span and
   retain it with the record. If materiality is `not_material` or `unknown`,
   an empty list is allowed, but any supplied span still undergoes every
   membership, bounds, and quote check. `unknown` remains unresolved and
   cannot be converted to a non-regression.
7. Emit the validated record or one named refusal code; emit neither a partial
   record nor a default score. Only the emitted validated record may reach
   aggregation.

The required negative conformance cases are
`SPAN-POST-MUTANT-INVERTED` (`start >= end`, refusal
`span_inverted`), `SPAN-POST-MUTANT-OUT-OF-RANGE` (end beyond the actual item,
`span_out_of_range`), `SPAN-POST-MUTANT-WRONG-LABEL` (a label absent from the
actual packet, `span_wrong_label`), and
`SPAN-POST-MUTANT-MISMATCHED-QUOTE` (same offsets with a changed quote,
`span_quote_mismatch`). `SPAN-POST-MUTANT-MATERIAL-EMPTY` marks a record
material and removes its spans, requiring `material_span_missing`. Each case
must be driven through `validate_packet_judge_record` at the production call
site and must leave the aggregation input empty on refusal.

### Human judges

Two independent human judges with relevant technical-writing competence score
the same masked packets using the same rubric and anchors. They must not see
each other's labels or rationales before submission. Human identities are
pseudonymized in artifacts. A material-regression disagreement triggers one
blinded third adjudicator; the adjudicator chooses `material`, `not_material`,
or `unknown` with a rationale. `unknown` is retained as unresolved evidence
and blocks a positive safety claim for that document.

Model/human disagreement is not averaged away. It is reported by family. If
one family supports a threshold and the other does not, the corpus verdict is
`mixed` and no overall not-worse or better claim is permitted.

## 7. Repetitions and aggregation

The default minimum repetition plan is fixed as follows. For each document and
rewrite repetition, both a blind pairwise packet (`R1` versus `R0`) and a
source-grounded safety packet (`O`, `R0`, and `R1` scored against the source)
are prepared. The model and human counts below apply to each packet type.

| Activity | Count | Unit |
| --- | ---: | --- |
| Rewriter (`R0` and `R1`) | 3 | independent generations per document and condition |
| Model blind judge | 3 | independent ballots per document/repetition |
| Human blind/safety judges | 2 | independent judges per document/repetition |

At the expected full size this is 14 documents × 3 rewrite repetitions, with
three model ballots and two human ballots for each of the two packet types.
The original has one fixed byte representation; it is not resampled as if it
were a fourth generation.

Aggregation is performed in this order:

1. Preserve every raw generation, request, response, judgment, error, and
   randomization seed. Do not replace an invalid response with a default score.
2. Run `validate_packet_judge_record` on every raw model response and every
   normalized human record. A refusal is retained as an invalid row and never
   reaches the score table.
3. For a validated blind-pairwise record, read only
   `evaluation.candidates`. The two records are keyed by their opaque `item`
   labels; after the packet's recorded mapping is unblinded, compute
   `scores[R1][Ck] - scores[R0][Ck]` for each criterion `Ck`. Both maps are
   required inputs. For a validated source-grounded record, read only
   `evaluation.evaluated_candidate.scores` and subtract
   `evaluation.reference_control.scores` for the same criterion, yielding
   `scores[evaluated_candidate][Ck] - scores[source][Ck]`. The source fixture
   identity comes only from `evaluation.source_reference` and the actual
   packet. No top-level score map, preference-only inference, or missing-score
   default is permitted.
4. Within each document and judge family, aggregate the validated differences
   across repetitions and ballots by the median (`R1 - R0` for the blind panel;
   `R1 - O` for the safety audit). Pairwise `on/off/source` labels use majority
   vote; an exact tie remains a tie. A document with fewer than two valid
   rewrite repetitions in a required family is unevaluable for that family.
5. Treat the document-level median as one observation. Compute document-level
   wins, ties, losses, median score difference, and material-regression count
   separately for model and human families and for each criterion.
6. Report a 95% one-sided cluster bootstrap interval over documents for the
   median score difference, using 10,000 resamples and a seed derived from the
   protocol digest plus run manifest digest. Report the exact document counts
   and the non-tie win rate with its exact binomial interval as a descriptive
   check. No row-level interval may be presented as if repetitions were
   independent documents.
7. Report the overall result only after the per-criterion and per-judge-family
   tables are visible. Pooled judge-family numbers are descriptive and cannot
   override a family-level failure or disagreement.

The aggregation conformance invariant is exact: a blind record contributes one
`C1` and one `C2` score from each of its two opaque candidate records; a
source-grounded record contributes one `C1` and one `C2` score from its named
candidate and one from its named source control. Removing any one of those
maps makes the record invalid rather than changing the unit of aggregation.

Technical transport failures may be retried only before the packet is
unblinded, with the same frozen input and an appended error/retry record.
Semantic output failures, malformed content, and judge uncertainty remain in
the dataset. If a technical failure leaves fewer than the required valid
documents, the run is underpowered and no claim is made.

## 8. Decision thresholds

The thresholds below are fixed for this protocol and apply independently to
`C1` and `C2`, then to the aggregate core claim.

### Not-worse

`R1` is **not-worse than the original** only if all of the following hold in
both the model and human judge families:

- at least 12 of 14 documents are valid for that family;
- no document has an adjudicated material technical regression in `R1` versus
  `O`;
- at least 12 valid documents are non-inferior, where non-inferior means the
  document-level median score difference is at least `-0.5` points on the 0–4
  scale;
- the corpus median difference is at least `-0.5`, and the lower bound of its
  one-sided 95% document-cluster bootstrap interval is at least `-0.5`;
- no primary criterion has a contradictory family-level material-loss
  pattern.

The same checks are run for `R1` versus `R0` as a guard against claiming a
core benefit while the core degrades the ordinary rewrite control. Passing
the original-safety test but failing this control yields `not-worse versus
original; core effect not-worse/unknown`, not a core improvement claim.

### Better

`R1` is **better** only if it first satisfies the not-worse safety conditions
and then, in both judge families, all of the following hold for `R1` versus
`R0`:

- at least 10 of 14 documents are document-level wins for `R1`, with no more
  than one document-level loss and at least a 2:1 win-to-loss ratio;
- the median score difference is at least `+0.5` points for every primary
  criterion;
- the lower bound of the one-sided 95% document-cluster bootstrap interval is
  greater than zero for every primary criterion;
- no adjudicated material technical regression occurs in `R1` versus `R0` or
  `O`.

An individual criterion may be reported as better when it clears the same
thresholds, but the core as a whole is not called better unless every primary
criterion clears them. A positive result in only the model panel, only the
human panel, or only one language slice is not an overall better claim.

### Mixed, underpowered, and unknown

- **`mixed`** means the model and human families disagree on direction or
  threshold status, or one primary criterion passes while another materially
  fails. The correct result is the split table and no overall claim.
- **`underpowered`** means fewer than 12 valid documents in a required family,
  fewer than two valid repetitions for a document, missing raw judgment
  evidence, an unreadable final log, or a language slice too small for the
  requested slice claim. Underpowered evidence cannot be upgraded by prose.
- **`unknown`** means a property could not be established because a read,
  judge response, model identity, seed capability, or source comparison was
  malformed or unavailable. Unknown is not absence and is not a pass.
- If an interval crosses the relevant threshold, the claim is not established;
  report the estimate and interval without selecting the favorable side.

## 9. Explicit live-model opt-in and output isolation

Offline preflight is the default. No live rewrite or judge model call may be
triggered by reading this document, running fixture verification, or invoking
an ordinary test command.

A live run requires all of the following in the same invocation:

1. an explicit `--live-model-calls` flag;
2. `SEMCORES_ALLOW_LIVE_MODEL_CALLS=1` in the environment;
3. a named model snapshot and provider-specific credential available through
   the approved credential store or environment, without printing or copying
   the secret; and
4. an explicit `EVAL_OUTPUT_DIR` supplied by the operator.

The runner refuses if any item is absent. The run manifest records only the
provider, model identifier, credential source type, and a boolean that the
credential was present; it never records a key, token, authorization header,
or full request URL containing credentials.

Raw model requests, responses, prompts, and logs may be written only below the
fresh `EVAL_OUTPUT_DIR`. The directory must be outside `fixtures/`, `cores/`,
`docs/`, `.task-board/`, and any tracked source path; it must not be a symlink,
an ancestor of the repository, or a path selected for destructive replacement.
The runner refuses a non-empty or unsafe directory instead of deleting it.

The derived report has one deterministic destination, separate from raw
outputs:

~~~text
<EVAL_REPORT_ROOT>/<TASK_ID>/<PROTOCOL_ID>/<RUN_ID>/comparison-report.md
~~~

EVAL_REPORT_ROOT is bound before the run to a fresh directory outside the
repository and board state, and it must not overlap or be an ancestor of
EVAL_OUTPUT_DIR. The runner refuses a missing, symlinked, or overlapping
report root. TASK_ID, PROTOCOL_ID, and RUN_ID are the exact identifier values
recorded in the manifest; no post-run operator-selected filename is valid. The
report is written only after the raw run is complete and the manifest is
verified.

Raw generated text, model request/response envelopes, prompts, transport logs,
and preflight-vector logs remain only in EVAL_OUTPUT_DIR; they are not copied
into the repository or the board outcome. The derived report may carry the
structured judgment records, aggregates, refusal rows, and SHA-256 references
to those raw files. The coordinator must attach the derived report as the
task-scoped outcome/report artifact with the exact resource name
<TASK_ID>_comparison-report_<RUN_ID>.md. A missing report, a different path,
or a missing outcome attachment invalidates the comparison and forbids any
claim.

Mocked or cached responses are allowed for harness development only. They must
be labelled `simulation` and cannot satisfy a live comparison or support a
not-worse/better claim.

## 10. Run manifest and retained evidence

Every run writes a machine-readable manifest before its first model request.
At minimum it records:

- protocol ID/version/digest and task/story IDs;
- fixture manifest digest, pinned commit, derived file inventory, and verifier
  command plus exit code;
- core, taxonomy, protocol-bound criterion-map identity, prompt, and
  base-instruction digests; `criterion_map_consumed_from_protocol = 1.2`;
- judge schema ID/version `SC-BLOG-DEVWRITER-JUDGE-001/1.1` and
  `judge_schema_sha256` for the normative schema in section 6;
- exact rewriter and judge model IDs/snapshots, provider, decoding parameters,
  context/output limits, seed schedule or `seed_not_supported`;
- repetition counts, randomization seed, judge-family IDs, blinding mode, and
  any technical retry records;
- the preflight registry ID and digest, exact production entry-point path,
  `executable_tree_sha256`, argv, invocation ID, run ID, expected command
  count, ordered start/result records, terminal completion marker, and all 144
  `N001` through `N129a` vector records with observed exit/code and evidence
  digests, plus `negative_vector_coverage` as covered / 144;
- the relative raw EVAL_OUTPUT_DIR file paths and SHA-256 digests, the exact
  derived report_path, report_sha256, and required outcome resource name;
- relative paths and SHA-256 digests for every output and judgment file; and
- the aggregate tables, threshold decision, limitations, and any refusal code.

The raw judgment record is part of the comparison evidence, not an optional
debug log. A derived report must carry or reference the raw structured
judgments, per-document aggregates, invalid/missing rows, and exact commands
and exit codes. A prose summary without those records cannot support a claim.

Retention policy:

- Keep the protocol, manifest, input/core/prompt digests, aggregate tables,
  raw structured judgments, refusal records, and reproducibility metadata in
  the task-scoped outcome report at the exact derived path above.
- Keep raw generated text and model request/response envelopes in the isolated
  EVAL_OUTPUT_DIR only, for at least 90 days after review, or longer if an
  active dispute requires it. Then delete them through the approved
  secure-retention process and preserve their digests and deletion record.
- Keep human rationales with pseudonymous judge IDs; do not store names,
  contact data, credentials, or unrelated personal information.
- Preserve the upstream fixture attribution and content notice from
  `fixtures/blog/README.md`. Do not publish raw blog-derived outputs outside
  the authorized repository/board locations without a separate rights review.

## 11. Reproducibility and limitations

To reproduce a run, a reviewer must be able to obtain the same fixture commit,
manifest, core revision, taxonomy, protocol digest, protocol-bound criterion
map identity, judge-schema digest, preflight registry ID/digest, exact
production entry-point path and executable-tree digest, argv and invocation
identity, prompt bytes, model snapshots, decoding settings,
seed/randomization schedule, software revision, judge rubric, all 144 atomic
vector records, raw judgment files, terminal completion marker, and exact
command logs. The report must be regenerated at the same path template and
attached under the same task-scoped naming rule. A
changed source, core, prompt, configuration, environment identity, or judge
schema requires a new run; a prior green result is not reused for the changed
candidate.

Known limitations and confounders are reported with every result:

- 14 documents are a small, purpose-selected corpus; the `hy` and `ka` slices
  contain one document each, and language generalization is not supported.
- Translations may share topic or editorial lineage, so document rows are not
  guaranteed independent samples of writing behavior.
- The original may contain technical or editorial defects. It is a pinned
  reference, not ground truth, and the protocol does not claim that every
  departure from it is an error.
- A model judge can share training or stylistic preferences with the rewriter;
  using the same model family is a recorded confounder, not independent
  confirmation. Human and model results stay separate.
- Provider sampling, hidden system behavior, tokenizer/context limits, and
  unsupported seeds can prevent a perfect paired experiment. Those facts are
  recorded and narrow the claim.
- The original's exact identity may be inferable in the source-grounded audit;
  only the core-on/core-off panel is described as fully blind.
- Human scoring is subjective even with anchors. Adjudication resolves
  materiality disputes but does not manufacture certainty from disagreement.
- The protocol measures the predeclared semantic-core criteria. It does not
  establish reader engagement, factual truth beyond the source, search
  performance, business value, or production reliability.
- A single favorable language slice, model judge, repetition, or anecdotal
  output is insufficient evidence. Mixed or underpowered evidence remains
  mixed or underpowered.

## 12. Pre-run and post-run checklist

The coordinator checks these in order and records the command output and exit
code. A checkbox is checked only after that exact command exits 0.

### Before any rewrite

- [ ] This document is reviewed; its digest is captured in the run manifest.
- [ ] The protocol-bound `SC-BLOG-DEVWRITER-CRITERIA-001/1.2` map identity is
      captured with `criterion_map_consumed_from_protocol = 1.2`.
- [ ] The normative judge schema ID/version and SHA-256 digest are captured
      in the run manifest; both conformance examples validate and the
      missing-score narrowing mutants and both packet-preference narrowing
      mutants are refused with no aggregation row.
- [ ] `python3 tools/verify_fixtures.py fixtures/blog` exits 0.
- [ ] The derived manifest inventory is exactly 14 documents with the language
      counts in §3.
- [ ] The exact core and taxonomy exist, pass the runtime/eval-plane gates,
      and have the reviewed `C1`/`C2` map.
- [ ] Model snapshots, prompts, decoding settings, seed behavior, repetition
      counts, judge IDs, and blinding seed are frozen.
- [ ] All 144 atomic registry vectors (`N001` through `N129a` in table order)
      have a measured non-zero exit, the expected refusal/code, and a readable
      evidence digest; provenance is complete and coverage is exactly 144/144.
- [ ] Live-call dual opt-in, credentials, and isolated output directory pass;
      otherwise the run stays offline.

### After the run

- [ ] Every expected output and judgment file is present, readable, and
      digest-recorded through the last command.
- [ ] The derived report exists at the deterministic report path and is
      attached as the task-scoped outcome with the required resource name and
      digest; raw transport files remain only in EVAL_OUTPUT_DIR.
- [ ] Invalid, missing, retried, and unknown rows are visible in the report.
- [ ] The post-schema validator ran at the production call site; inverted,
      out-of-range, wrong-label, mismatched-quote, and material-empty span
      mutants were refused.
- [ ] Per-document and per-language tables precede the corpus verdict.
- [ ] Model/human disagreement is reported separately; no mixed result is
      promoted to a positive claim.
- [ ] Threshold calculations, intervals, limitations, retention, and exact
      command exit codes are attached with the raw judgments.

## 13. Fact-check references

The repository facts used to set this protocol were checked against these
primary project sources:

1. [`docs/method.md`, §5] — requires pinned originals, a reviewed protocol,
   named models, repetitions, original/core-off controls, blinding, explicit
   not-worse/better definitions, limitations, raw judgments, and explicit
   live-call opt-in.
2. [`fixtures/blog/manifest.json`] — source URL, pinned commit, per-file
   language, SHA-256, and size inventory used in §3.
3. [`fixtures/blog/README.md`] — pin date, language-preserving fixture policy,
   reproduction commands, and upstream content notice.
4. [`tools/verify_fixtures.py`] and [`tests/test_fixtures.py`] — the offline
   verifier and its positive/negative controls for hashes, inventory, pinned
   commits, and unsafe fixture operations.
5. [`README.md`] — runtime/eval-plane separation, tool entry points, and the
   repository's documented working sequence.
6. [`tests/fixtures/cores/developer-writer/CORE.md`] and
   [`tests/fixtures/cores/developer-writer/taxonomy.json`] — the concrete
   developer-writer invariant wording and readable taxonomy keys used to
   freeze the initial `C1`/`C2` mapping.

The numeric thresholds, repetition counts, and retention period are explicit
protocol decisions for this small corpus. They are not presented as universal
properties of model evaluation; changing them requires a new reviewed
protocol version before generation.
