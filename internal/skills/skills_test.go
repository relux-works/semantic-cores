package skills

import (
	"path/filepath"
	"strings"
	"testing"
)

func TestDiscoverAndLoadLiveRuntimeContext(t *testing.T) {
	proj := filepath.Join("..", "..")
	cores, err := DiscoverCores(proj)
	if err != nil || len(cores) != 2 || cores[0].Name != "developer-writer" || cores[1].Name != "writer" {
		t.Fatalf("DiscoverCores unexpected: err=%v cores=%v", err, cores)
	}
	srcs, err := DiscoverSkillSources(proj)
	if err != nil || len(srcs) != 1 || srcs[0].Name != "semantic-core-developer-writer" {
		t.Fatalf("DiscoverSkillSources unexpected: err=%v srcs=%v", err, srcs)
	}

	// Verify writer core loads strictly its runtime CORE.md with zero eval bleed.
	rtWriter, err := LoadRuntimeContext(proj, "writer", nil, false)
	if err != nil {
		t.Fatalf("LoadRuntimeContext(writer) failed: %v", err)
	}
	if len(rtWriter.LoadedPaths) != 1 || !strings.HasSuffix(rtWriter.LoadedPaths[0], filepath.Join("cores", "writer", "CORE.md")) {
		t.Fatalf("expected only writer CORE.md loaded, got %v", rtWriter.LoadedPaths)
	}
	if rtWriter.Evaluation != nil {
		t.Fatalf("expected nil evaluation for writer without opt-in")
	}

	rt, err := LoadRuntimeContext(proj, "developer-writer", nil, false)
	if err != nil {
		t.Fatalf("LoadRuntimeContext failed: %v", err)
	}
	if len(rt.LoadedPaths) != 1 || !strings.HasSuffix(rt.LoadedPaths[0], filepath.Join("cores", "developer-writer", "CORE.md")) {
		t.Fatalf("expected only CORE.md loaded, got %v", rt.LoadedPaths)
	}
	if rt.Evaluation != nil {
		t.Fatalf("expected nil evaluation without opt-in")
	}

	// With evaluation opt-in, eval files stay strictly outside Prompt()
	rtEval, err := LoadRuntimeContext(proj, "developer-writer", nil, true)
	if err != nil {
		t.Fatalf("LoadRuntimeContext(eval) failed: %v", err)
	}
	if rtEval.Evaluation == nil || len(rtEval.Evaluation.Files) == 0 {
		t.Fatalf("expected evaluation files loaded")
	}
	if rtEval.Prompt() != rt.Prompt() {
		t.Fatalf("evaluation opt-in must never mutate runtime Prompt()")
	}
}
