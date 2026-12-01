package eval

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func TestValidateSpecGuardrails(t *testing.T) {
	for _, s := range DefaultRoster() {
		if err := ValidateSpec(s); err != nil {
			t.Fatalf("default roster spec %+v rejected: %v", s, err)
		}
	}
	for _, s := range Full13Roster(DefaultLocalURL) {
		if err := ValidateSpec(s); err != nil {
			t.Fatalf("full13 roster spec %+v rejected: %v", s, err)
		}
	}
	// Reject legacy generations, bad URLs, and effort < high
	bad := []Spec{
		{Harness: HarnessClaude, Model: "claude-opus-4-6", Effort: "high"},
		{Harness: HarnessClaude, Model: "claude-opus-5-5", Effort: "low"},
		{Harness: HarnessCodex, Model: "gpt-5.6-sol", Effort: "high"},
		{Harness: HarnessCodex, Model: "gpt-6.1-sol", Effort: "medium"},
		{Harness: HarnessAgy, Model: "gemini-3.8-flash-high", Effort: "high"},
		{Harness: HarnessAgy, Model: "gemini-4-argon-high", Effort: "low"},
		{Harness: HarnessLocal, Model: "", Effort: "high"},
		{Harness: HarnessLocal, Model: "qwen3.8-27b", BaseURL: "ftp://bad"},
	}
	for _, b := range bad {
		if err := ValidateSpec(b); err == nil {
			t.Errorf("expected ValidateSpec to reject %+v", b)
		}
	}
}

func TestScrubEnvStripsAmbientAgentVars(t *testing.T) {
	ambient := []string{
		"PATH=/usr/bin",
		"HOME=/tmp/fakehome",
		"ANTIGRAVITY_CONVERSATION_ID=leak",
		"ANTIGRAVITY_LS_ADDRESS=localhost:9999",
		"ARCHON_SESSION_SELF_TOKEN=secret",
		"CLAUDE_CONFIG_DIR=/home/user/.claude",
		"CODEX_HOME=/home/user/.codex",
	}
	got := ScrubEnv(ambient, map[string]string{"CODEX_HOME": "/tmp/isolated"})
	joined := strings.Join(got, "\n")
	for _, forbidden := range []string{"ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_LS_ADDRESS", "ARCHON_SESSION_SELF_TOKEN", "CLAUDE_CONFIG_DIR"} {
		if strings.Contains(joined, forbidden) {
			t.Errorf("ScrubEnv leaked %s: %s", forbidden, joined)
		}
	}
	if !strings.Contains(joined, "CODEX_HOME=/tmp/isolated") {
		t.Errorf("missing override CODEX_HOME")
	}
}

func TestPrepareIsolationBareAndCleanup(t *testing.T) {
	fakeHome := t.TempDir()
	tmpBase := t.TempDir()
	_ = os.MkdirAll(filepath.Join(fakeHome, ".codex"), 0o700)
	_ = os.WriteFile(filepath.Join(fakeHome, ".codex", "auth.json"), []byte("{}"), 0o600)

	coreText := "# Demo Core\n\n1. Lead with the concrete problem.\n"
	for _, spec := range DefaultRoster() {
		for _, arm := range []Arm{ArmBaseline, ArmCore} {
			plan, err := PrepareIsolation(spec, arm, coreText, "Write a short technical note.", fakeHome, tmpBase)
			if err != nil {
				t.Fatalf("PrepareIsolation(%s, %s) failed: %v", spec.Harness, arm, err)
			}
			// Verify scratch dir mode 0700 and isolated AGENTS.md presence only in core arm
			info, err := os.Stat(plan.ScratchDir)
			if err != nil || info.Mode().Perm() != 0o700 {
				t.Fatalf("expected 0700 scratch dir, got %v err=%v", info, err)
			}
			switch spec.Harness {
			case HarnessCodex:
				agentsPath := filepath.Join(plan.ScratchDir, "codex-home", "AGENTS.md")
				_, statErr := os.Stat(agentsPath)
				if arm == ArmBaseline && statErr == nil {
					t.Errorf("codex baseline must not have AGENTS.md")
				}
				if arm == ArmCore && statErr != nil {
					t.Errorf("codex core arm missing AGENTS.md")
				}
			case HarnessAgy:
				agentsPath := filepath.Join(plan.ScratchDir, "gemini-dir", "config", "AGENTS.md")
				_, statErr := os.Stat(agentsPath)
				if arm == ArmBaseline && statErr == nil {
					t.Errorf("agy baseline must not have config/AGENTS.md")
				}
				if arm == ArmCore && statErr != nil {
					t.Errorf("agy core arm missing config/AGENTS.md")
				}
			}
			if err := plan.Cleanup(); err != nil {
				t.Fatalf("Cleanup failed: %v", err)
			}
			if _, err := os.Stat(plan.ScratchDir); !os.IsNotExist(err) {
				t.Fatalf("scratch dir still exists after Cleanup: %s", plan.ScratchDir)
			}
		}
	}
}

func TestDryRunSuiteAndBlindUnblindRoundTrip(t *testing.T) {
	coreDir := filepath.Join("..", "..", "cores", "developer-writer")
	outDir := filepath.Join(t.TempDir(), "eval-out")
	fakeHome := t.TempDir()
	tmpBase := t.TempDir()

	suite := Suite{
		Name: "dry-run-smoke",
		Core: "developer-writer",
		Tasks: []Task{{
			ID:       "t1",
			Language: "en",
			Kind:     "draft",
			Prompt:   "Write a brief technical note about connection pooling tradeoffs.",
		}},
	}
	manifest, key, err := RunSuite(context.Background(), RunOptions{
		CoreDir:  coreDir,
		Suite:    suite,
		Roster:   DefaultRoster(),
		OutDir:   outDir,
		Live:     false,
		RealHome: fakeHome,
		TmpBase:  tmpBase,
	})
	if err != nil {
		t.Fatalf("RunSuite dry-run failed: %v", err)
	}
	if len(manifest.Records) != 6 || len(key.Assignments) != 3 {
		t.Fatalf("expected 6 records and 3 blind pairs, got %d and %d", len(manifest.Records), len(key.Assignments))
	}

	// Verify unblind mapping
	a := key.Assignments[0]
	winnerLetter := "A"
	if a.ArmB == ArmCore {
		winnerLetter = "B"
	}
	score := JudgeScore{
		PairID:          a.PairID,
		JudgeHarness:    "claude",
		JudgeModel:      "claude-opus-5-5",
		ArmAScores:      map[string]int{"concrete-problem-opening": 2},
		ArmBScores:      map[string]int{"concrete-problem-opening": 1},
		ArmAFactsOK:     true,
		ArmBFactsOK:     true,
		Winner:          winnerLetter,
		Rationale:       "Candidate won cleanly.",
	}
	up, err := Unblind(a, score, MechanicalMetrics{}, MechanicalMetrics{}, 1)
	if err != nil {
		t.Fatalf("Unblind failed: %v", err)
	}
	if up.WinnerArm != "core" {
		t.Fatalf("expected unblinded winner core, got %s", up.WinnerArm)
	}
	md := RenderMarkdownReport("Test Report", []UnblindedPair{up})
	if !strings.Contains(md, "**core**") || !strings.Contains(md, "`claude` / `claude-opus-5-5`") {
		t.Fatalf("markdown report missing winner or judge: %s", md)
	}
}

func TestFullRosterUniquePairIDs(t *testing.T) {
	coreDir := filepath.Join("..", "..", "cores", "developer-writer")
	outDir := filepath.Join(t.TempDir(), "full-roster-out")
	suite := Suite{
		Name: "full-roster-dry",
		Core: "developer-writer",
		Tasks: []Task{{
			ID:       "t1",
			Language: "en",
			Kind:     "draft",
			Prompt:   "Explain cache invalidation.",
		}},
	}
	man, key, err := RunSuite(context.Background(), RunOptions{
		CoreDir:  coreDir,
		Suite:    suite,
		Roster:   FullRoster(),
		OutDir:   outDir,
		Live:     false,
		RealHome: t.TempDir(),
		TmpBase:  t.TempDir(),
	})
	if err != nil {
		t.Fatalf("FullRoster dry-run failed: %v", err)
	}
	if len(man.Records) != 16 || len(key.Assignments) != 8 {
		t.Fatalf("expected 16 records and 8 assignments, got %d and %d", len(man.Records), len(key.Assignments))
	}
	seen := make(map[string]bool)
	for _, a := range key.Assignments {
		if seen[a.PairID] {
			t.Fatalf("duplicate pair_id %q in full roster", a.PairID)
		}
		seen[a.PairID] = true
	}
}

func TestExecuteLocalSerializedAndUsageParsing(t *testing.T) {
	var inFlight int32
	var maxInFlight int32
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		cur := atomic.AddInt32(&inFlight, 1)
		for {
			prev := atomic.LoadInt32(&maxInFlight)
			if cur <= prev || atomic.CompareAndSwapInt32(&maxInFlight, prev, cur) {
				break
			}
		}
		defer atomic.AddInt32(&inFlight, -1)
		time.Sleep(25 * time.Millisecond)

		var req map[string]any
		_ = json.NewDecoder(r.Body).Decode(&req)
		if req["model"] == "fail-500" {
			http.Error(w, "upstream failure", http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{
			"id": "chatcmpl-1",
			"model": "qwen3.8-27b",
			"choices": [{
				"index": 0,
				"finish_reason": "stop",
				"message": {
					"role": "assistant",
					"content": "<think>inline thought</think>\n# Final Article\n\nConcrete lead.",
					"reasoning_content": "step by step reasoning"
				}
			}],
			"usage": {
				"prompt_tokens": 120,
				"completion_tokens": 85,
				"total_tokens": 205,
				"prompt_tokens_details": {"cached_tokens": 20},
				"completion_tokens_details": {"reasoning_tokens": 40}
			}
		}`))
	}))
	defer srv.Close()

	// Fire 3 concurrent ExecuteLocal calls; localExecMu must serialize them (--parallel 1).
	var wg sync.WaitGroup
	errs := make([]error, 3)
	usages := make([]TokenUsage, 3)
	texts := make([]string, 3)
	for i := 0; i < 3; i++ {
		wg.Add(1)
		go func(slot int) {
			defer wg.Done()
			res, u, err := ExecuteLocal(context.Background(), srv.URL, "qwen3.8-27b", "sys", "usr", slot == 1, 5*time.Second)
			errs[slot] = err
			usages[slot] = u
			texts[slot] = res.OutputText
		}(i)
	}
	wg.Wait()
	if got := atomic.LoadInt32(&maxInFlight); got != 1 {
		t.Fatalf("expected serialized local execution (max in-flight=1), got %d", got)
	}
	for i := 0; i < 3; i++ {
		if errs[i] != nil {
			t.Fatalf("call %d failed: %v", i, errs[i])
		}
		if texts[i] != "# Final Article\n\nConcrete lead." {
			t.Fatalf("unexpected cleaned text: %q", texts[i])
		}
		u := usages[i]
		if !u.Parsed || u.InputTokens != 100 || u.CacheReadTokens != 20 || u.OutputTokens != 85 || u.ReasoningTokens != 40 || u.ReasoningChars == 0 {
			t.Fatalf("unexpected local usage: %+v", u)
		}
	}

	// Verify AllowPartialFailures records failed local cells cleanly without aborting RunSuite.
	coreDir := filepath.Join("..", "..", "cores", "developer-writer")
	outDir := filepath.Join(t.TempDir(), "partial-out")
	man, key, err := RunSuite(context.Background(), RunOptions{
		CoreDir: coreDir,
		Suite: Suite{
			Name:  "partial-smoke",
			Core:  "developer-writer",
			Tasks: []Task{{ID: "t1", Language: "en", Kind: "draft", Prompt: "Test."}},
		},
		Roster: []Spec{
			{Harness: HarnessLocal, Model: "qwen3.8-27b", Effort: "high", BaseURL: srv.URL},
			{Harness: HarnessLocal, Model: "fail-500", Effort: "high", BaseURL: srv.URL},
		},
		OutDir:               outDir,
		Live:                 true,
		Timeout:              5 * time.Second,
		AllowPartialFailures: true,
		RealHome:             t.TempDir(),
		TmpBase:              t.TempDir(),
	})
	if err != nil {
		t.Fatalf("RunSuite with AllowPartialFailures failed: %v", err)
	}
	if len(man.Records) != 4 || len(key.Assignments) != 1 {
		t.Fatalf("expected 4 records (2 ok + 2 err) and 1 valid blind assignment, got %d and %d", len(man.Records), len(key.Assignments))
	}
}

func TestExtractAgyJSONAndUsage(t *testing.T) {
	raw := `{"status":"SUCCESS","response":"# Clean Title\n\nBody.","usage":{"input_tokens":500,"cache_read_tokens":100,"output_tokens":320,"thinking_tokens":140}}`
	txt, err := ExtractAgyText(raw)
	if err != nil || txt != "# Clean Title\n\nBody." {
		t.Fatalf("ExtractAgyText failed: txt=%q err=%v", txt, err)
	}
	u := ParseUsage(HarnessAgy, raw)
	if !u.Parsed || u.InputTokens != 500 || u.CacheReadTokens != 100 || u.OutputTokens != 320 || u.ReasoningTokens != 140 {
		t.Fatalf("unexpected agy usage: %+v", u)
	}
	// Plain text fallback
	plain, err := ExtractAgyText("Plain markdown")
	if err != nil || plain != "Plain markdown" {
		t.Fatalf("plain fallback failed: %q err=%v", plain, err)
	}
}
