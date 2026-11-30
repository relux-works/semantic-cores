package markers

import (
	"bytes"
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/relux-works/semantic-cores/internal/eval"
)

func TestTagCoreReversibleAndPinnedRealCore(t *testing.T) {
	corePath := filepath.Join("..", "..", "cores", "developer-writer", "CORE.md")
	orig, err := os.ReadFile(corePath)
	if err != nil {
		t.Fatalf("read CORE.md: %v", err)
	}
	tc, err := TagCore(orig, "DW")
	if err != nil {
		t.Fatalf("TagCore failed: %v", err)
	}
	if len(tc.Units) != 12 {
		t.Fatalf("expected 12 units, got %d", len(tc.Units))
	}
	if tc.Units[0].ID != "DW-01" || tc.Units[11].ID != "DW-12" {
		t.Fatalf("unexpected IDs: first=%s last=%s", tc.Units[0].ID, tc.Units[11].ID)
	}
	if !bytes.Contains(tc.TaggedBytes, []byte("1. [DW-01] ")) || !bytes.Contains(tc.TaggedBytes, []byte("12. [DW-12] ")) {
		t.Fatalf("tagged copy missing expected markers")
	}
	recovered, err := UntagCore(tc.TaggedBytes, "DW")
	if err != nil {
		t.Fatalf("UntagCore failed: %v", err)
	}
	if !bytes.Equal(recovered, orig) {
		t.Fatalf("UntagCore did not recover exact original bytes")
	}
	// Refusal: tagging an already-tagged file must fail closed.
	if _, err := TagCore(tc.TaggedBytes, "DW"); err == nil {
		t.Fatalf("expected TagCore to reject already-tagged input")
	}
	// Refusal: non-consecutive numbering must fail closed.
	if _, err := TagCore([]byte("# Bad\n\n1. First.\n\n3. Third.\n"), "DW"); err == nil {
		t.Fatalf("expected TagCore to reject non-consecutive numbering")
	}
}

func TestVerifyResponsePlantedCalibrationControls(t *testing.T) {
	src := []byte("# Sample\n\n1. Open with the concrete problem.\n\n2. State the scope boundary early.\n")
	tc, err := TagCore(src, "DW")
	if err != nil {
		t.Fatalf("TagCore: %v", err)
	}

	// Positive control: valid link + legitimate abstention segment.
	validJSON := "```json\n" + `{
  "segments": [
    {"text": "Latency spiked to 142 ms.", "links": [{"id": "DW-01", "source_quote": "concrete problem"}]},
    {"text": "Details follow.", "links": []}
  ]
}` + "\n```"
	rep := VerifyResponse(ArmTaggedSeg, validJSON, tc)
	if !rep.Passed || rep.ValidLinks != 1 || rep.EmptyLinkSegments != 1 || rep.RuleCounts["DW-01"] != 1 {
		t.Fatalf("expected valid control to pass, got %+v", rep)
	}
	if !strings.Contains(rep.ReconstructedText, "Latency spiked to 142 ms.\n\nDetails follow.") {
		t.Fatalf("unexpected reconstructed text: %q", rep.ReconstructedText)
	}

	// Negative control 1: phantom marker ID (DW-99).
	phantom := `{"segments":[{"text":"Text.","links":[{"id":"DW-99","source_quote":"concrete problem"}]}]}`
	rep = VerifyResponse(ArmTaggedSeg, phantom, tc)
	if rep.Passed || rep.PhantomIDCount != 1 {
		t.Fatalf("expected PHANTOM_MARKER_ID rejection, got %+v", rep)
	}

	// Negative control 2: cross-arm link in clean-seg.
	crossArm := `{"segments":[{"text":"Text.","links":[{"id":"DW-01","source_quote":"concrete problem"}]}]}`
	rep = VerifyResponse(ArmCleanSeg, crossArm, tc)
	if rep.Passed || rep.CrossArmCount != 1 {
		t.Fatalf("expected CROSS_ARM_LINK rejection in clean-seg, got %+v", rep)
	}

	// Negative control 3: mismatched source quote (Rule 2 text attached to DW-01).
	mismatch := `{"segments":[{"text":"Text.","links":[{"id":"DW-01","source_quote":"scope boundary"}]}]}`
	rep = VerifyResponse(ArmTaggedSeg, mismatch, tc)
	if rep.Passed || rep.QuoteMismatchCount != 1 {
		t.Fatalf("expected SOURCE_QUOTE_MISMATCH rejection, got %+v", rep)
	}

	// Negative control 4: fabricated/paraphrased quote.
	fabricated := `{"segments":[{"text":"Text.","links":[{"id":"DW-01","source_quote":"lead with real issue"}]}]}`
	rep = VerifyResponse(ArmTaggedSeg, fabricated, tc)
	if rep.Passed || rep.QuoteMismatchCount != 1 {
		t.Fatalf("expected fabricated quote rejection, got %+v", rep)
	}

	// Negative control 5: marker leaked into article prose text.
	proseLeak := `{"segments":[{"text":"As required by [DW-01], latency spiked.","links":[]}]}`
	rep = VerifyResponse(ArmTaggedSeg, proseLeak, tc)
	if rep.Passed || rep.CrossArmCount != 1 {
		t.Fatalf("expected MARKER_LEAK_IN_PROSE rejection, got %+v", rep)
	}
}

func TestUsageParsersClaudeAndCodex(t *testing.T) {
	claudeRaw := `{"type":"result","is_error":false,"result":"ok","total_cost_usd":0.12,"usage":{"input_tokens":50,"cache_creation_input_tokens":800,"cache_read_input_tokens":1200,"output_tokens":450,"output_tokens_details":{"thinking_tokens":180}}}`
	cu := eval.ParseUsage(eval.HarnessClaude, claudeRaw)
	if !cu.Parsed || cu.InputTokens != 50 || cu.CacheReadTokens != 1200 || cu.CacheCreationTokens != 800 || cu.OutputTokens != 450 || cu.ReasoningTokens != 180 || cu.TotalInputTokens() != 2050 {
		t.Fatalf("unexpected claude usage: %+v", cu)
	}

	codexRaw := strings.Join([]string{
		`{"type":"thread.started","thread_id":"t1"}`,
		`{"type":"item.completed","item":{"id":"i0","type":"reasoning","text":"checking rules"}}`,
		`{"type":"turn.completed","usage":{"input_tokens":16000,"cached_input_tokens":13000,"cache_write_input_tokens":0,"output_tokens":900,"reasoning_output_tokens":500}}`,
	}, "\n")
	xu := eval.ParseUsage(eval.HarnessCodex, codexRaw)
	if !xu.Parsed || xu.InputTokens != 3000 || xu.CacheReadTokens != 13000 || xu.OutputTokens != 900 || xu.ReasoningTokens != 500 || xu.ReasoningChars != len("checking rules") {
		t.Fatalf("unexpected codex usage: %+v", xu)
	}
}

func TestRunDiagnosticDryRunSmoke(t *testing.T) {
	coreDir := filepath.Join("..", "..", "cores", "developer-writer")
	outDir := filepath.Join(t.TempDir(), "marker-out")
	fakeHome := t.TempDir()
	tmpBase := t.TempDir()
	suite := eval.Suite{
		Name: "marker-dry-smoke",
		Core: "developer-writer",
		Tasks: []eval.Task{{
			ID:       "t1",
			Language: "en",
			Kind:     "draft",
			Prompt:   "Write a brief note about cache invalidation.",
		}},
	}
	roster := []eval.Spec{
		{Harness: eval.HarnessClaude, Model: "claude-opus-5-5", Effort: "high"},
		{Harness: eval.HarnessCodex, Model: "gpt-6.1-sol", Effort: "high"},
	}
	man, key, err := RunDiagnostic(context.Background(), RunOptions{
		CoreDir:  coreDir,
		Prefix:   "DW",
		Suite:    suite,
		Roster:   roster,
		OutDir:   outDir,
		Live:     false,
		RealHome: fakeHome,
		TmpBase:  tmpBase,
	})
	if err != nil {
		t.Fatalf("RunDiagnostic dry-run failed: %v", err)
	}
	if len(man.Records) != 6 || len(key.Assignments) != 2 {
		t.Fatalf("expected 6 cell records and 2 blind parity assignments, got %d and %d", len(man.Records), len(key.Assignments))
	}
	for _, r := range man.Records {
		if !r.Verify.Passed {
			t.Errorf("dry-run record %s/%s failed verify: %+v", r.PairID, r.Arm, r.Verify.Violations)
		}
	}
}
