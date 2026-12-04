// Package eval implements bare-profile, cross-harness A/B evaluation for
// semantic cores across Claude Code, Codex CLI, and Antigravity CLI without
// touching global operator profiles or leaking ambient instructions.
package eval

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

// Harness identifies one supported bare-profile CLI harness.
type Harness string

const (
	HarnessClaude Harness = "claude"
	HarnessCodex  Harness = "codex"
	HarnessAgy    Harness = "agy"
	HarnessLocal  Harness = "local"
)

// Arm identifies the experimental treatment arm.
type Arm string

const (
	ArmBaseline Arm = "baseline"
	ArmCore     Arm = "core"
)

// Spec defines a single bare-profile harness/model/effort target.
type Spec struct {
	Harness         Harness       `json:"harness"`
	Model           string        `json:"model"`
	Effort          string        `json:"effort"`
	BaseURL         string        `json:"base_url,omitempty"`
	DisableThinking bool          `json:"disable_thinking,omitempty"`
	Timeout         time.Duration `json:"timeout_ns,omitempty"`
}

// DefaultRoster returns the ADR-004 flagship 3-harness evaluation roster.
// Antigravity defaults to gemini-4-argon-high (effort=high) for matched
// high-effort latency parity with Opus 5.5 and gpt-6.1-sol; gemini-4-neon-xhigh
// remains fully supported via --model/--effort override.
func DefaultRoster() []Spec {
	return []Spec{
		{Harness: HarnessClaude, Model: "claude-opus-5-5", Effort: "high"},
		{Harness: HarnessCodex, Model: "gpt-6.1-sol", Effort: "high"},
		{Harness: HarnessAgy, Model: "gemini-4-argon-high", Effort: "high"},
	}
}

// FullRoster returns the base 8-model current-generation sweep roster across
// Claude Code, Codex, and Antigravity (argon) at effort=high.
func FullRoster() []Spec {
	return []Spec{
		{Harness: HarnessClaude, Model: "claude-opus-5-5", Effort: "high"},
		{Harness: HarnessClaude, Model: "claude-sonnet-5-5", Effort: "high"},
		{Harness: HarnessClaude, Model: "claude-fable-5-2", Effort: "high"},
		{Harness: HarnessCodex, Model: "gpt-6.1-sol", Effort: "high"},
		{Harness: HarnessCodex, Model: "gpt-6.1-terra", Effort: "high"},
		{Harness: HarnessCodex, Model: "gpt-6-luna", Effort: "high"},
		{Harness: HarnessCodex, Model: "gpt-6-astra", Effort: "high"},
		{Harness: HarnessAgy, Model: "gemini-4-argon-high", Effort: "high"},
	}
}

// ExtensionRoster returns the 5-model Antigravity Gemini 4 + local Qwen3.8-27B
// extension roster (4 remaining Gemini 4 models + 1 local OpenAI-compatible model).
func ExtensionRoster(localURL string) []Spec {
	if strings.TrimSpace(localURL) == "" {
		localURL = DefaultLocalURL
	}
	return []Spec{
		{Harness: HarnessAgy, Model: "gemini-4-neon-high", Effort: "high", Timeout: 12 * time.Minute},
		{Harness: HarnessAgy, Model: "gemini-4-neon-xhigh", Effort: "xhigh", Timeout: 12 * time.Minute},
		{Harness: HarnessAgy, Model: "gemini-4-carbon-high", Effort: "high", Timeout: 10 * time.Minute},
		{Harness: HarnessAgy, Model: "gemini-4-hydrogen-high", Effort: "high", Timeout: 10 * time.Minute},
		{Harness: HarnessLocal, Model: "qwen3.8-27b", Effort: "high", BaseURL: localURL, Timeout: 15 * time.Minute},
	}
}

// Full13Roster returns the combined 13-model roster (8 base + 5 extension).
func Full13Roster(localURL string) []Spec {
	out := make([]Spec, 0, 13)
	out = append(out, FullRoster()...)
	out = append(out, ExtensionRoster(localURL)...)
	return out
}

// ValidateSpec enforces current-generation model and minimum-effort guardrails
// across all locally enabled tiers (rejecting legacy generations and effort < high).
func ValidateSpec(s Spec) error {
	switch s.Harness {
	case HarnessClaude:
		if !strings.HasPrefix(s.Model, "claude-opus-5-5") &&
			!strings.HasPrefix(s.Model, "claude-sonnet-5-5") &&
			!strings.HasPrefix(s.Model, "claude-fable-5-2") {
			return fmt.Errorf("UNSUPPORTED_MODEL: claude harness requires current-gen 5.x model (got %q)", s.Model)
		}
		if s.Effort != "high" && s.Effort != "xhigh" && s.Effort != "max" {
			return fmt.Errorf("UNSUPPORTED_EFFORT: claude harness requires effort >= high (got %q)", s.Effort)
		}
	case HarnessCodex:
		if !strings.HasPrefix(s.Model, "gpt-6.1-sol") &&
			!strings.HasPrefix(s.Model, "gpt-6.1-terra") &&
			!strings.HasPrefix(s.Model, "gpt-6-luna") &&
			!strings.HasPrefix(s.Model, "gpt-6-astra") {
			return fmt.Errorf("UNSUPPORTED_MODEL: codex harness requires current-gen gpt-6* model (got %q)", s.Model)
		}
		if s.Effort != "high" && s.Effort != "xhigh" && s.Effort != "max" {
			return fmt.Errorf("UNSUPPORTED_EFFORT: codex harness requires effort >= high (got %q)", s.Effort)
		}
	case HarnessAgy:
		if !strings.HasPrefix(s.Model, "gemini-4-neon") &&
			!strings.HasPrefix(s.Model, "gemini-4-argon") &&
			!strings.HasPrefix(s.Model, "gemini-4-carbon") &&
			!strings.HasPrefix(s.Model, "gemini-4-hydrogen") {
			return fmt.Errorf("UNSUPPORTED_MODEL: agy harness requires gemini-4-{neon,argon,carbon,hydrogen}* (got %q)", s.Model)
		}
		if s.Effort != "high" && s.Effort != "xhigh" && s.Effort != "max" {
			return fmt.Errorf("UNSUPPORTED_EFFORT: agy harness requires effort >= high (got %q)", s.Effort)
		}
	case HarnessLocal:
		if strings.TrimSpace(s.Model) == "" {
			return fmt.Errorf("UNSUPPORTED_MODEL: local harness requires non-empty model name")
		}
		if s.BaseURL != "" && !strings.HasPrefix(s.BaseURL, "http://") && !strings.HasPrefix(s.BaseURL, "https://") {
			return fmt.Errorf("INVALID_LOCAL_URL: %q must start with http:// or https://", s.BaseURL)
		}
	default:
		return fmt.Errorf("UNSUPPORTED_HARNESS: %q (expected claude, codex, agy, or local)", s.Harness)
	}
	return nil
}

const (
	baseSystemInstruction = "You are a technical writer. Follow the user's instructions faithfully, preserve all supplied technical facts and target language, and output only the requested Markdown article with no preamble or commentary."
	codexBareConfig       = "[features]\nmemories = false\nmulti_agent = false\n"
)

// ScrubEnv strips all inherited agent/profile/sanctuary environment variables so
// bare-profile runs never inherit ambient sessions, rules, or config dirs.
func ScrubEnv(ambient []string, overrides map[string]string) []string {
	keep := map[string]bool{
		"PATH":    true,
		"HOME":    true,
		"USER":    true,
		"LOGNAME": true,
		"LANG":    true,
		"LC_ALL":  true,
		"TMPDIR":  true,
	}
	envMap := make(map[string]string)
	for _, kv := range ambient {
		idx := strings.IndexByte(kv, '=')
		if idx <= 0 {
			continue
		}
		k, v := kv[:idx], kv[idx+1:]
		if keep[k] {
			envMap[k] = v
		}
	}
	if envMap["LANG"] == "" {
		envMap["LANG"] = "C.UTF-8"
	}
	for k, v := range overrides {
		envMap[k] = v
	}
	out := make([]string, 0, len(envMap))
	for k, v := range envMap {
		out = append(out, k+"="+v)
	}
	return out
}

func isInside(child, parent string) bool {
	c, err1 := filepath.EvalSymlinks(child)
	p, err2 := filepath.EvalSymlinks(parent)
	if err1 != nil || err2 != nil {
		c, p = filepath.Clean(child), filepath.Clean(parent)
	}
	rel, err := filepath.Rel(p, c)
	if err != nil {
		return false
	}
	return rel == "." || (rel != ".." && !strings.HasPrefix(rel, ".."+string(os.PathSeparator)))
}

func hasGitAncestor(dir string) bool {
	cur := filepath.Clean(dir)
	for {
		if _, err := os.Lstat(filepath.Join(cur, ".git")); err == nil {
			return true
		}
		parent := filepath.Dir(cur)
		if parent == cur {
			return false
		}
		cur = parent
	}
}

// IsolationPlan describes a single ephemeral bare-profile execution setup.
type IsolationPlan struct {
	Spec              Spec     `json:"spec"`
	Arm               Arm      `json:"arm"`
	ScratchDir        string   `json:"scratch_dir"`
	WorkDir           string   `json:"work_dir"`
	Binary            string   `json:"binary"`
	Args              []string `json:"args"`
	EnvKeys           []string `json:"env_keys"`
	CoreBytes         int      `json:"core_bytes"`
	OutputFile        string   `json:"output_file,omitempty"`
	LocalEndpoint     string   `json:"local_endpoint,omitempty"`
	localSystemPrompt string
	localUserPrompt   string
	authSymlink       string
	env               []string
	stdinText         string
}

// Cleanup removes any temporary auth symlink and deletes the scratch directory.
func (p *IsolationPlan) Cleanup() error {
	var errs []error
	if p.authSymlink != "" {
		if info, err := os.Lstat(p.authSymlink); err == nil && info.Mode()&os.ModeSymlink != 0 {
			if err := os.Remove(p.authSymlink); err != nil {
				errs = append(errs, err)
			}
		}
	}
	if p.ScratchDir != "" {
		if err := os.RemoveAll(p.ScratchDir); err != nil {
			errs = append(errs, err)
		}
	}
	return errors.Join(errs...)
}

// PrepareIsolation builds an ephemeral 0700 bare-profile directory outside $HOME
// and outside any Git repository, returning an executable IsolationPlan.
func PrepareIsolation(spec Spec, arm Arm, coreText, userPrompt, realHome, tmpBase string) (*IsolationPlan, error) {
	return PrepareIsolationWithBase(spec, arm, baseSystemInstruction, coreText, userPrompt, realHome, tmpBase)
}

// PrepareIsolationWithBase is identical to PrepareIsolation but allows callers
// (such as segmented marker diagnostics) to supply a tailored neutral base prompt.
func PrepareIsolationWithBase(spec Spec, arm Arm, baseSys, coreText, userPrompt, realHome, tmpBase string) (*IsolationPlan, error) {
	if strings.TrimSpace(baseSys) == "" {
		baseSys = baseSystemInstruction
	}
	if err := ValidateSpec(spec); err != nil {
		return nil, err
	}
	if arm != ArmBaseline && arm != ArmCore {
		return nil, fmt.Errorf("INVALID_ARM: %q", arm)
	}
	if arm == ArmCore && strings.TrimSpace(coreText) == "" {
		return nil, errors.New("CORE_EMPTY: core arm requires non-empty CORE.md")
	}
	if tmpBase == "" {
		tmpBase = os.TempDir()
	}
	absTmp, err := filepath.Abs(tmpBase)
	if err != nil {
		return nil, err
	}
	if realHome == "" {
		realHome, _ = os.UserHomeDir()
	}
	if realHome != "" && isInside(absTmp, realHome) {
		return nil, fmt.Errorf("SCRATCH_HOME: temp dir %q must not be inside real HOME %q", absTmp, realHome)
	}
	if hasGitAncestor(absTmp) {
		return nil, fmt.Errorf("SCRATCH_GIT: temp dir %q must not be inside a git repository", absTmp)
	}

	scratch, err := os.MkdirTemp(absTmp, "semcore-bare-")
	if err != nil {
		return nil, err
	}
	if err := os.Chmod(scratch, 0o700); err != nil {
		_ = os.RemoveAll(scratch)
		return nil, err
	}
	workDir := filepath.Join(scratch, "work")
	if err := os.Mkdir(workDir, 0o700); err != nil {
		_ = os.RemoveAll(scratch)
		return nil, err
	}

	plan := &IsolationPlan{
		Spec:       spec,
		Arm:        arm,
		ScratchDir: scratch,
		WorkDir:    workDir,
	}
	if arm == ArmCore {
		plan.CoreBytes = len(coreText)
	}

	overrides := map[string]string{
		"TMPDIR": absTmp,
	}
	if realHome != "" {
		overrides["HOME"] = realHome
	}

	switch spec.Harness {
	case HarnessClaude:
		sysPrompt := baseSys
		if arm == ArmCore {
			sysPrompt = baseSys + "\n\nApply these writing invariants strictly:\n\n" + coreText
		}
		plan.Binary = "claude"
		plan.Args = []string{
			"--print",
			"--output-format", "json",
			"--model", spec.Model,
			"--effort", spec.Effort,
			"--setting-sources", "",
			"--strict-mcp-config",
			"--disable-slash-commands",
			"--tools", "",
			"--no-session-persistence",
			"--system-prompt", sysPrompt,
		}
		plan.stdinText = userPrompt

	case HarnessCodex:
		codexHome := filepath.Join(scratch, "codex-home")
		if err := os.Mkdir(codexHome, 0o700); err != nil {
			_ = plan.Cleanup()
			return nil, err
		}
		if err := os.WriteFile(filepath.Join(codexHome, "config.toml"), []byte(codexBareConfig), 0o600); err != nil {
			_ = plan.Cleanup()
			return nil, err
		}
		// Symlink auth.json read-only reference without ever reading/copying/hashing credentials.
		realAuth := filepath.Join(realHome, ".codex", "auth.json")
		if _, err := os.Stat(realAuth); err == nil {
			authLink := filepath.Join(codexHome, "auth.json")
			if err := os.Symlink(realAuth, authLink); err != nil {
				_ = plan.Cleanup()
				return nil, err
			}
			plan.authSymlink = authLink
		}
		if arm == ArmCore {
			if err := os.WriteFile(filepath.Join(codexHome, "AGENTS.md"), []byte(coreText), 0o600); err != nil {
				_ = plan.Cleanup()
				return nil, err
			}
		}
		outFile := filepath.Join(scratch, "last-message.md")
		plan.OutputFile = outFile
		overrides["CODEX_HOME"] = codexHome
		plan.Binary = "codex"
		plan.Args = []string{
			"exec",
			"--skip-git-repo-check",
			"--sandbox", "read-only",
			"--ephemeral",
			"--ignore-rules",
			"-m", spec.Model,
			"-c", fmt.Sprintf("model_reasoning_effort=%q", spec.Effort),
			"-o", outFile,
			"--json",
			"-",
		}
		plan.stdinText = baseSys + "\n\n" + userPrompt

	case HarnessAgy:
		geminiDir := filepath.Join(scratch, "gemini-dir")
		cfgDir := filepath.Join(geminiDir, "config")
		skillsDir := filepath.Join(cfgDir, "skills")
		appDataDir := filepath.Join(scratch, "agy-app-data")
		for _, d := range []string{geminiDir, cfgDir, skillsDir, appDataDir} {
			if err := os.MkdirAll(d, 0o700); err != nil {
				_ = plan.Cleanup()
				return nil, err
			}
		}
		if err := os.WriteFile(filepath.Join(cfgDir, "config.json"), []byte("{}\n"), 0o600); err != nil {
			_ = plan.Cleanup()
			return nil, err
		}
		if err := os.WriteFile(filepath.Join(cfgDir, "mcp_config.json"), []byte(""), 0o600); err != nil {
			_ = plan.Cleanup()
			return nil, err
		}
		if arm == ArmCore {
			if err := os.WriteFile(filepath.Join(cfgDir, "AGENTS.md"), []byte(coreText), 0o600); err != nil {
				_ = plan.Cleanup()
				return nil, err
			}
		}
		overrides["ANTIGRAVITY_APP_DATA_DIR"] = appDataDir
		overrides["AGY_CLI_DISABLE_AUTO_UPDATE"] = "true"
		plan.Binary = "agy"
		fullPrompt := baseSys + "\n\n" + userPrompt
		plan.Args = []string{
			"--gemini_dir", geminiDir,
			"--disable-slash-commands",
			"--model", spec.Model,
		}
		if spec.Effort != "" &&
			!strings.HasSuffix(spec.Model, "-low") &&
			!strings.HasSuffix(spec.Model, "-medium") &&
			!strings.HasSuffix(spec.Model, "-high") &&
			!strings.HasSuffix(spec.Model, "-xhigh") {
			plan.Args = append(plan.Args, "--effort", spec.Effort)
		}
		plan.Args = append(plan.Args,
			"--output-format", "json",
			"--print", fullPrompt,
		)

	case HarnessLocal:
		endpoint := strings.TrimSpace(spec.BaseURL)
		if endpoint == "" {
			endpoint = DefaultLocalURL
		}
		sysPrompt := baseSys
		if arm == ArmCore {
			sysPrompt = baseSys + "\n\nApply these writing invariants strictly:\n\n" + coreText
		}
		plan.Binary = "http-local"
		plan.LocalEndpoint = endpoint
		plan.localSystemPrompt = sysPrompt
		plan.localUserPrompt = userPrompt
	}

	plan.env = ScrubEnv(os.Environ(), overrides)
	plan.EnvKeys = make([]string, 0, len(plan.env))
	for _, kv := range plan.env {
		if idx := strings.IndexByte(kv, '='); idx > 0 {
			plan.EnvKeys = append(plan.EnvKeys, kv[:idx])
		}
	}
	return plan, nil
}

// ExecResult captures raw command outputs and wall timing.
type ExecResult struct {
	ExitCode   int
	DurationMs int64
	Stdout     string
	Stderr     string
	OutputText string
}

// Execute runs an IsolationPlan with a timeout. Caller must invoke plan.Cleanup().
func Execute(ctx context.Context, plan *IsolationPlan, timeout time.Duration) (ExecResult, error) {
	if timeout <= 0 {
		timeout = 10 * time.Minute
	}
	if plan.Spec.Harness == HarnessLocal {
		res, _, err := ExecuteLocal(ctx, plan.LocalEndpoint, plan.Spec.Model, plan.localSystemPrompt, plan.localUserPrompt, plan.Spec.DisableThinking, timeout)
		return res, err
	}
	runCtx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	binPath, err := exec.LookPath(plan.Binary)
	if err != nil {
		return ExecResult{}, fmt.Errorf("BINARY_MISSING: %s: %w", plan.Binary, err)
	}
	cmd := exec.CommandContext(runCtx, binPath, plan.Args...)
	cmd.Dir = plan.WorkDir
	cmd.Env = plan.env
	if plan.stdinText != "" {
		cmd.Stdin = strings.NewReader(plan.stdinText)
	}
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	start := time.Now()
	runErr := cmd.Run()
	elapsed := time.Since(start).Milliseconds()

	exitCode := 0
	if runErr != nil {
		var exitErr *exec.ExitError
		if errors.As(runErr, &exitErr) {
			exitCode = exitErr.ExitCode()
		} else {
			exitCode = -1
		}
	}
	res := ExecResult{
		ExitCode:   exitCode,
		DurationMs: elapsed,
		Stdout:     stdout.String(),
		Stderr:     stderr.String(),
	}
	if plan.OutputFile != "" {
		if data, err := os.ReadFile(plan.OutputFile); err == nil {
			res.OutputText = strings.TrimSpace(string(data))
		}
	}
	if runErr != nil {
		return res, fmt.Errorf("EXEC_FAILED (%s exit=%d): %w", plan.Binary, exitCode, runErr)
	}
	return res, nil
}

// ExecuteLive is the shared execution entry point for explicitly opted-in evaluators.
// Callers enforce the --live boundary before invoking this function.
func ExecuteLive(ctx context.Context, plan *IsolationPlan, timeout time.Duration) (ExecResult, error) {
	return Execute(ctx, plan, timeout)
}
