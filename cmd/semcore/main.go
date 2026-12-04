// Command semcore provides deterministic offline gates, runtime core loading,
// and bare-profile A/B evaluation for relux-works/semantic-cores.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"github.com/relux-works/semantic-cores/internal/cases"
	"github.com/relux-works/semantic-cores/internal/casesamples"
	"github.com/relux-works/semantic-cores/internal/eval"
	"github.com/relux-works/semantic-cores/internal/fixtures"
	"github.com/relux-works/semantic-cores/internal/profiles"
	"github.com/relux-works/semantic-cores/internal/resolver"
	"github.com/relux-works/semantic-cores/internal/runtimeplane"
	"github.com/relux-works/semantic-cores/internal/skills"
	"github.com/relux-works/semantic-cores/internal/wordchoice"
	"github.com/relux-works/semantic-cores/internal/writereval"
)

func main() {
	os.Exit(run(os.Args[1:]))
}

func usage() {
	fmt.Fprintln(os.Stderr, `semcore — Semantic Cores CLI (Go stdlib)

Usage:
  semcore check [--project DIR] [--core NAME]
  semcore gate-runtime-plane [CORE_PATH] [--max-bytes N] [--skill-dir DIR] [--max-skill-bytes N]
  semcore validate-cases [CASES_DIR]
  semcore resolver [CORE_PATH] [--output FILE]
  semcore gate-word-choice <TEXT_FILE> --language LANG [--core CORE] [--format text|json]
  semcore gate-case-samples [CORE_PATH] [--format text|json]
  semcore gate-profiles [--project DIR]
  semcore verify-fixtures [FIXTURE_DIR]
  semcore pin-fixtures <COMMIT> [OUTPUT_DIR]
  semcore runtime [--project DIR] [--core NAME] [--role-guidance FILE]... [--evaluation] [--json]
  semcore discover [--project DIR]
  semcore writer-eval {calibrate|run|judge|report|blind-export} [--help]
  semcore eval run --suite FILE --out DIR [--core CORE] [--harnesses claude,codex,agy] [--live] [--timeout 10m]
  semcore eval judge --run-dir DIR --harness claude|codex|agy [--model M] [--effort E] [--live]
  semcore eval report --run-dir DIR [--out FILE]
  semcore markers tag [--core CORE] [--prefix DW] [--out FILE]
  semcore markers verify --response FILE [--core CORE] [--prefix DW] [--arm tagged-seg]
  semcore markers run --out DIR [--suite FILE] [--core CORE] [--prefix DW] [--harnesses claude,codex] [--live]
  semcore markers review --run-dir DIR --harness claude|codex [--live]`)
}

func run(args []string) int {
	if len(args) == 0 {
		usage()
		return 2
	}
	switch args[0] {
	case "check":
		return cmdCheck(args[1:])
	case "gate-runtime-plane":
		return cmdGateRuntimePlane(args[1:])
	case "validate-cases":
		return cmdValidateCases(args[1:])
	case "resolver":
		return cmdResolver(args[1:])
	case "gate-word-choice":
		return cmdGateWordChoice(args[1:])
	case "gate-case-samples":
		return cmdGateCaseSamples(args[1:])
	case "gate-profiles":
		return cmdGateProfiles(args[1:])
	case "verify-fixtures":
		return cmdVerifyFixtures(args[1:])
	case "pin-fixtures":
		return cmdPinFixtures(args[1:])
	case "runtime", "load":
		return cmdRuntime(args[1:])
	case "discover":
		return cmdDiscover(args[1:])
	case "writer-eval":
		return cmdWriterEval(args[1:])
	case "eval":
		return cmdEval(args[1:])
	case "markers":
		return cmdMarkers(args[1:])
	case "-h", "--help", "help":
		usage()
		return 0
	default:
		fmt.Fprintf(os.Stderr, "unknown subcommand %q\n", args[0])
		usage()
		return 2
	}
}

func cmdCheck(args []string) int {
	fs := flag.NewFlagSet("check", flag.ContinueOnError)
	proj := fs.String("project", ".", "project root")
	coreName := fs.String("core", "developer-writer", "core name")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	coreDir := filepath.Join(*proj, "cores", *coreName)
	coreFile := filepath.Join(coreDir, "CORE.md")
	skillDir := filepath.Join(*proj, "agents", "skills", "semantic-core-"+*coreName)

	viols, coreBytes, err := runtimeplane.GateCore(coreFile, runtimeplane.DefaultCoreMaxBytes)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	if len(viols) > 0 {
		for _, v := range viols {
			fmt.Fprintln(os.Stderr, v.Format())
		}
		return 1
	}
	fmt.Printf("OK: runtime plane clean: %s (%d/%d bytes)\n", coreFile, coreBytes, runtimeplane.DefaultCoreMaxBytes)

	if _, statErr := os.Stat(skillDir); statErr == nil {
		sv, sb, err := runtimeplane.GateSkill(skillDir, runtimeplane.DefaultSkillMaxBytes)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		if len(sv) > 0 {
			for _, v := range sv {
				fmt.Fprintln(os.Stderr, v.Format())
			}
			return 1
		}
		fmt.Printf("OK: runtime skill clean: %s (%d/%d bytes)\n", filepath.Join(skillDir, "SKILL.md"), sb, runtimeplane.DefaultSkillMaxBytes)
	}

	caseList, err := cases.ValidateDir(filepath.Join(coreDir, "cases"))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Printf("OK: validated %d case files\n", len(caseList))

	rep, err := resolver.Resolve(coreDir)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Printf("OK: resolver coverage %s (%d invariants)\n", rep.Coverage.CompleteRatio, rep.RuntimeInvariantCount)

	csRep, err := casesamples.Gate(coreDir)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	if len(csRep.Violations) > 0 {
		for _, v := range csRep.Violations {
			fmt.Fprintln(os.Stderr, v.Format())
		}
		return 1
	}
	fmt.Printf("OK: contrastive controls hold: %s\n", csRep.Summary())

	if err := profiles.Gate(*proj); err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Println("OK: writer profile packages match; CORE.md bytes identical")

	fixDir := filepath.Join(*proj, "fixtures", "blog")
	if _, statErr := os.Stat(fixDir); statErr == nil {
		res, err := fixtures.Verify(fixDir)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		fmt.Printf("OK: verified %d fixtures at pinned commit %s\n", res.Count, res.PinnedCommit)
	}

	rt, err := skills.LoadRuntimeContext(*proj, *coreName, nil, false)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Printf("OK: runtime loader read %d file (%d bytes)\n", len(rt.LoadedPaths), len(rt.Prompt()))
	return 0
}

func cmdGateRuntimePlane(args []string) int {
	fs := flag.NewFlagSet("gate-runtime-plane", flag.ContinueOnError)
	maxBytes := fs.Int("max-bytes", runtimeplane.DefaultCoreMaxBytes, "max allowed CORE.md bytes")
	skillDir := fs.String("skill-dir", "", "optional runtime skill directory to scan")
	maxSkillBytes := fs.Int("max-skill-bytes", runtimeplane.DefaultSkillMaxBytes, "max allowed SKILL.md bytes")
	var reordered, pos []string
	for i := 0; i < len(args); i++ {
		if strings.HasPrefix(args[i], "-") {
			reordered = append(reordered, args[i])
			if !strings.Contains(args[i], "=") && i+1 < len(args) {
				i++
				reordered = append(reordered, args[i])
			}
		} else {
			pos = append(pos, args[i])
		}
	}
	if err := fs.Parse(reordered); err != nil {
		return 2
	}
	if len(pos) > 1 {
		fmt.Fprintf(os.Stderr, "GATE_ARGS_INVALID: expected at most 1 core path, got %d\n", len(pos))
		return 2
	}
	target := "cores/developer-writer"
	if len(pos) == 1 {
		target = pos[0]
	}
	coreFile := runtimeplane.ResolveCoreFile(target)
	viols, size, err := runtimeplane.GateCore(coreFile, *maxBytes)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	if *skillDir != "" {
		sv, _, err := runtimeplane.GateSkill(*skillDir, *maxSkillBytes)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		viols = append(viols, sv...)
	}
	if len(viols) > 0 {
		for _, v := range viols {
			fmt.Fprintln(os.Stderr, v.Format())
		}
		return 1
	}
	fmt.Printf("OK: runtime plane clean: %s (%d/%d bytes)\n", coreFile, size, *maxBytes)
	return 0
}

func cmdValidateCases(args []string) int {
	fs := flag.NewFlagSet("validate-cases", flag.ContinueOnError)
	if err := fs.Parse(args); err != nil {
		return 2
	}
	dir := "cores/developer-writer/cases"
	if fs.NArg() > 0 {
		dir = fs.Arg(0)
	}
	list, err := cases.ValidateDir(dir)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Printf("OK: validated %d case files\n", len(list))
	return 0
}

func cmdResolver(args []string) int {
	fs := flag.NewFlagSet("resolver", flag.ContinueOnError)
	outPath := fs.String("output", "", "also write JSON coverage report to path")
	var reordered, pos []string
	for i := 0; i < len(args); i++ {
		if strings.HasPrefix(args[i], "-") {
			reordered = append(reordered, args[i])
			if !strings.Contains(args[i], "=") && i+1 < len(args) {
				i++
				reordered = append(reordered, args[i])
			}
		} else {
			pos = append(pos, args[i])
		}
	}
	if err := fs.Parse(reordered); err != nil {
		return 2
	}
	target := "cores/developer-writer"
	if len(pos) > 0 {
		target = pos[0]
	}
	rep, err := resolver.Resolve(resolver.ResolveCoreDir(target))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	data, err := json.MarshalIndent(rep, "", "  ")
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	data = append(data, '\n')
	if *outPath != "" {
		if err := os.WriteFile(*outPath, data, 0o644); err != nil {
			fmt.Fprintf(os.Stderr, "REPORT_WRITE_ERROR: %s: %v\n", *outPath, err)
			return 1
		}
	}
	fmt.Print(string(data))
	return 0
}

func cmdGateWordChoice(args []string) int {
	fs := flag.NewFlagSet("gate-word-choice", flag.ContinueOnError)
	lang := fs.String("language", "", "target language (en, ru, uk, hy, ka)")
	core := fs.String("core", "cores/developer-writer", "core directory or name")
	format := fs.String("format", "text", "output format: text or json")
	// Allow positional file either before or after flags.
	var reordered []string
	var pos []string
	for i := 0; i < len(args); i++ {
		if strings.HasPrefix(args[i], "-") {
			reordered = append(reordered, args[i])
			if !strings.Contains(args[i], "=") && i+1 < len(args) {
				i++
				reordered = append(reordered, args[i])
			}
		} else {
			pos = append(pos, args[i])
		}
	}
	if err := fs.Parse(reordered); err != nil {
		return 2
	}
	if len(pos) == 0 || *lang == "" {
		fmt.Fprintln(os.Stderr, "usage: semcore gate-word-choice <TEXT_FILE> --language LANG [--core CORE] [--format text|json]")
		return 2
	}
	rep, err := wordchoice.GateFile(pos[0], *lang, resolver.ResolveCoreDir(*core))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	if *format == "json" {
		data, _ := json.MarshalIndent(rep, "", "  ")
		fmt.Println(string(data))
	} else if len(rep.Violations) > 0 {
		for _, v := range rep.Violations {
			fmt.Fprintln(os.Stderr, v.Format(pos[0]))
		}
		fmt.Fprintf(os.Stderr, "summary: %s\n", rep.Summary())
	} else {
		fmt.Printf("OK: word choice clean: %s (%s)\n", pos[0], rep.Summary())
	}
	if len(rep.Violations) > 0 {
		return 1
	}
	return 0
}

func cmdGateCaseSamples(args []string) int {
	fs := flag.NewFlagSet("gate-case-samples", flag.ContinueOnError)
	format := fs.String("format", "text", "text or json")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	target := "cores/developer-writer"
	if fs.NArg() > 0 {
		target = fs.Arg(0)
	}
	rep, err := casesamples.Gate(resolver.ResolveCoreDir(target))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	if *format == "json" {
		data, _ := json.MarshalIndent(rep, "", "  ")
		fmt.Println(string(data))
	} else if len(rep.Violations) > 0 {
		for _, v := range rep.Violations {
			fmt.Fprintln(os.Stderr, v.Format())
		}
		fmt.Fprintf(os.Stderr, "summary: %s\n", rep.Summary())
	} else {
		fmt.Printf("OK: contrastive controls hold: %s\n", rep.Summary())
	}
	if len(rep.Violations) > 0 {
		return 1
	}
	return 0
}

func cmdGateProfiles(args []string) int {
	fs := flag.NewFlagSet("gate-profiles", flag.ContinueOnError)
	proj := fs.String("project", ".", "project root")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if err := profiles.Gate(*proj); err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Println("OK: writer profile packages match; CORE.md bytes identical")
	return 0
}

func cmdVerifyFixtures(args []string) int {
	fs := flag.NewFlagSet("verify-fixtures", flag.ContinueOnError)
	if err := fs.Parse(args); err != nil {
		return 2
	}
	dir := "fixtures/blog"
	if fs.NArg() > 0 {
		dir = fs.Arg(0)
	}
	res, err := fixtures.Verify(dir)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Printf("OK: verified %d fixtures at pinned commit %s\n", res.Count, res.PinnedCommit)
	return 0
}

func cmdPinFixtures(args []string) int {
	fs := flag.NewFlagSet("pin-fixtures", flag.ContinueOnError)
	repo := fs.String("repo", "https://github.com/relux-works/blog", "source repository URL")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if fs.NArg() < 1 {
		fmt.Fprintln(os.Stderr, "usage: semcore pin-fixtures [--repo URL] <40-char-commit> [output-dir]")
		return 2
	}
	outDir := "fixtures/blog"
	if fs.NArg() > 1 {
		outDir = fs.Arg(1)
	}
	count, err := fixtures.PinBlog(*repo, fs.Arg(0), outDir)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Printf("OK: pinned %d fixtures from %s@%s into %s\n", count, *repo, fs.Arg(0), outDir)
	return 0
}

type multiFlag []string

func (m *multiFlag) String() string { return strings.Join(*m, ",") }
func (m *multiFlag) Set(v string) error {
	*m = append(*m, v)
	return nil
}

func cmdRuntime(args []string) int {
	fs := flag.NewFlagSet("runtime", flag.ContinueOnError)
	proj := fs.String("project", ".", "project root")
	coreName := fs.String("core", skills.DefaultCore, "core name")
	var guidance multiFlag
	fs.Var(&guidance, "role-guidance", "optional role guidance file (repeatable)")
	includeEval := fs.Bool("evaluation", false, "explicitly load evaluation documents")
	asJSON := fs.Bool("json", false, "output JSON metadata")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	rt, err := skills.LoadRuntimeContext(*proj, *coreName, guidance, *includeEval)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	if *asJSON {
		payload := map[string]any{
			"core":              rt.Core.Name,
			"runtime_path":      rt.Core.RuntimePath,
			"role_guidance":     rt.RoleGuidance,
			"evaluation_opt_in": rt.Evaluation != nil,
			"loaded_paths":      rt.LoadedPaths,
			"prompt":            rt.Prompt(),
		}
		data, _ := json.MarshalIndent(payload, "", "  ")
		fmt.Println(string(data))
		return 0
	}
	p := rt.Prompt()
	if !strings.HasSuffix(p, "\n") {
		p += "\n"
	}
	fmt.Print(p)
	return 0
}

func cmdDiscover(args []string) int {
	fs := flag.NewFlagSet("discover", flag.ContinueOnError)
	proj := fs.String("project", ".", "project root")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	cores, err := skills.DiscoverCores(*proj)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	srcs, err := skills.DiscoverSkillSources(*proj)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	names := make([]string, len(cores))
	for i, c := range cores {
		names[i] = c.Name
	}
	data, _ := json.MarshalIndent(map[string]any{"cores": names, "skills": srcs}, "", "  ")
	fmt.Println(string(data))
	return 0
}

func cmdEval(args []string) int {
	if len(args) == 0 {
		usage()
		return 2
	}
	switch args[0] {
	case "run":
		return cmdEvalRun(args[1:])
	case "judge":
		return cmdEvalJudge(args[1:])
	case "report":
		return cmdEvalReport(args[1:])
	default:
		fmt.Fprintf(os.Stderr, "unknown eval subcommand %q\n", args[0])
		return 2
	}
}

func parseRosterFilter(filter string) ([]eval.Spec, error) {
	all := eval.DefaultRoster()
	if strings.TrimSpace(filter) == "" || filter == "all" {
		return all, nil
	}
	byName := make(map[eval.Harness]eval.Spec, len(all))
	for _, s := range all {
		byName[s.Harness] = s
	}
	var out []eval.Spec
	for _, tok := range strings.Split(filter, ",") {
		h := eval.Harness(strings.TrimSpace(tok))
		spec, ok := byName[h]
		if !ok {
			return nil, fmt.Errorf("UNSUPPORTED_HARNESS: %q", tok)
		}
		out = append(out, spec)
	}
	return out, nil
}

func cmdEvalRun(args []string) int {
	fs := flag.NewFlagSet("eval run", flag.ContinueOnError)
	suitePath := fs.String("suite", "", "path to JSON benchmark suite")
	outDir := fs.String("out", "", "isolated output directory (outside tracked paths)")
	core := fs.String("core", "cores/developer-writer", "core directory or name")
	harnesses := fs.String("harnesses", "all", "comma-separated harnesses (all, claude, codex, agy, local/openai-compat)")
	rosterMode := fs.String("roster", "default", "roster preset: default (3), full (8), extension (5: 4 Gemini-4 + local), full13 (13)")
	localURL := fs.String("local-url", eval.DefaultLocalURL, "OpenAI-compatible /v1/chat/completions endpoint for local harness")
	localNoThink := fs.Bool("local-no-think", false, "pass chat_template_kwargs.enable_thinking=false to local OpenAI-compatible servers")
	continueOnErr := fs.Bool("continue-on-error", false, "record per-cell errors/timeouts in manifest instead of aborting the run")
	live := fs.Bool("live", false, "explicit opt-in to run live provider CLIs / local endpoint")
	timeout := fs.Duration("timeout", 10*time.Minute, "default per-call timeout")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if *suitePath == "" || *outDir == "" {
		fmt.Fprintln(os.Stderr, "usage: semcore eval run --suite FILE --out DIR [--core CORE] [--roster default|full|extension|full13] [--local-url URL] [--harnesses ...] [--continue-on-error] [--live]")
		return 2
	}
	raw, err := os.ReadFile(*suitePath)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	var suite eval.Suite
	if err := json.Unmarshal(raw, &suite); err != nil {
		fmt.Fprintf(os.Stderr, "SUITE_INVALID: %v\n", err)
		return 1
	}
	var baseRoster []eval.Spec
	switch *rosterMode {
	case "default":
		baseRoster = eval.DefaultRoster()
	case "full":
		baseRoster = eval.FullRoster()
	case "extension":
		baseRoster = eval.ExtensionRoster(*localURL)
	case "full13":
		baseRoster = eval.Full13Roster(*localURL)
	default:
		fmt.Fprintf(os.Stderr, "unknown --roster %q (expected default, full, extension, or full13)\n", *rosterMode)
		return 2
	}
	allowed := make(map[eval.Harness]bool)
	if strings.TrimSpace(*harnesses) != "" && strings.TrimSpace(*harnesses) != "all" {
		for _, tok := range strings.Split(*harnesses, ",") {
			t := strings.TrimSpace(tok)
			if t == "" || t == "all" {
				continue
			}
			if t == "openai-compat" {
				t = string(eval.HarnessLocal)
			}
			allowed[eval.Harness(t)] = true
		}
	}
	var roster []eval.Spec
	for _, sp := range baseRoster {
		if len(allowed) == 0 || allowed[sp.Harness] {
			if sp.Harness == eval.HarnessLocal && *localNoThink {
				sp.DisableThinking = true
			}
			roster = append(roster, sp)
		}
	}
	if len(roster) == 0 {
		fmt.Fprintf(os.Stderr, "no models selected for roster=%q harnesses=%q\n", *rosterMode, *harnesses)
		return 1
	}
	manifest, _, err := eval.RunSuite(context.Background(), eval.RunOptions{
		CoreDir:              resolver.ResolveCoreDir(*core),
		Suite:                suite,
		Roster:               roster,
		OutDir:               *outDir,
		Live:                 *live,
		Timeout:              *timeout,
		AllowPartialFailures: *continueOnErr,
	})
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Printf("OK: eval run complete (live=%t, records=%d, out=%s)\n", manifest.Live, len(manifest.Records), *outDir)
	return 0
}

func cmdEvalJudge(args []string) int {
	fs := flag.NewFlagSet("eval judge", flag.ContinueOnError)
	runDir := fs.String("run-dir", "", "eval run output directory")
	harnessStr := fs.String("harness", "claude", "judge harness (claude, codex, agy)")
	model := fs.String("model", "", "override judge model (defaults to roster default)")
	effort := fs.String("effort", "", "override judge effort")
	concurrency := fs.Int("concurrency", 4, "max concurrent judge calls")
	live := fs.Bool("live", false, "explicit opt-in to invoke judge CLI")
	timeout := fs.Duration("timeout", 10*time.Minute, "per-judge-call timeout")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if *runDir == "" {
		fmt.Fprintln(os.Stderr, "usage: semcore eval judge --run-dir DIR --harness claude|codex|agy [--concurrency N] [--live]")
		return 2
	}
	roster, err := parseRosterFilter(*harnessStr)
	if err != nil || len(roster) != 1 {
		fmt.Fprintf(os.Stderr, "invalid judge harness %q\n", *harnessStr)
		return 1
	}
	spec := roster[0]
	if *model != "" {
		spec.Model = *model
	}
	if *effort != "" {
		spec.Effort = *effort
	}
	if err := eval.ValidateSpec(spec); err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	if *concurrency < 1 {
		*concurrency = 1
	}

	packetsDir := filepath.Join(*runDir, "judge-packets")
	entries, err := os.ReadDir(packetsDir)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	var packetNames []string
	for _, e := range entries {
		if !e.IsDir() && strings.HasSuffix(e.Name(), ".md") {
			packetNames = append(packetNames, e.Name())
		}
	}
	errs := make([]error, len(packetNames))
	sem := make(chan struct{}, *concurrency)
	var wg sync.WaitGroup
	for idx, name := range packetNames {
		wg.Add(1)
		go func(slot int, fname string) {
			defer wg.Done()
			sem <- struct{}{}
			defer func() { <-sem }()
			pairID := strings.TrimSuffix(fname, ".md")
			packetBytes, err := os.ReadFile(filepath.Join(packetsDir, fname))
			if err != nil {
				errs[slot] = err
				return
			}
			plan, err := eval.PrepareIsolation(spec, eval.ArmBaseline, "", string(packetBytes), "", "")
			if err != nil {
				errs[slot] = err
				return
			}
			if !*live {
				_ = plan.Cleanup()
				return
			}
			res, execErr := eval.Execute(context.Background(), plan, *timeout)
			_ = plan.Cleanup()
			if execErr != nil {
				errs[slot] = fmt.Errorf("JUDGE_EXEC_FAILED (%s): %w", pairID, execErr)
				return
			}
			rawOut, err := eval.ExtractText(spec.Harness, res)
			if err != nil {
				errs[slot] = fmt.Errorf("JUDGE_EXTRACT_FAILED (%s): %w", pairID, err)
				return
			}
			cleaned := strings.TrimSpace(rawOut)
			if strings.HasPrefix(cleaned, "```") {
				lines := strings.Split(cleaned, "\n")
				if len(lines) >= 3 && strings.HasPrefix(lines[len(lines)-1], "```") {
					cleaned = strings.Join(lines[1:len(lines)-1], "\n")
				}
			}
			var score eval.JudgeScore
			if err := json.Unmarshal([]byte(cleaned), &score); err != nil {
				errs[slot] = fmt.Errorf("JUDGE_JSON_INVALID (%s): %w\nraw:\n%s", pairID, err, rawOut)
				return
			}
			score.PairID = pairID
			score.JudgeHarness = string(spec.Harness)
			score.JudgeModel = spec.Model
			outPath := filepath.Join(*runDir, "judgments", fmt.Sprintf("%s__by-%s.json", pairID, spec.Harness))
			if err := eval.WriteJSON0600(outPath, score); err != nil {
				errs[slot] = err
				return
			}
		}(idx, name)
	}
	wg.Wait()
	for _, e := range errs {
		if e != nil {
			fmt.Fprintln(os.Stderr, e)
			return 1
		}
	}
	fmt.Printf("OK: judge complete (live=%t, pairs=%d, judge=%s/%s)\n", *live, len(packetNames), spec.Harness, spec.Model)
	return 0
}

func cmdEvalReport(args []string) int {
	fs := flag.NewFlagSet("eval report", flag.ContinueOnError)
	runDir := fs.String("run-dir", "", "eval run output directory")
	outFile := fs.String("out", "", "optional markdown report output path")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if *runDir == "" {
		fmt.Fprintln(os.Stderr, "usage: semcore eval report --run-dir DIR [--out FILE]")
		return 2
	}
	mData, err := os.ReadFile(filepath.Join(*runDir, "manifest.json"))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	var manifest eval.RunManifest
	if err := json.Unmarshal(mData, &manifest); err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	kData, err := os.ReadFile(filepath.Join(*runDir, "blind-key.json"))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	var key eval.BlindKey
	if err := json.Unmarshal(kData, &key); err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	assignByPair := make(map[string]eval.BlindAssignment, len(key.Assignments))
	for _, a := range key.Assignments {
		assignByPair[a.PairID] = a
	}
	mechByKey := make(map[string]eval.MechanicalMetrics, len(manifest.Records))
	for _, r := range manifest.Records {
		mechByKey[r.PairID+"|"+string(r.Arm)] = r.Mechanical
	}
	jEntries, err := os.ReadDir(filepath.Join(*runDir, "judgments"))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	var pairs []eval.UnblindedPair
	for _, e := range jEntries {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".json") {
			continue
		}
		jData, err := os.ReadFile(filepath.Join(*runDir, "judgments", e.Name()))
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		var score eval.JudgeScore
		if err := json.Unmarshal(jData, &score); err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		assign, ok := assignByPair[score.PairID]
		if !ok {
			fmt.Fprintf(os.Stderr, "UNKNOWN_PAIR: %s\n", score.PairID)
			return 1
		}
		invCount := len(score.ArmAScores)
		if len(score.ArmBScores) > invCount {
			invCount = len(score.ArmBScores)
		}
		up, err := eval.Unblind(assign, score, mechByKey[score.PairID+"|baseline"], mechByKey[score.PairID+"|core"], invCount)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		pairs = append(pairs, up)
	}
	md := eval.RenderMarkdownReport("Blinded Bare-Profile A/B Report — "+manifest.SuiteName, pairs)
	if *outFile != "" {
		if err := os.WriteFile(*outFile, []byte(md), 0o644); err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
	}
	fmt.Print(md)
	return 0
}

// cmdWriterEval exposes the reference-free writer protocol. All model execution
// remains behind an explicit --live flag in the package runner.
func cmdWriterEval(args []string) int {
	if len(args) == 0 {
		fmt.Fprintln(os.Stderr, "writer-eval requires calibrate, run, judge, report, or blind-export")
		return 2
	}
	sub := args[0]
	if sub != "calibrate" && sub != "run" && sub != "judge" && sub != "report" && sub != "blind-export" {
		fmt.Fprintf(os.Stderr, "unknown writer-eval subcommand %q\n", sub)
		return 2
	}
	fs := flag.NewFlagSet("writer-eval "+sub, flag.ContinueOnError)
	var suite, pairs, runDir, out, outDir, keyOut, model, tasks, arms, models, judges, project string
	var live, resume bool
	var concurrency, samples int
	var timeout time.Duration
	switch sub {
	case "calibrate", "run", "judge":
		fs.BoolVar(&live, "live", false, "explicitly opt in to live model calls")
		fs.BoolVar(&resume, "resume", false, "resume successful matching cells and calls")
		fs.IntVar(&concurrency, "concurrency", 4, "bounded concurrent cells")
		fs.DurationVar(&timeout, "timeout", 8*time.Minute, "timeout per isolated model call")
		if sub == "run" {
			fs.StringVar(&suite, "suite", "", "pilot suite JSON")
			fs.StringVar(&tasks, "tasks", "", "comma-separated task IDs")
			fs.StringVar(&arms, "arms", "bare,developer-writer,writer", "comparison arms")
			fs.StringVar(&models, "models", writereval.DefaultModels, "harness:model:effort specs")
			fs.IntVar(&samples, "samples", 3, "replicates per task/model/arm")
			fs.StringVar(&project, "project", ".", "project root containing cores")
		} else {
			fs.StringVar(&judges, "judges", writereval.DefaultJudges, "two independent harness:model:effort judge specs")
		}
		if sub == "judge" {
			fs.StringVar(&runDir, "run-dir", "", "existing run directory; place live calibration.json here before live scoring")
		} else {
			fs.StringVar(&out, "out", "", "artifact directory outside Git; defaults to a fresh temp directory")
		}
		if sub == "calibrate" {
			fs.StringVar(&pairs, "pairs", "", "minimal-pair calibration JSON")
		}
	case "report":
		fs.StringVar(&runDir, "run-dir", "", "existing run directory")
		fs.StringVar(&out, "out", "", "Markdown report file (stdout when omitted)")
	case "blind-export":
		fs.StringVar(&runDir, "run-dir", "", "existing run directory")
		fs.StringVar(&tasks, "tasks", "", "required comma-separated task IDs")
		fs.StringVar(&model, "model", "", "optional writer model or harness:model:effort filter")
		fs.StringVar(&outDir, "out-dir", "", "empty human packet directory")
		fs.StringVar(&keyOut, "key-out", "", "sealed JSON key outside every Git repository and packet directory")
	}
	if e := fs.Parse(args[1:]); e != nil {
		return 2
	}
	if fs.NArg() != 0 {
		fmt.Fprintln(os.Stderr, "WRITER_EVAL_ARGS_INVALID: unexpected positional arguments")
		return 2
	}
	if (sub == "run" || sub == "calibrate" || sub == "judge") && (concurrency < 1 || timeout <= 0 || (sub == "run" && samples < 1)) {
		fmt.Fprintln(os.Stderr, "WRITER_EVAL_ARGS_INVALID: concurrency, timeout, and samples must be positive")
		return 2
	}
	csv := func(s string) []string {
		if strings.TrimSpace(s) == "" {
			return nil
		}
		parts := strings.Split(s, ",")
		for i := range parts {
			parts[i] = strings.TrimSpace(parts[i])
		}
		return parts
	}
	opts := writereval.Options{Project: project, OutDir: out, RunDir: runDir, Live: live, Resume: resume, Concurrency: concurrency, Samples: samples, Timeout: timeout, Arms: csv(arms), Tasks: csv(tasks)}
	var e error
	if models != "" {
		opts.Models, e = writereval.ParseSpecs(models, timeout)
	}
	if e == nil && judges != "" {
		opts.Judges, e = writereval.ParseSpecs(judges, timeout)
	}
	if e != nil {
		fmt.Fprintln(os.Stderr, e)
		return 2
	}
	if (sub == "run" && suite == "") || (sub == "calibrate" && pairs == "") || ((sub == "judge" || sub == "report" || sub == "blind-export") && runDir == "") {
		fmt.Fprintln(os.Stderr, "WRITER_EVAL_ARGS_INVALID: missing required input path")
		return 2
	}
	if (sub == "run" || sub == "calibrate") && out == "" {
		opts.OutDir, e = os.MkdirTemp("", "writer-eval-"+sub+"-")
		if e != nil {
			fmt.Fprintln(os.Stderr, e)
			return 1
		}
	}
	switch sub {
	case "run":
		var s writereval.PilotSuite
		s, e = writereval.LoadSuite(suite)
		if e == nil {
			_, e = writereval.Run(context.Background(), s, opts)
		}
	case "calibrate":
		var p writereval.CalibrationPairs
		p, e = writereval.LoadCalibrationPairs(pairs)
		if e == nil {
			_, e = writereval.Calibrate(context.Background(), p, opts)
		}
	case "judge":
		_, e = writereval.Judge(context.Background(), opts)
	case "report":
		var report string
		report, e = writereval.Report(runDir)
		if e == nil {
			if out == "" {
				fmt.Print(report)
			} else {
				e = os.WriteFile(out, []byte(report), 0o600)
			}
		}
	case "blind-export":
		_, e = writereval.BlindExport(writereval.BlindExportOptions{RunDir: runDir, OutDir: outDir, KeyOut: keyOut, Tasks: csv(tasks), Model: model})
	}
	if e != nil {
		fmt.Fprintln(os.Stderr, e)
		return 1
	}
	if sub != "report" {
		dest := opts.OutDir
		if sub == "judge" {
			dest = runDir
		}
		if sub == "blind-export" {
			dest = outDir
		}
		fmt.Printf("OK: writer-eval %s artifacts: %s (live=%t)\n", sub, dest, live)
	}
	return 0
}
