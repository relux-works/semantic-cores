package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/relux-works/semantic-cores/internal/eval"
	"github.com/relux-works/semantic-cores/internal/markers"
	"github.com/relux-works/semantic-cores/internal/resolver"
)

func cmdMarkers(args []string) int {
	if len(args) == 0 {
		fmt.Fprintln(os.Stderr, "usage: semcore markers <tag|verify|run|review> [flags]")
		return 2
	}
	switch args[0] {
	case "tag":
		return cmdMarkersTag(args[1:])
	case "verify":
		return cmdMarkersVerify(args[1:])
	case "run":
		return cmdMarkersRun(args[1:])
	case "review":
		return cmdMarkersReview(args[1:])
	default:
		fmt.Fprintf(os.Stderr, "unknown markers subcommand %q (expected tag, verify, run, review)\n", args[0])
		return 2
	}
}

func cmdMarkersTag(args []string) int {
	fs := flag.NewFlagSet("markers tag", flag.ContinueOnError)
	core := fs.String("core", "cores/developer-writer", "core directory or name")
	prefix := fs.String("prefix", "DW", "marker ID prefix (e.g. DW)")
	outFile := fs.String("out", "", "write disposable tagged copy to path (outside tracked repo)")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	corePath := filepath.Join(resolver.ResolveCoreDir(*core), "CORE.md")
	raw, err := os.ReadFile(corePath)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	tc, err := markers.TagCore(raw, *prefix)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	if *outFile != "" {
		if err := os.MkdirAll(filepath.Dir(*outFile), 0o700); err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		if err := os.WriteFile(*outFile, tc.TaggedBytes, 0o600); err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		fmt.Printf("OK: wrote disposable tagged eval copy (%d units, source_sha=%s, tagged_sha=%s) -> %s\n",
			len(tc.Units), tc.SourceSHA256[:12], tc.TaggedSHA256[:12], *outFile)
		return 0
	}
	fmt.Print(string(tc.TaggedBytes))
	return 0
}

func cmdMarkersVerify(args []string) int {
	fs := flag.NewFlagSet("markers verify", flag.ContinueOnError)
	core := fs.String("core", "cores/developer-writer", "core directory or name")
	prefix := fs.String("prefix", "DW", "marker ID prefix")
	armStr := fs.String("arm", string(markers.ArmTaggedSeg), "arm kind: clean-prod, clean-seg, tagged-seg")
	respFile := fs.String("response", "", "path to raw model response file")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if *respFile == "" {
		fmt.Fprintln(os.Stderr, "usage: semcore markers verify --response FILE [--core CORE] [--prefix DW] [--arm tagged-seg]")
		return 2
	}
	coreBytes, err := os.ReadFile(filepath.Join(resolver.ResolveCoreDir(*core), "CORE.md"))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	tc, err := markers.TagCore(coreBytes, *prefix)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	raw, err := os.ReadFile(*respFile)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	rep := markers.VerifyResponse(markers.ArmKind(*armStr), string(raw), tc)
	data, _ := json.MarshalIndent(rep, "", "  ")
	fmt.Println(string(data))
	if !rep.Passed {
		return 1
	}
	return 0
}

func cmdMarkersRun(args []string) int {
	fs := flag.NewFlagSet("markers run", flag.ContinueOnError)
	suitePath := fs.String("suite", "cores/developer-writer/eval-suite.json", "path to JSON benchmark suite")
	outDir := fs.String("out", "", "isolated output directory (outside tracked paths)")
	core := fs.String("core", "cores/developer-writer", "core directory or name")
	prefix := fs.String("prefix", "DW", "marker ID prefix")
	harnesses := fs.String("harnesses", "claude,codex", "comma-separated harnesses")
	live := fs.Bool("live", false, "explicit opt-in to run live provider CLIs")
	timeout := fs.Duration("timeout", 10*time.Minute, "per-call timeout")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if *outDir == "" {
		fmt.Fprintln(os.Stderr, "usage: semcore markers run --out DIR [--suite FILE] [--core CORE] [--prefix DW] [--harnesses claude,codex] [--live]")
		return 2
	}
	suiteData, err := os.ReadFile(*suitePath)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	var suite eval.Suite
	if err := json.Unmarshal(suiteData, &suite); err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	roster, err := parseRosterFilter(*harnesses)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	man, _, err := markers.RunDiagnostic(context.Background(), markers.RunOptions{
		CoreDir: resolver.ResolveCoreDir(*core),
		Prefix:  *prefix,
		Suite:   suite,
		Roster:  roster,
		OutDir:  *outDir,
		Live:    *live,
		Timeout: *timeout,
	})
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Printf("OK: marker diagnostic run complete (live=%t, cells=%d, out=%s)\n", man.Live, len(man.Records), *outDir)
	return 0
}

func cmdMarkersReview(args []string) int {
	fs := flag.NewFlagSet("markers review", flag.ContinueOnError)
	runDir := fs.String("run-dir", "", "marker diagnostic output directory")
	harnessStr := fs.String("harness", "claude", "reviewer harness (claude, codex, agy)")
	model := fs.String("model", "", "override reviewer model")
	effort := fs.String("effort", "", "override reviewer effort")
	live := fs.Bool("live", false, "explicit opt-in to invoke reviewer CLI")
	timeout := fs.Duration("timeout", 8*time.Minute, "per-review-call timeout")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if *runDir == "" {
		fmt.Fprintln(os.Stderr, "usage: semcore markers review --run-dir DIR --harness claude|codex [--live]")
		return 2
	}
	roster, err := parseRosterFilter(*harnessStr)
	if err != nil || len(roster) != 1 {
		fmt.Fprintf(os.Stderr, "invalid reviewer harness %q\n", *harnessStr)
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
	packetsDir := filepath.Join(*runDir, "link-review-packets")
	entries, err := os.ReadDir(packetsDir)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	reviewed := 0
	for _, e := range entries {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".md") {
			continue
		}
		pairID := strings.TrimSuffix(e.Name(), ".md")
		pkt, err := os.ReadFile(filepath.Join(packetsDir, e.Name()))
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		plan, err := eval.PrepareIsolation(spec, eval.ArmBaseline, "", string(pkt), "", "")
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		if !*live {
			_ = plan.Cleanup()
			reviewed++
			continue
		}
		res, execErr := eval.Execute(context.Background(), plan, *timeout)
		_ = plan.Cleanup()
		if execErr != nil {
			fmt.Fprintf(os.Stderr, "REVIEW_EXEC_FAILED (%s): %v\n", pairID, execErr)
			return 1
		}
		rawOut, err := eval.ExtractText(spec.Harness, res)
		if err != nil {
			fmt.Fprintf(os.Stderr, "REVIEW_EXTRACT_FAILED (%s): %v\n", pairID, err)
			return 1
		}
		cleaned := markers.StripJSONFences(rawOut)
		var parsed map[string]any
		if err := json.Unmarshal([]byte(cleaned), &parsed); err != nil {
			fmt.Fprintf(os.Stderr, "REVIEW_JSON_INVALID (%s): %v\nraw:\n%s\n", pairID, err, rawOut)
			return 1
		}
		parsed["pair_id"] = pairID
		parsed["reviewer_harness"] = string(spec.Harness)
		parsed["reviewer_model"] = spec.Model
		outPath := filepath.Join(*runDir, "link-reviews", fmt.Sprintf("%s__by-%s.json", pairID, spec.Harness))
		if err := eval.WriteJSON0600(outPath, parsed); err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		reviewed++
	}
	fmt.Printf("OK: link review complete (live=%t, pairs=%d, reviewer=%s/%s)\n", *live, reviewed, spec.Harness, spec.Model)
	return 0
}
