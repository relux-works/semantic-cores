package eval

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"github.com/relux-works/semantic-cores/internal/resolver"
)

// Task defines one writing or editing benchmark prompt in a suite file.
type Task struct {
	ID       string `json:"id"`
	Language string `json:"language"`
	Kind     string `json:"kind"` // "draft" or "edit"
	Prompt   string `json:"prompt"`
}

// Suite is a collection of real technical writing benchmark tasks.
type Suite struct {
	Name  string `json:"name"`
	Core  string `json:"core"`
	Tasks []Task `json:"tasks"`
}

// ArmRecord records provenance and output metadata for one arm execution.
type ArmRecord struct {
	PairID     string            `json:"pair_id"`
	TaskID     string            `json:"task_id"`
	Language   string            `json:"language"`
	Spec       Spec              `json:"spec"`
	Arm        Arm               `json:"arm"`
	CoreSHA256 string            `json:"core_sha256,omitempty"`
	CoreBytes  int               `json:"core_bytes"`
	Live       bool              `json:"live"`
	DurationMs int64             `json:"duration_ms"`
	ExitCode   int               `json:"exit_code"`
	Error      string            `json:"error,omitempty"`
	Usage      TokenUsage        `json:"usage,omitempty"`
	OutputFile string            `json:"output_file"`
	Mechanical MechanicalMetrics `json:"mechanical"`
	EnvKeys    []string          `json:"env_keys"`
}

// RunManifest captures the entire A/B run configuration and recorded arms.
type RunManifest struct {
	CreatedAtUTC string      `json:"created_at_utc"`
	SuiteName    string      `json:"suite_name"`
	Core         string      `json:"core"`
	CoreSHA256   string      `json:"core_sha256"`
	CoreBytes    int         `json:"core_bytes"`
	Live         bool        `json:"live"`
	Roster       []Spec      `json:"roster"`
	Records      []ArmRecord `json:"records"`
}

// ExtractClaudeText parses Claude --output-format json output and returns result text.
func ExtractClaudeText(raw string) (string, error) {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" {
		return "", fmt.Errorf("EMPTY_CLAUDE_OUTPUT")
	}
	var obj map[string]any
	if err := json.Unmarshal([]byte(trimmed), &obj); err != nil {
		return "", fmt.Errorf("MALFORMED_CLAUDE_JSON: %w", err)
	}
	if isErr, ok := obj["is_error"].(bool); ok && isErr {
		return "", fmt.Errorf("CLAUDE_ERROR: %v", obj["result"])
	}
	if res, ok := obj["result"].(string); ok && strings.TrimSpace(res) != "" {
		return strings.TrimSpace(res), nil
	}
	return "", fmt.Errorf("CLAUDE_RESULT_MISSING")
}

// ExtractAgyText parses `agy --output-format json` stdout, falling back to plain text.
func ExtractAgyText(raw string) (string, error) {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" {
		return "", fmt.Errorf("AGY_OUTPUT_MISSING")
	}
	if trimmed[0] != '{' {
		return trimmed, nil
	}
	var obj map[string]json.RawMessage
	if err := json.Unmarshal([]byte(trimmed), &obj); err != nil {
		return trimmed, nil
	}
	if errRaw, ok := obj["error"]; ok && string(errRaw) != "null" && string(errRaw) != `""` {
		return "", fmt.Errorf("AGY_ERROR: %s", string(errRaw))
	}
	for _, key := range []string{"response", "result", "content", "text"} {
		rawField, ok := obj[key]
		if !ok {
			continue
		}
		var s string
		if json.Unmarshal(rawField, &s) == nil && strings.TrimSpace(s) != "" {
			return strings.TrimSpace(s), nil
		}
		var parts []struct {
			Text string `json:"text"`
		}
		if json.Unmarshal(rawField, &parts) == nil && len(parts) > 0 {
			var sb strings.Builder
			for _, p := range parts {
				sb.WriteString(p.Text)
			}
			if strings.TrimSpace(sb.String()) != "" {
				return strings.TrimSpace(sb.String()), nil
			}
		}
	}
	return "", fmt.Errorf("AGY_JSON_TEXT_MISSING")
}

// ExtractText selects the clean markdown article from a harness ExecResult.
func ExtractText(harness Harness, res ExecResult) (string, error) {
	switch harness {
	case HarnessClaude:
		return ExtractClaudeText(res.Stdout)
	case HarnessCodex:
		if strings.TrimSpace(res.OutputText) != "" {
			return strings.TrimSpace(res.OutputText), nil
		}
		return "", fmt.Errorf("CODEX_OUTPUT_MISSING")
	case HarnessAgy:
		return ExtractAgyText(res.Stdout)
	case HarnessLocal:
		if strings.TrimSpace(res.OutputText) != "" {
			return strings.TrimSpace(res.OutputText), nil
		}
		text, _, _, err := ParseOpenAICompatResponse(res.Stdout)
		return text, err
	default:
		return "", fmt.Errorf("UNSUPPORTED_HARNESS: %q", harness)
	}
}

// RunOptions controls bare-profile A/B suite execution.
type RunOptions struct {
	CoreDir              string
	Suite                Suite
	Roster               []Spec
	OutDir               string
	Live                 bool
	Timeout              time.Duration
	AllowPartialFailures bool
	RealHome             string
	TmpBase              string
}

// RunSuite runs matched baseline + core arms across all tasks and harnesses.
// Harnesses execute concurrently per task inside independent 0700 scratch dirs
// while preserving deterministic record and assignment order.
func RunSuite(ctx context.Context, opts RunOptions) (*RunManifest, *BlindKey, error) {
	corePath := filepath.Join(opts.CoreDir, "CORE.md")
	coreBytes, err := os.ReadFile(corePath)
	if err != nil {
		return nil, nil, fmt.Errorf("CORE_READ_ERROR: %w", err)
	}
	coreText := string(coreBytes)
	sum := sha256.Sum256(coreBytes)
	coreSHA := hex.EncodeToString(sum[:])

	taxonomy, err := resolver.LoadTaxonomy(filepath.Join(opts.CoreDir, "taxonomy.json"))
	if err != nil {
		return nil, nil, err
	}
	for _, spec := range opts.Roster {
		if err := ValidateSpec(spec); err != nil {
			return nil, nil, err
		}
	}
	if err := os.MkdirAll(opts.OutDir, 0o700); err != nil {
		return nil, nil, err
	}

	manifest := &RunManifest{
		CreatedAtUTC: time.Now().UTC().Format(time.RFC3339),
		SuiteName:    opts.Suite.Name,
		Core:         filepath.Base(opts.CoreDir),
		CoreSHA256:   coreSHA,
		CoreBytes:    len(coreBytes),
		Live:         opts.Live,
		Roster:       opts.Roster,
	}
	blindKey := &BlindKey{Core: manifest.Core}

	type pairOutcome struct {
		records    []ArmRecord
		assign     BlindAssignment
		haveAssign bool
		err        error
	}

	harnessCounts := make(map[Harness]int, len(opts.Roster))
	for _, sp := range opts.Roster {
		harnessCounts[sp.Harness]++
	}
	hasMultiPerHarness := false
	for _, c := range harnessCounts {
		if c > 1 {
			hasMultiPerHarness = true
			break
		}
	}
	sem := make(chan struct{}, 4)

	for _, task := range opts.Suite.Tasks {
		outcomes := make([]pairOutcome, len(opts.Roster))
		var wg sync.WaitGroup
		for idx, spec := range opts.Roster {
			wg.Add(1)
			go func(slot int, sp Spec) {
				defer wg.Done()
				sem <- struct{}{}
				defer func() { <-sem }()
				pairID := fmt.Sprintf("%s__%s", task.ID, sp.Harness)
				if hasMultiPerHarness || sp.Harness == HarnessLocal {
					slug := strings.NewReplacer("/", "-", ":", "-", " ", "-").Replace(sp.Model)
					pairID = fmt.Sprintf("%s__%s__%s", task.ID, sp.Harness, slug)
				}
				callTimeout := opts.Timeout
				if sp.Timeout > 0 {
					callTimeout = sp.Timeout
				}
				armOutputs := make(map[Arm]string, 2)
				arms := [2]Arm{ArmBaseline, ArmCore}
				pairFailed := false

				for _, arm := range arms {
					plan, err := PrepareIsolation(sp, arm, coreText, task.Prompt, opts.RealHome, opts.TmpBase)
					if err != nil {
						if !opts.AllowPartialFailures {
							outcomes[slot].err = fmt.Errorf("%s/%s: %w", pairID, arm, err)
							return
						}
						pairFailed = true
						outcomes[slot].records = append(outcomes[slot].records, ArmRecord{
							PairID: pairID, TaskID: task.ID, Language: task.Language, Spec: sp, Arm: arm,
							Live: opts.Live, ExitCode: -1, Error: err.Error(),
						})
						continue
					}
					var execRes ExecResult
					var text string
					var usage TokenUsage
					var cellErr error
					if opts.Live {
						execRes, err = Execute(ctx, plan, callTimeout)
						cleanErr := plan.Cleanup()
						if err != nil {
							cellErr = fmt.Errorf("%s/%s: %w (stderr=%s)", pairID, arm, err, strings.TrimSpace(execRes.Stderr))
						} else if cleanErr != nil {
							cellErr = fmt.Errorf("%s/%s cleanup: %w", pairID, arm, cleanErr)
						} else {
							text, err = ExtractText(sp.Harness, execRes)
							if err != nil {
								cellErr = fmt.Errorf("%s/%s extract: %w", pairID, arm, err)
							}
						}
						usage = ParseUsage(sp.Harness, execRes.Stdout)
					} else {
						if err := plan.Cleanup(); err != nil {
							cellErr = fmt.Errorf("%s/%s dry-run cleanup: %w", pairID, arm, err)
						} else {
							text = fmt.Sprintf("[DRY-RUN %s %s/%s]", pairID, arm, sp.Model)
						}
					}

					if cellErr != nil {
						if !opts.AllowPartialFailures {
							outcomes[slot].err = cellErr
							return
						}
						if opts.Live && (execRes.Stdout != "" || execRes.Stderr != "") {
							errDir := filepath.Join(opts.OutDir, "outputs", pairID)
							if os.MkdirAll(errDir, 0o700) == nil {
								if execRes.Stdout != "" {
									_ = os.WriteFile(filepath.Join(errDir, string(arm)+"-raw.stdout"), []byte(execRes.Stdout), 0o600)
								}
								if execRes.Stderr != "" {
									_ = os.WriteFile(filepath.Join(errDir, string(arm)+"-raw.stderr"), []byte(execRes.Stderr), 0o600)
								}
							}
						}
						pairFailed = true
						rec := ArmRecord{
							PairID: pairID, TaskID: task.ID, Language: task.Language, Spec: sp, Arm: arm,
							CoreBytes: plan.CoreBytes, Live: opts.Live, DurationMs: execRes.DurationMs,
							ExitCode: execRes.ExitCode, Error: cellErr.Error(), Usage: usage, EnvKeys: plan.EnvKeys,
						}
						if arm == ArmCore {
							rec.CoreSHA256 = coreSHA
						}
						outcomes[slot].records = append(outcomes[slot].records, rec)
						continue
					}

					outRel := filepath.Join("outputs", pairID, string(arm)+".md")
					outAbs := filepath.Join(opts.OutDir, outRel)
					if err := os.MkdirAll(filepath.Dir(outAbs), 0o700); err != nil {
						outcomes[slot].err = err
						return
					}
					if err := os.WriteFile(outAbs, []byte(text+"\n"), 0o600); err != nil {
						outcomes[slot].err = err
						return
					}
					if opts.Live {
						_ = os.WriteFile(filepath.Join(opts.OutDir, "outputs", pairID, string(arm)+"-raw.stdout"), []byte(execRes.Stdout), 0o600)
						if execRes.Stderr != "" {
							_ = os.WriteFile(filepath.Join(opts.OutDir, "outputs", pairID, string(arm)+"-raw.stderr"), []byte(execRes.Stderr), 0o600)
						}
					}
					armOutputs[arm] = text

					rec := ArmRecord{
						PairID:     pairID,
						TaskID:     task.ID,
						Language:   task.Language,
						Spec:       sp,
						Arm:        arm,
						CoreBytes:  plan.CoreBytes,
						Live:       opts.Live,
						DurationMs: execRes.DurationMs,
						ExitCode:   execRes.ExitCode,
						Usage:      usage,
						OutputFile: filepath.ToSlash(outRel),
						EnvKeys:    plan.EnvKeys,
					}
					if arm == ArmCore {
						rec.CoreSHA256 = coreSHA
					}
					if opts.Live {
						rec.Mechanical = MeasureMechanical(text, task.Language, opts.CoreDir)
					}
					outcomes[slot].records = append(outcomes[slot].records, rec)
				}

				if pairFailed {
					return
				}
				assign, err := AssignBlind(pairID, task.ID, sp)
				if err != nil {
					outcomes[slot].err = err
					return
				}
				outcomes[slot].assign = assign
				outcomes[slot].haveAssign = true
				judgePrompt := BuildJudgePrompt(pairID, task.Prompt, armOutputs[assign.ArmA], armOutputs[assign.ArmB], taxonomy)
				packetPath := filepath.Join(opts.OutDir, "judge-packets", pairID+".md")
				if err := os.MkdirAll(filepath.Dir(packetPath), 0o700); err != nil {
					outcomes[slot].err = err
					return
				}
				if err := os.WriteFile(packetPath, []byte(judgePrompt), 0o600); err != nil {
					outcomes[slot].err = err
					return
				}
			}(idx, spec)
		}
		wg.Wait()
		for _, oc := range outcomes {
			if oc.err != nil {
				return nil, nil, oc.err
			}
			manifest.Records = append(manifest.Records, oc.records...)
			if oc.haveAssign {
				blindKey.Assignments = append(blindKey.Assignments, oc.assign)
			}
		}
	}

	if err := WriteJSON0600(filepath.Join(opts.OutDir, "manifest.json"), manifest); err != nil {
		return nil, nil, err
	}
	if err := WriteJSON0600(filepath.Join(opts.OutDir, "blind-key.json"), blindKey); err != nil {
		return nil, nil, err
	}
	return manifest, blindKey, nil
}
