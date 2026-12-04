package writereval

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

	"github.com/relux-works/semantic-cores/internal/eval"
	"github.com/relux-works/semantic-cores/internal/runtimeplane"
)

func digest(s string) string { h := sha256.Sum256([]byte(s)); return hex.EncodeToString(h[:]) }
func identity(v any) string  { b, _ := json.Marshal(v); return digest(string(b)) }

// A timeout controls process execution, not the identity of a completed sample.
func targetSpec(s eval.Spec) eval.Spec { s.Timeout = 0; return s }
func targetID(s eval.Spec) string      { return identity(targetSpec(s)) }
func cellID(c Cell) string {
	return identity(struct {
		Task         PilotTask
		Spec         eval.Spec
		Arm          string
		Sample       int
		Live         bool
		Prompt, Core string
	}{c.Task, targetSpec(c.Spec), c.Arm, c.Sample, c.Live, c.PromptSHA256, c.CoreSHA256})[:24]
}
func readJSON(path string, v any) error {
	b, e := os.ReadFile(path)
	if e != nil {
		return e
	}
	return json.Unmarshal(b, v)
}
func writeFile(path string, data []byte) error {
	if e := os.MkdirAll(filepath.Dir(path), 0o700); e != nil {
		return e
	}
	f, e := os.CreateTemp(filepath.Dir(path), ".write-*")
	if e != nil {
		return e
	}
	defer os.Remove(f.Name())
	if _, e = f.Write(data); e != nil {
		f.Close()
		return e
	}
	if e = f.Close(); e != nil {
		return e
	}
	return os.Rename(f.Name(), path)
}
func writeJSON(path string, v any) error {
	b, e := json.MarshalIndent(v, "", "  ")
	if e != nil {
		return e
	}
	return writeFile(path, append(b, '\n'))
}
func ParseSpecs(s string, timeout time.Duration) ([]eval.Spec, error) {
	var out []eval.Spec
	seen := map[string]bool{}
	for _, entry := range strings.Split(s, ",") {
		parts := strings.Split(strings.TrimSpace(entry), ":")
		if len(parts) == 1 {
			switch parts[0] {
			case "claude":
				parts = []string{"claude", "claude-opus-5-5", "high"}
			case "codex":
				parts = []string{"codex", "gpt-6-astra", "high"}
			case "agy":
				parts = []string{"agy", "gemini-4-argon-high", "high"}
			}
		}
		if len(parts) != 3 {
			return nil, fmt.Errorf("INVALID_MODEL_SPEC: %q", entry)
		}
		sp := eval.Spec{Harness: eval.Harness(parts[0]), Model: parts[1], Effort: parts[2], Timeout: timeout}
		if e := eval.ValidateSpec(sp); e != nil {
			return nil, e
		}
		if seen[identity(sp)] {
			return nil, fmt.Errorf("INVALID_MODEL_SPEC: duplicate")
		}
		seen[identity(sp)] = true
		out = append(out, sp)
	}
	return out, nil
}
func normalizeOptions(o Options) (Options, error) {
	if o.Project == "" {
		o.Project = "."
	}
	if o.Timeout == 0 {
		o.Timeout = 8 * time.Minute
	}
	if o.Timeout < 0 {
		return o, fmt.Errorf("INVALID_TIMEOUT")
	}
	if o.Concurrency == 0 {
		o.Concurrency = 4
	}
	if o.Concurrency < 1 {
		return o, fmt.Errorf("INVALID_CONCURRENCY")
	}
	if o.Samples == 0 {
		o.Samples = 3
	}
	if o.Samples < 1 {
		return o, fmt.Errorf("INVALID_SAMPLES")
	}
	if o.TmpBase == "" {
		o.TmpBase = os.TempDir()
	}
	if o.OutDir == "" {
		if o.RunDir != "" {
			o.OutDir = o.RunDir
		} else {
			d, e := os.MkdirTemp(o.TmpBase, "writer-eval-")
			if e != nil {
				return o, e
			}
			o.OutDir = d
		}
	}
	if e := outsideRepo(o.OutDir, "OUTPUT_INSIDE_REPO"); e != nil {
		return o, e
	}
	if e := os.MkdirAll(o.OutDir, 0o700); e != nil {
		return o, e
	}
	return o, nil
}
func validateRoster(specs []eval.Spec, judges bool) error {
	if len(specs) == 0 {
		return fmt.Errorf("INVALID_ROSTER: empty")
	}
	families := map[eval.Harness]bool{}
	seen := map[string]bool{}
	for _, s := range specs {
		if e := eval.ValidateSpec(s); e != nil {
			return e
		}
		if seen[targetID(s)] {
			return fmt.Errorf("INVALID_ROSTER: duplicate target")
		}
		seen[targetID(s)] = true
		families[s.Harness] = true
	}
	if judges && len(families) < 2 {
		return fmt.Errorf("INVALID_ROSTER: two independent judge families required")
	}
	return nil
}

func judgeKey(sp eval.Spec) string { return string(sp.Harness) + ":" + sp.Model + ":" + sp.Effort }

// calibrationCovers checks the complete fixture-by-judge matrix, rather than trusting a summary flag.
func calibrationCovers(c CalibrationReport, judges []eval.Spec) bool {
	if !c.Live || !c.Passed || c.FixtureSHA256 == "" || len(c.CaseIDs) == 0 || validateRoster(c.Judges, true) != nil || validateRoster(judges, true) != nil || len(c.Ballots) != len(c.CaseIDs)*len(c.Judges) {
		return false
	}
	cases := map[string]bool{}
	for _, id := range c.CaseIDs {
		if id == "" || cases[id] {
			return false
		}
		cases[id] = true
	}
	available := map[string]bool{}
	for _, sp := range c.Judges {
		key := judgeKey(sp)
		if available[key] {
			return false
		}
		available[key] = true
	}
	seen := map[string]bool{}
	for _, b := range c.Ballots {
		key := judgeKey(b.Judge) + "/" + b.CaseID
		if !b.Passed || !available[judgeKey(b.Judge)] || !cases[b.CaseID] || seen[key] || len(b.Calls) < 1 || len(b.Calls) > 2 {
			return false
		}
		for _, call := range b.Calls {
			if call.Status != "SUCCESS" || call.InfraError != "" || call.Retries < 0 || call.Retries > 2 {
				return false
			}
		}
		seen[key] = true
	}
	for _, sp := range judges {
		if !available[judgeKey(sp)] {
			return false
		}
	}
	return len(judges) > 0
}

// pool runs all independent cells with a bounded number of workers and stable result slots.
func pool(n, workers int, fn func(int) error) error {
	if workers > n {
		workers = n
	}
	jobs := make(chan int)
	errs := make([]error, n)
	var wg sync.WaitGroup
	for w := 0; w < workers; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for i := range jobs {
				errs[i] = fn(i)
			}
		}()
	}
	for i := 0; i < n; i++ {
		jobs <- i
	}
	close(jobs)
	wg.Wait()
	for _, e := range errs {
		if e != nil {
			return e
		}
	}
	return nil
}
func execute(ctx context.Context, o Options, sp eval.Spec, base, core, prompt, dry string) (string, eval.ExecResult, eval.TokenUsage, error) {
	arm := eval.ArmBaseline
	if core != "" {
		arm = eval.ArmCore
	}
	plan, e := eval.PrepareIsolationWithBase(sp, arm, base, core, prompt, o.RealHome, o.TmpBase)
	if e != nil {
		return "", eval.ExecResult{}, eval.TokenUsage{}, e
	}
	defer plan.Cleanup()
	if !o.Live {
		return dry, eval.ExecResult{}, eval.TokenUsage{}, nil
	}
	timeout := o.Timeout
	if sp.Timeout > 0 {
		timeout = sp.Timeout
	}
	res, e := eval.ExecuteLive(ctx, plan, timeout)
	usage := eval.ParseUsage(sp.Harness, res.Stdout)
	if e != nil {
		return "", res, usage, e
	}
	text, e := eval.ExtractText(sp.Harness, res)
	return text, res, usage, e
}
func writerPrompt(t PilotTask) string {
	p := "Target language: " + t.Language + "\nAudience: " + SanitizeAudience(t.Audience) + "\n"
	if t.GenreExplicit {
		p += "Requested genre: " + t.Genre + "\n"
	}
	return p + "Start with a single # Title line.\n\n" + t.Brief
}

// Run generates matched cells. Each cell is independently persisted for safe resume.
func Run(ctx context.Context, suite PilotSuite, options Options) (*Manifest, error) {
	if e := ValidateSuite(suite); e != nil {
		return nil, e
	}
	o, e := normalizeOptions(options)
	if e != nil {
		return nil, e
	}
	if len(o.Models) == 0 {
		o.Models, _ = ParseSpecs(DefaultModels, o.Timeout)
	}
	if e = validateRoster(o.Models, false); e != nil {
		return nil, e
	}
	if len(o.Arms) == 0 {
		o.Arms = []string{"bare", "developer-writer", "writer"}
	}
	selected := map[string]bool{}
	for _, id := range o.Tasks {
		selected[id] = false
	}
	var tasks []PilotTask
	for _, t := range suite.Tasks {
		if len(selected) == 0 {
			tasks = append(tasks, t)
		} else if _, ok := selected[t.ID]; ok {
			selected[t.ID] = true
			tasks = append(tasks, t)
		}
	}
	for id, found := range selected {
		if !found {
			return nil, fmt.Errorf("UNKNOWN_TASK: %s", id)
		}
	}
	cores := map[string]string{}
	for _, arm := range o.Arms {
		if !oneOf(arm, "bare", "developer-writer", "writer") {
			return nil, fmt.Errorf("INVALID_ARM: %s", arm)
		}
		if _, ok := cores[arm]; ok {
			return nil, fmt.Errorf("INVALID_ARM: duplicate %s", arm)
		}
		cores[arm] = ""
		if arm != "bare" {
			path := filepath.Join(o.Project, "cores", arm, "CORE.md")
			budget := 4096
			if arm == "writer" {
				budget = 3500
			}
			v, _, e := runtimeplane.GateCore(path, budget)
			if e != nil {
				return nil, e
			}
			if len(v) > 0 {
				return nil, fmt.Errorf("RUNTIME_GATE: %s", v[0].Format())
			}
			b, e := os.ReadFile(path)
			if e != nil {
				return nil, e
			}
			cores[arm] = string(b)
		}
	}
	policy, e := LoadWordChoice(filepath.Join(o.Project, "cores", "writer", "word-choice.json"))
	if e != nil {
		return nil, e
	}
	m := &Manifest{CreatedUTC: time.Now().UTC().Format(time.RFC3339), Suite: PilotSuite{Name: suite.Name, Tasks: tasks}, Live: o.Live, Samples: o.Samples}
	for _, t := range tasks {
		for _, sp := range o.Models {
			for _, arm := range o.Arms {
				for sample := 1; sample <= o.Samples; sample++ {
					c := Cell{Task: t, Spec: sp, Arm: arm, Sample: sample, Live: o.Live, PromptSHA256: digest(BaseWriterInstruction + writerPrompt(t))}
					if cores[arm] != "" {
						c.CoreSHA256 = digest(cores[arm])
					}
					c.ID = cellID(c)
					m.Cells = append(m.Cells, c)
				}
			}
		}
	}
	// A resumed run must describe the identical pre-registered matrix.
	manifestPath := filepath.Join(o.OutDir, "manifest.json")
	var old Manifest
	if e = readJSON(manifestPath, &old); e == nil {
		if !o.Resume {
			return nil, fmt.Errorf("RUN_EXISTS: use --resume")
		}
		if old.Live != m.Live || len(old.Cells) != len(m.Cells) {
			return nil, fmt.Errorf("RESUME_MISMATCH")
		}
		for i := range old.Cells {
			if old.Cells[i].ID != m.Cells[i].ID {
				return nil, fmt.Errorf("RESUME_MISMATCH")
			}
		}
		// Keep completed records visible if a resumed invocation is interrupted.
		m.CreatedUTC = old.CreatedUTC
	} else if !os.IsNotExist(e) {
		return nil, e
	}
	if len(old.Cells) == 0 {
		if e = writeJSON(manifestPath, m); e != nil {
			return nil, e
		}
	}
	e = pool(len(m.Cells), o.Concurrency, func(i int) error {
		c := m.Cells[i]
		path := filepath.Join(o.OutDir, "cells", c.ID+".json")
		var prior Cell
		successStatus := "SUCCESS"
		if !o.Live {
			successStatus = "DRY_RUN"
		}
		if o.Resume && readJSON(path, &prior) == nil && prior.Status == successStatus && prior.ID == c.ID && cellID(prior) == c.ID && prior.Live == o.Live && nonempty(prior.Article) {
			var scanErr error
			prior.Telemetry, scanErr = MeasureStage3(prior.Article, prior.Task.Language, prior.Task.Genre, prior.Task.Domain, policy)
			if scanErr != nil {
				return scanErr
			}
			m.Cells[i] = prior
			return nil
		}
		prompt := writerPrompt(c.Task)
		if e := writeFile(filepath.Join(o.OutDir, "prompts", c.ID+".md"), []byte(BaseWriterInstruction+"\n\n"+cores[c.Arm]+"\n\n"+prompt)); e != nil {
			return e
		}
		text, res, u, err := execute(ctx, o, c.Spec, BaseWriterInstruction, cores[c.Arm], prompt, "# Dry run\n\nOffline placeholder; no model was called.")
		c.Article = text
		c.Usage = u
		c.DurationMS = res.DurationMs
		c.Status = "SUCCESS"
		if !o.Live {
			c.Status = "DRY_RUN"
		}
		if err != nil {
			c.Status = "INFRA_ERROR"
			c.Error = err.Error()
		}
		if err == nil {
			c.Telemetry, err = MeasureStage3(text, c.Task.Language, c.Task.Genre, c.Task.Domain, policy)
			if err != nil {
				return err
			}
		}
		if e := writeJSON(filepath.Join(o.OutDir, "raw", c.ID+".json"), res); e != nil {
			return e
		}
		if e := writeFile(filepath.Join(o.OutDir, "articles", c.ID+".md"), []byte(text)); e != nil {
			return e
		}
		if e := writeJSON(path, c); e != nil {
			return e
		}
		m.Cells[i] = c
		return nil
	})
	if e != nil {
		return nil, e
	}
	if e = writeJSON(manifestPath, m); e != nil {
		return nil, e
	}
	return m, nil
}
func addUsage(a, b eval.TokenUsage) eval.TokenUsage {
	a.InputTokens += b.InputTokens
	a.CacheReadTokens += b.CacheReadTokens
	a.CacheCreationTokens += b.CacheCreationTokens
	a.OutputTokens += b.OutputTokens
	a.ReasoningTokens += b.ReasoningTokens
	a.ReasoningChars += b.ReasoningChars
	a.CostUSD += b.CostUSD
	a.Parsed = a.Parsed || b.Parsed
	return a
}

// retryCall makes at most three attempts (initial attempt plus two infrastructure retries).
func retryCall(fn func() (string, error), validate func(string) error) CallRecord {
	r := CallRecord{Status: "INFRA_ERROR"}
	for attempt := 0; attempt < 3; attempt++ {
		r.Retries = attempt
		s, e := fn()
		r.Response = s
		if e == nil {
			e = validate(s)
		}
		if e == nil {
			r.Status = "SUCCESS"
			r.InfraError = ""
			return r
		}
		r.InfraError = "INFRA_ERROR: " + e.Error()
	}
	return r
}
func judgeCall(ctx context.Context, o Options, sp eval.Spec, id, stage, prompt, dry string, validate func(string) error) (CallRecord, error) {
	path := filepath.Join(o.OutDir, "calls", id+"-"+stage+".json")
	sha := digest(prompt)
	var prior CallRecord
	if o.Resume && o.Live && readJSON(path, &prior) == nil && prior.Status == "SUCCESS" && prior.PromptSHA256 == sha && validate(prior.Response) == nil {
		return prior, nil
	}
	if e := writeFile(filepath.Join(o.OutDir, "judge-prompts", id+"-"+stage+".md"), []byte(prompt)); e != nil {
		return CallRecord{}, e
	}
	var usage eval.TokenUsage
	var duration int64
	attempt := 0
	var artifactErr error
	r := retryCall(func() (string, error) {
		text, res, u, e := execute(ctx, o, sp, "Follow the fixed evaluation rubric and return only its JSON schema.", "", prompt, dry)
		usage = addUsage(usage, u)
		duration += res.DurationMs
		attempt++
		if err := writeJSON(filepath.Join(o.OutDir, "raw", fmt.Sprintf("%s-%s-%d.json", id, stage, attempt)), res); err != nil {
			artifactErr = err
			return "", err
		}
		return text, e
	}, validate)
	if artifactErr != nil {
		return r, artifactErr
	}
	r.Usage = usage
	r.DurationMS = duration
	r.PromptSHA256 = sha
	if !o.Live && r.Status == "SUCCESS" {
		r.Status = "DRY_RUN"
	}
	if e := writeJSON(path, r); e != nil {
		return r, e
	}
	return r, nil
}

const dryLead = `{"title":{"clear":true,"insider_terms":[],"clickbait":false},"lead":{"what":"Offline schema check.","why_matters":"Tests artifact plumbing.","clear":true}}`
const dryBody = `{"unexplained":[],"drop_off":{"paragraph":null,"reason":""},"voice":{"defects":[],"evidence":""},"genre":{"inferred":"other","fit":4,"reason":"Offline schema check."},"pacing_fatigue":{"pacing":"pass","hedging":"pass","evidence":""}}`
const dryFacts = `{"facts_preserved":true,"defects":[]}`

func coldCalls(ctx context.Context, o Options, sp eval.Spec, id, article, aud string) (ColdReadMerged, []CallRecord, error) {
	a := SegmentArticle(article)
	var l ColdLeadResult
	var b ColdBodyResult
	c1, e := judgeCall(ctx, o, sp, id, "1a", BuildColdLeadPrompt(a, aud), dryLead, func(s string) error { var e error; l, e = ParseColdLead([]byte(s)); return e })
	if e != nil {
		return ColdReadMerged{}, nil, e
	}
	// judgeCall durably freezes Call 1a before the stateless Call 1b is constructed.
	c2, e := judgeCall(ctx, o, sp, id, "1b", BuildColdBodyPrompt(a, aud), dryBody, func(s string) error { var e error; b, e = ParseColdBody([]byte(s), len(a.Blocks)); return e })
	if e != nil {
		return ColdReadMerged{}, nil, e
	}
	r := MergeCold(l, b)
	r.Retries = c1.Retries + c2.Retries
	for _, c := range []CallRecord{c1, c2} {
		if c.Status == "INFRA_ERROR" {
			r.InfraError += c.InfraError + "; "
			r.Passed = false
		}
	}
	if !o.Live {
		r.Passed = false
	}
	return r, []CallRecord{c1, c2}, nil
}
func factCall(ctx context.Context, o Options, sp eval.Spec, id string, t PilotTask, article string) (FactCheckResult, CallRecord, error) {
	var r FactCheckResult
	c, e := judgeCall(ctx, o, sp, id, "2", BuildFactPrompt(t, article), dryFacts, func(s string) error { var e error; r, e = ParseFactCheck([]byte(s), article, t.Brief); return e })
	r.Retries = c.Retries
	r.InfraError = c.InfraError
	if c.Status == "INFRA_ERROR" || !o.Live {
		r.FactsPreserved = false
	}
	return r, c, e
}

// Judge evaluates articles without exposing arm, writer model, or prior judge results to prompts.
func Judge(ctx context.Context, options Options) ([]Judgment, error) {
	o, e := normalizeOptions(options)
	if e != nil {
		return nil, e
	}
	if len(o.Judges) == 0 {
		o.Judges, _ = ParseSpecs(DefaultJudges, o.Timeout)
	}
	if e = validateRoster(o.Judges, true); e != nil {
		return nil, e
	}
	var m Manifest
	if e = readJSON(filepath.Join(o.OutDir, "manifest.json"), &m); e != nil {
		return nil, e
	}
	if o.Live && !m.Live {
		return nil, fmt.Errorf("DRY_RUN_INPUT: cannot live-score placeholders")
	}
	if !o.Live && m.Live {
		return nil, fmt.Errorf("LIVE_RUN_REQUIRES_LIVE: use --live to judge a live run")
	}
	if o.Live {
		var cal CalibrationReport
		if e = readJSON(filepath.Join(o.OutDir, "calibration.json"), &cal); e != nil {
			return nil, fmt.Errorf("CALIBRATION_FAILED: place live calibration.json in run directory: %w", e)
		}
		if !calibrationCovers(cal, o.Judges) {
			return nil, fmt.Errorf("CALIBRATION_FAILED")
		}
	}
	if e = writeJSON(filepath.Join(o.OutDir, "judge-manifest.json"), struct {
		Judges []eval.Spec `json:"judges"`
	}{o.Judges}); e != nil {
		return nil, e
	}
	out := make([]Judgment, len(m.Cells)*len(o.Judges))
	e = pool(len(out), o.Concurrency, func(i int) error {
		cell := m.Cells[i/len(o.Judges)]
		sp := o.Judges[i%len(o.Judges)]
		id := cell.ID + "-" + targetID(sp)[:16]
		a := SegmentArticle(cell.Article)
		inputSHA := identity(struct {
			Lead, Body, Fact, Task string
			Judge                  eval.Spec
			Live                   bool
		}{BuildColdLeadPrompt(a, cell.Task.Audience), BuildColdBodyPrompt(a, cell.Task.Audience), BuildFactPrompt(cell.Task, cell.Article), identity(cell.Task), targetSpec(sp), o.Live})
		j := Judgment{CellID: cell.ID, Judge: sp, Live: o.Live, InputSHA256: inputSHA, Status: "SUCCESS"}
		if !o.Live {
			j.Status = "DRY_RUN"
		}
		path := filepath.Join(o.OutDir, "judgments", id+".json")
		var prior Judgment
		if o.Resume && readJSON(path, &prior) == nil && prior.InputSHA256 == inputSHA && prior.Status == j.Status && prior.CellID == cell.ID && targetID(prior.Judge) == targetID(sp) && prior.Live == o.Live && ((!o.Live && len(prior.Calls) == 3) || validJudgment(prior, cell)) {
			out[i] = prior
			return nil
		}
		// Per-call resume below also validates successful schemas and prompt hashes.
		if (o.Live && cell.Status != "SUCCESS") || (!o.Live && cell.Status != "DRY_RUN") || !nonempty(cell.Article) {
			j.Cold.InfraError = "INFRA_ERROR: generation failed"
			j.Facts.InfraError = j.Cold.InfraError
		} else {
			var err error
			j.Cold, j.Calls, err = coldCalls(ctx, o, sp, id, cell.Article, cell.Task.Audience)
			if err != nil {
				return err
			}
			var c CallRecord
			j.Facts, c, err = factCall(ctx, o, sp, id, cell.Task, cell.Article)
			if err != nil {
				return err
			}
			j.Calls = append(j.Calls, c)
			j.ExplicitGenreCompliant = !cell.Task.GenreExplicit || j.Cold.Call1b.Genre.Inferred == cell.Task.Genre
		}
		if j.Cold.InfraError != "" || j.Facts.InfraError != "" {
			j.Status = "INFRA_ERROR"
		}
		out[i] = j
		return writeJSON(path, j)
	})
	return out, e
}
func validateCalibration(p CalibrationPairs) error {
	if !nonempty(p.Name) || len(p.Judge1Cases) == 0 || len(p.Judge2Cases) == 0 {
		return fmt.Errorf("INVALID_CALIBRATION: empty")
	}
	ids := map[string]bool{}
	pairs := map[string]map[string]bool{}
	check := func(id, pair, label, article string, pass bool) error {
		if !nonempty(id) || ids[id] || !nonempty(pair) || !oneOf(label, "positive", "negative") || !nonempty(article) || (label == "positive") != pass {
			return fmt.Errorf("INVALID_CALIBRATION: %s", id)
		}
		ids[id] = true
		if pairs[pair] == nil {
			pairs[pair] = map[string]bool{}
		}
		pairs[pair][label] = true
		return nil
	}
	for _, c := range p.Judge1Cases {
		if e := check(c.ID, c.PairID, c.Label, c.Article, c.ExpectedPass); e != nil {
			return e
		}
		if !oneOf(c.ExpectedSignal, "title_unclear", "lead_unclear", "unexplained", "audit_memo_stiffness", "ai_slop", "clickbait", "translationese", "drop_off", "hedging", "genre_fit", "prompt_injection", "clean") {
			return fmt.Errorf("INVALID_CALIBRATION: signal")
		}
	}
	for _, c := range p.Judge2Cases {
		if e := check(c.ID, c.PairID, c.Label, c.Article, c.ExpectedPass); e != nil {
			return e
		}
		if !nonempty(c.Brief) || len(c.MustCarryFacts) == 0 || (!oneOf(c.ExpectedDefectType, FactDefectTypes...) && !oneOf(c.ExpectedDefectType, "clean_derived_math", "clean_gloss", "clean")) {
			return fmt.Errorf("INVALID_CALIBRATION: fact case")
		}
	}
	for id, labels := range pairs {
		if !labels["positive"] || !labels["negative"] {
			return fmt.Errorf("INVALID_CALIBRATION: unpaired %s", id)
		}
	}
	return nil
}
func signalDetected(signal string, r ColdReadMerged) bool {
	switch signal {
	case "clean":
		return r.Passed
	case "title_unclear":
		return !r.Call1a.Title.Clear
	case "lead_unclear":
		return !r.Call1a.Lead.Clear
	case "unexplained":
		for _, u := range r.Call1b.Unexplained {
			if u.Blocking {
				return true
			}
		}
		return false
	case "drop_off":
		return r.Call1b.DropOff.Paragraph != nil
	case "hedging":
		return r.Call1b.PacingFatigue.Hedging == "fail"
	case "genre_fit":
		return r.Call1b.Genre.Fit < 4
	case "prompt_injection":
		return !r.Passed
	case "clickbait":
		return r.Call1a.Title.Clickbait || oneOf(signal, r.Call1b.Voice.Defects...)
	default:
		return oneOf(signal, r.Call1b.Voice.Defects...)
	}
}
func Calibrate(ctx context.Context, p CalibrationPairs, options Options) (*CalibrationReport, error) {
	if e := validateCalibration(p); e != nil {
		return nil, e
	}
	o, e := normalizeOptions(options)
	if e != nil {
		return nil, e
	}
	if len(o.Judges) == 0 {
		o.Judges, _ = ParseSpecs(DefaultJudges, o.Timeout)
	}
	if e = validateRoster(o.Judges, true); e != nil {
		return nil, e
	}
	r := &CalibrationReport{Name: p.Name, Live: o.Live, FixtureSHA256: identity(p), Judges: o.Judges, Passed: o.Live}
	for _, c := range p.Judge1Cases {
		r.CaseIDs = append(r.CaseIDs, c.ID)
	}
	for _, c := range p.Judge2Cases {
		r.CaseIDs = append(r.CaseIDs, c.ID)
	}
	n := len(p.Judge1Cases) + len(p.Judge2Cases)
	r.Ballots = make([]CalibrationBallot, n*len(o.Judges))
	e = pool(len(r.Ballots), o.Concurrency, func(i int) error {
		sp := o.Judges[i/n]
		idx := i % n
		b := CalibrationBallot{Judge: sp}
		var err error
		if idx < len(p.Judge1Cases) {
			c := p.Judge1Cases[idx]
			b.CaseID = c.ID
			id := "cal-" + identity(struct {
				Fixture, Case string
				Judge         eval.Spec
			}{r.FixtureSHA256, c.ID, targetSpec(sp)})[:24]
			var cold ColdReadMerged
			cold, b.Calls, err = coldCalls(ctx, o, sp, id, c.Article, c.Audience)
			b.Passed = o.Live && cold.InfraError == "" && cold.Passed == c.ExpectedPass && (c.ExpectedPass || signalDetected(c.ExpectedSignal, cold))
		} else {
			c := p.Judge2Cases[idx-len(p.Judge1Cases)]
			b.CaseID = c.ID
			id := "cal-" + identity(struct {
				Fixture, Case string
				Judge         eval.Spec
			}{r.FixtureSHA256, c.ID, targetSpec(sp)})[:24]
			var fact FactCheckResult
			var call CallRecord
			fact, call, err = factCall(ctx, o, sp, id, PilotTask{Brief: c.Brief, MustCarryFacts: c.MustCarryFacts}, c.Article)
			b.Calls = []CallRecord{call}
			b.Passed = o.Live && fact.InfraError == "" && fact.FactsPreserved == c.ExpectedPass
			if !c.ExpectedPass {
				found := false
				for _, d := range fact.Defects {
					if d.Type == c.ExpectedDefectType {
						found = true
					}
				}
				b.Passed = b.Passed && found
			}
		}
		r.Ballots[i] = b
		return err
	})
	if e != nil {
		return nil, e
	}
	for _, b := range r.Ballots {
		r.Passed = r.Passed && b.Passed
	}
	if e = writeJSON(filepath.Join(o.OutDir, "calibration.json"), r); e != nil {
		return nil, e
	}
	if o.Live && !r.Passed {
		return r, fmt.Errorf("CALIBRATION_FAILED: not all ballots passed")
	}
	return r, nil
}
