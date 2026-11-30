package markers

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"github.com/relux-works/semantic-cores/internal/eval"
	"github.com/relux-works/semantic-cores/internal/resolver"
)

const (
	segBaseSystemPrompt = "You are a technical writer. Follow the user's instructions faithfully, preserve all supplied technical facts and target language, and return ONLY the requested JSON envelope with no surrounding prose or commentary."
)

// BuildArmPrompt wraps a writing task prompt for clean-prod, clean-seg, or tagged-seg.
func BuildArmPrompt(arm ArmKind, taskPrompt string, tagged *TaggedCore) string {
	switch arm {
	case ArmCleanProd:
		return taskPrompt
	case ArmCleanSeg:
		return taskPrompt + "\n\n---\n" +
			"RESPONSE ENVELOPE REQUIREMENT (STRICT):\n" +
			"Instead of plain Markdown, return ONLY one valid JSON object (no markdown fences, no prose outside JSON) representing the exact article split into logical Markdown segments (title/opening, each section heading + paragraph or code block, closing paragraph):\n" +
			`{"segments":[{"text":"<exact markdown block>","links":[]}]}` + "\n" +
			"Concatenating every segment's `text` with blank lines MUST yield the complete article.\n" +
			"Keep `links` as an empty array `[]` on every segment.\n"
	case ArmTaggedSeg:
		prefix := "DW"
		count := 12
		if tagged != nil {
			prefix = tagged.Prefix
			count = len(tagged.Units)
		}
		return taskPrompt + "\n\n---\n" +
			"DIAGNOSTIC ENVELOPE REQUIREMENT (STRICT):\n" +
			"Instead of plain Markdown, return ONLY one valid JSON object (no markdown fences, no prose outside JSON) representing the exact article split into logical Markdown segments (title/opening, each section heading + paragraph or code block, closing paragraph):\n" +
			fmt.Sprintf(`{"segments":[{"text":"<exact markdown block>","links":[{"id":"%s-01","source_quote":"<exact verbatim substring from that rule>"}]}]}`, prefix) + "\n" +
			"Rules for the diagnostic envelope:\n" +
			"1. Concatenating every segment's `text` with blank lines MUST yield the complete, natural Markdown article — NEVER place marker IDs like `[" + prefix + "-01]` inside segment `text`.\n" +
			fmt.Sprintf("2. Valid marker IDs are ONLY `%s-01` through `%s-%02d` from the writing invariants.\n", prefix, prefix, count) +
			"3. Each link's `source_quote` MUST be an exact verbatim substring copied character-for-character from that specific rule's text (short 3–12 word phrase).\n" +
			"4. An empty `links: []` array is completely valid abstention whenever no specific rule clearly governs a segment — do NOT force citations.\n"
	default:
		return taskPrompt
	}
}

// BuildLinkReviewPrompt builds a Layer 3 independent semantic review prompt for one tagged-seg response.
func BuildLinkReviewPrompt(pairID, taskPrompt string, resp SegmentedResponse, tagged *TaggedCore) string {
	var b strings.Builder
	b.WriteString("You are an exacting independent diagnostic reviewer performing Layer 3 semantic review of instruction-marker links.\n")
	b.WriteString("A compatible link means the segment text is consistent with the cited rule; it does NOT prove causal provenance.\n")
	b.WriteString("Classify EVERY emitted link strictly as one of: `compatible`, `contradicted`, or `insufficient-evidence`.\n\n")
	b.WriteString("## Source Invariants\n")
	for _, u := range tagged.Units {
		fmt.Fprintf(&b, "- `[%s]`: %s\n", u.ID, u.Text)
	}
	b.WriteString("\n## Task Prompt\n```markdown\n")
	b.WriteString(taskPrompt)
	b.WriteString("\n```\n\n## Returned Segments & Emitted Links\n")
	for idx, seg := range resp.Segments {
		fmt.Fprintf(&b, "### Segment %d\n```markdown\n%s\n```\n", idx, strings.TrimSpace(seg.Text))
		if len(seg.Links) == 0 {
			b.WriteString("Links: [] (abstention)\n\n")
		} else {
			b.WriteString("Links:\n")
			for _, lk := range seg.Links {
				fmt.Fprintf(&b, "- `%s` (quote: %q)\n", lk.ID, lk.SourceQuote)
			}
			b.WriteString("\n")
		}
	}
	b.WriteString("## Required Output\nReturn ONLY one valid JSON object (no fences):\n")
	b.WriteString(`{
  "pair_id": "` + pairID + `",
  "reviews": [
    {"segment_index": 0, "marker_id": "DW-01", "verdict": "compatible|contradicted|insufficient-evidence", "note": "concise evidence-backed reason"}
  ],
  "observable_omissions": 0,
  "summary": "concise overall diagnostic note distinguishing inspectable compatibility from causal provenance"
}` + "\n")
	return b.String()
}

// CellRecord captures complete telemetry and Layer 1/2 results for one (task, harness, arm) execution.
type CellRecord struct {
	PairID            string                 `json:"pair_id"`
	TaskID            string                 `json:"task_id"`
	Language          string                 `json:"language"`
	Spec              eval.Spec              `json:"spec"`
	Arm               ArmKind                `json:"arm"`
	CoreSHA256        string                 `json:"core_sha256"`
	CoreBytes         int                    `json:"core_bytes"`
	Live              bool                   `json:"live"`
	DurationMs        int64                  `json:"duration_ms"`
	ExitCode          int                    `json:"exit_code"`
	Usage             eval.TokenUsage        `json:"usage"`
	Mechanical        eval.MechanicalMetrics `json:"mechanical"`
	Verify            VerifyReport           `json:"verify"`
	OutputFile        string                 `json:"output_file"`
	ReconstructedFile string                 `json:"reconstructed_file"`
}

// DiagnosticManifest captures the full matched-arm marker diagnostic run.
type DiagnosticManifest struct {
	CreatedAtUTC string       `json:"created_at_utc"`
	SuiteName    string       `json:"suite_name"`
	Core         string       `json:"core"`
	Prefix       string       `json:"prefix"`
	SourceSHA256 string       `json:"source_sha256"`
	SourceBytes  int          `json:"source_bytes"`
	TaggedSHA256 string       `json:"tagged_sha256"`
	TaggedBytes  int          `json:"tagged_bytes"`
	UnitCount    int          `json:"unit_count"`
	Live         bool         `json:"live"`
	Roster       []eval.Spec  `json:"roster"`
	Arms         []ArmKind    `json:"arms"`
	Records      []CellRecord `json:"records"`
}

// RunOptions controls a matched clean-prod / clean-seg / tagged-seg diagnostic run.
type RunOptions struct {
	CoreDir  string
	Prefix   string
	Suite    eval.Suite
	Roster   []eval.Spec
	OutDir   string
	Live     bool
	Timeout  time.Duration
	RealHome string
	TmpBase  string
}

// RunDiagnostic executes matched clean-prod, clean-seg, and tagged-seg arms across
// all tasks and harnesses, generating structural verification reports, blinded
// quality-parity packets (clean-prod vs tagged-seg), and Layer 3 link-review packets.
func RunDiagnostic(ctx context.Context, opts RunOptions) (*DiagnosticManifest, *eval.BlindKey, error) {
	coreBytes, err := os.ReadFile(filepath.Join(opts.CoreDir, "CORE.md"))
	if err != nil {
		return nil, nil, fmt.Errorf("CORE_READ_ERROR: %w", err)
	}
	tagged, err := TagCore(coreBytes, opts.Prefix)
	if err != nil {
		return nil, nil, err
	}
	taxonomy, err := resolver.LoadTaxonomy(filepath.Join(opts.CoreDir, "taxonomy.json"))
	if err != nil {
		return nil, nil, err
	}
	for _, sp := range opts.Roster {
		if err := eval.ValidateSpec(sp); err != nil {
			return nil, nil, err
		}
	}
	if err := os.MkdirAll(opts.OutDir, 0o700); err != nil {
		return nil, nil, err
	}
	// Persist the disposable tagged eval fixture strictly inside OutDir (never in tracked repo).
	if err := os.WriteFile(filepath.Join(opts.OutDir, "tagged-core.eval.md"), tagged.TaggedBytes, 0o600); err != nil {
		return nil, nil, err
	}
	if err := eval.WriteJSON0600(filepath.Join(opts.OutDir, "tagged-units.json"), tagged); err != nil {
		return nil, nil, err
	}

	arms := []ArmKind{ArmCleanProd, ArmCleanSeg, ArmTaggedSeg}
	manifest := &DiagnosticManifest{
		CreatedAtUTC: time.Now().UTC().Format(time.RFC3339),
		SuiteName:    opts.Suite.Name,
		Core:         filepath.Base(opts.CoreDir),
		Prefix:       tagged.Prefix,
		SourceSHA256: tagged.SourceSHA256,
		SourceBytes:  tagged.SourceBytes,
		TaggedSHA256: tagged.TaggedSHA256,
		TaggedBytes:  len(tagged.TaggedBytes),
		UnitCount:    len(tagged.Units),
		Live:         opts.Live,
		Roster:       opts.Roster,
		Arms:         arms,
	}
	// Blind parity key maps ArmBaseline -> clean-prod, ArmCore -> tagged-seg reconstructed text
	// so existing semcore eval judge/report primitives can score quality parity blindly!
	parityKey := &eval.BlindKey{Core: manifest.Core}

	type harnessOutcome struct {
		records []CellRecord
		assign  eval.BlindAssignment
		err     error
	}

	cleanCoreText := string(coreBytes)
	taggedCoreText := string(tagged.TaggedBytes)

	for _, task := range opts.Suite.Tasks {
		outcomes := make([]harnessOutcome, len(opts.Roster))
		var wg sync.WaitGroup
		for idx, spec := range opts.Roster {
			wg.Add(1)
			go func(slot int, sp eval.Spec) {
				defer wg.Done()
				pairID := fmt.Sprintf("%s__%s", task.ID, sp.Harness)
				recs := make([]CellRecord, 0, len(arms))
				reconByArm := make(map[ArmKind]string, len(arms))
				var taggedParsed SegmentedResponse
				haveTaggedParsed := false

				for _, arm := range arms {
					prompt := BuildArmPrompt(arm, task.Prompt, tagged)
					coreForArm := cleanCoreText
					shaForArm := tagged.SourceSHA256
					baseSys := ""
					if arm != ArmCleanProd {
						baseSys = segBaseSystemPrompt
					}
					if arm == ArmTaggedSeg {
						coreForArm = taggedCoreText
						shaForArm = tagged.TaggedSHA256
					}

					plan, err := eval.PrepareIsolationWithBase(sp, eval.ArmCore, baseSys, coreForArm, prompt, opts.RealHome, opts.TmpBase)
					if err != nil {
						outcomes[slot].err = fmt.Errorf("%s/%s: %w", pairID, arm, err)
						return
					}

					var execRes eval.ExecResult
					var rawOut string
					var usage eval.TokenUsage
					if opts.Live {
						execRes, err = eval.Execute(ctx, plan, opts.Timeout)
						cleanErr := plan.Cleanup()
						if err != nil {
							outcomes[slot].err = fmt.Errorf("%s/%s: %w (stderr=%s)", pairID, arm, err, strings.TrimSpace(execRes.Stderr))
							return
						}
						if cleanErr != nil {
							outcomes[slot].err = fmt.Errorf("%s/%s cleanup: %w", pairID, arm, cleanErr)
							return
						}
						rawOut, err = eval.ExtractText(sp.Harness, execRes)
						if err != nil {
							outcomes[slot].err = fmt.Errorf("%s/%s extract: %w", pairID, arm, err)
							return
						}
						usage = eval.ParseUsage(sp.Harness, execRes.Stdout)
					} else {
						if err := plan.Cleanup(); err != nil {
							outcomes[slot].err = fmt.Errorf("%s/%s dry-run cleanup: %w", pairID, arm, err)
							return
						}
						switch arm {
						case ArmCleanProd:
							rawOut = fmt.Sprintf("# Dry-run %s\n\nDry-run body.", pairID)
						case ArmCleanSeg:
							rawOut = `{"segments":[{"text":"Dry-run clean segmented output.","links":[]}]}`
						case ArmTaggedSeg:
							q := tagged.Units[0].Anchor
							rawOut = fmt.Sprintf(`{"segments":[{"text":"Dry-run tagged segmented output.","links":[{"id":"%s","source_quote":%q}]}]}`, tagged.Units[0].ID, q)
						}
					}

					vrep := VerifyResponse(arm, rawOut, tagged)
					if arm == ArmTaggedSeg {
						if parsed, pErr := ParseSegmentedJSON(rawOut); pErr == nil {
							taggedParsed = parsed
							haveTaggedParsed = true
						}
					}

					armDir := filepath.Join(opts.OutDir, "outputs", pairID)
					if err := os.MkdirAll(armDir, 0o700); err != nil {
						outcomes[slot].err = err
						return
					}
					rawRel := filepath.Join("outputs", pairID, string(arm)+".raw")
					reconRel := filepath.Join("outputs", pairID, string(arm)+".md")
					if err := os.WriteFile(filepath.Join(opts.OutDir, rawRel), []byte(rawOut+"\n"), 0o600); err != nil {
						outcomes[slot].err = err
						return
					}
					if err := os.WriteFile(filepath.Join(opts.OutDir, reconRel), []byte(vrep.ReconstructedText+"\n"), 0o600); err != nil {
						outcomes[slot].err = err
						return
					}
					if opts.Live {
						_ = os.WriteFile(filepath.Join(armDir, string(arm)+"-stdout.log"), []byte(execRes.Stdout), 0o600)
					}

					reconByArm[arm] = vrep.ReconstructedText
					mech := eval.MeasureMechanical(vrep.ReconstructedText, task.Language, opts.CoreDir)
					recs = append(recs, CellRecord{
						PairID:            pairID,
						TaskID:            task.ID,
						Language:          task.Language,
						Spec:              sp,
						Arm:               arm,
						CoreSHA256:        shaForArm,
						CoreBytes:         len(coreForArm),
						Live:              opts.Live,
						DurationMs:        execRes.DurationMs,
						ExitCode:          execRes.ExitCode,
						Usage:             usage,
						Mechanical:        mech,
						Verify:            vrep,
						OutputFile:        filepath.ToSlash(rawRel),
						ReconstructedFile: filepath.ToSlash(reconRel),
					})
				}

				// Blind parity packet: ArmBaseline = clean-prod, ArmCore = tagged-seg reconstructed text
				assign, err := eval.AssignBlind(pairID, task.ID, sp)
				if err != nil {
					outcomes[slot].err = err
					return
				}
				outcomes[slot].assign = assign
				armAText := reconByArm[ArmCleanProd]
				armBText := reconByArm[ArmTaggedSeg]
				if assign.ArmA == eval.ArmCore {
					armAText, armBText = reconByArm[ArmTaggedSeg], reconByArm[ArmCleanProd]
				}
				parityPrompt := eval.BuildJudgePrompt(pairID, task.Prompt, armAText, armBText, taxonomy)
				parityDir := filepath.Join(opts.OutDir, "judge-packets")
				if err := os.MkdirAll(parityDir, 0o700); err != nil {
					outcomes[slot].err = err
					return
				}
				if err := os.WriteFile(filepath.Join(parityDir, pairID+".md"), []byte(parityPrompt), 0o600); err != nil {
					outcomes[slot].err = err
					return
				}

				if haveTaggedParsed {
					revDir := filepath.Join(opts.OutDir, "link-review-packets")
					if err := os.MkdirAll(revDir, 0o700); err != nil {
						outcomes[slot].err = err
						return
					}
					revPrompt := BuildLinkReviewPrompt(pairID, task.Prompt, taggedParsed, tagged)
					if err := os.WriteFile(filepath.Join(revDir, pairID+".md"), []byte(revPrompt), 0o600); err != nil {
						outcomes[slot].err = err
						return
					}
				}
				outcomes[slot].records = recs
			}(idx, spec)
		}
		wg.Wait()
		for _, oc := range outcomes {
			if oc.err != nil {
				return nil, nil, oc.err
			}
			manifest.Records = append(manifest.Records, oc.records...)
			parityKey.Assignments = append(parityKey.Assignments, oc.assign)
		}
	}

	if err := eval.WriteJSON0600(filepath.Join(opts.OutDir, "manifest.json"), manifest); err != nil {
		return nil, nil, err
	}
	if err := eval.WriteJSON0600(filepath.Join(opts.OutDir, "blind-key.json"), parityKey); err != nil {
		return nil, nil, err
	}
	return manifest, parityKey, nil
}
