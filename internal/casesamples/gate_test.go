package casesamples

import (
	"os"
	"path/filepath"
	"testing"
)

func TestCaseSamplesLiveDeveloperWriter(t *testing.T) {
	coreDir := filepath.Join("..", "..", "cores", "developer-writer")
	rep, err := Gate(coreDir)
	if err != nil {
		t.Fatalf("Gate failed: %v", err)
	}
	if len(rep.Violations) != 0 {
		t.Fatalf("expected 0 violations, got %v", rep.Violations)
	}
	if rep.Samples != 6 || rep.HeldOutSamples != 4 {
		t.Fatalf("expected 6 samples (4 held out), got %d (%d held out)", rep.Samples, rep.HeldOutSamples)
	}
}

func TestCaseSamplesCatchesDroppedFigureAndLeakedSymptom(t *testing.T) {
	tmp := t.TempDir()
	_ = os.MkdirAll(filepath.Join(tmp, "cases"), 0o700)
	_ = os.WriteFile(filepath.Join(tmp, "word-choice.json"), []byte(`{"names":[],"languages":{"en":{"canonical":[]},"ru":{"canonical":[]}}}`), 0o600)
	// Violating states "3" and placeholder "то, что"; satisfying drops "3" (only has "13") and leaks "то, что".
	badCase := `{
  "id": "bad-sample-case",
  "label": "negative",
  "taxonomy": ["named-actor-and-action"],
  "prompt": "test",
  "samples": [
    {
      "id": "s1",
      "language": "ru",
      "held_out": false,
      "violating": {"text": "Сервис теряет 3 запроса из-за того, что очередь переполнена.", "symptoms": ["unnamed-referent"]},
      "satisfying": {"text": "Сервис теряет 13 запросов из-за того, что очередь переполнена."}
    }
  ]
}`
	_ = os.WriteFile(filepath.Join(tmp, "cases", "bad.json"), []byte(badCase), 0o600)
	rep, err := Gate(tmp)
	if err != nil {
		t.Fatalf("unexpected gate error: %v", err)
	}
	codes := map[string]bool{}
	for _, v := range rep.Violations {
		codes[v.Code] = true
	}
	for _, need := range []string{"SAMPLE_LANGUAGE_COVERAGE", "SAMPLE_HELD_OUT_MISSING", "SAMPLE_SYMPTOM_LEAKED", "SAMPLE_TERM_DROPPED"} {
		if !codes[need] {
			t.Errorf("expected violation %s, got %v", need, rep.Violations)
		}
	}
}
