package resolver

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestResolveLiveDeveloperWriter(t *testing.T) {
	coreDir := filepath.Join("..", "..", "cores", "developer-writer")
	rep, err := Resolve(coreDir)
	if err != nil {
		t.Fatalf("Resolve failed: %v", err)
	}
	if rep.RuntimeInvariantCount != 12 {
		t.Fatalf("expected 12 invariants, got %d", rep.RuntimeInvariantCount)
	}
	if rep.Coverage.CompleteRatio != "12/12" {
		t.Fatalf("expected 12/12 complete ratio, got %s", rep.Coverage.CompleteRatio)
	}
}

func writeMiniCore(t *testing.T, coreMD, taxJSON string, caseFiles map[string]string) string {
	t.Helper()
	dir := t.TempDir()
	_ = os.WriteFile(filepath.Join(dir, "CORE.md"), []byte(coreMD), 0o600)
	_ = os.WriteFile(filepath.Join(dir, "taxonomy.json"), []byte(taxJSON), 0o600)
	_ = os.MkdirAll(filepath.Join(dir, "cases"), 0o700)
	for name, body := range caseFiles {
		_ = os.WriteFile(filepath.Join(dir, "cases", name), []byte(body), 0o600)
	}
	return dir
}

func TestResolveNegativeControls(t *testing.T) {
	validCore := "# Demo\n\n1. Open with a concrete problem.\n"
	validTax := `[{"id":"DEMO-CORE-01","key":"concrete-open","description":"Start with a concrete problem."}]`
	posCase := `{"id":"c-pos","label":"positive","taxonomy":["concrete-open"],"prompt":"good"}`
	negCase := `{"id":"c-neg","label":"negative","taxonomy":["concrete-open"],"prompt":"bad"}`

	// Positive control
	dir := writeMiniCore(t, validCore, validTax, map[string]string{"pos.json": posCase, "neg.json": negCase})
	if _, err := Resolve(dir); err != nil {
		t.Fatalf("valid mini core failed: %v", err)
	}

	// Unknown key
	d1 := writeMiniCore(t, validCore, validTax, map[string]string{
		"pos.json": `{"id":"c-pos","label":"positive","taxonomy":["does-not-exist"],"prompt":"x"}`,
		"neg.json": negCase,
	})
	if _, err := Resolve(d1); err == nil || !strings.Contains(err.Error(), "UNKNOWN_KEY") {
		t.Fatalf("expected UNKNOWN_KEY, got %v", err)
	}

	// Missing negative control
	d2 := writeMiniCore(t, validCore, validTax, map[string]string{"pos.json": posCase})
	if _, err := Resolve(d2); err == nil || !strings.Contains(err.Error(), "INCOMPLETE_CONTROL_COVERAGE") {
		t.Fatalf("expected INCOMPLETE_CONTROL_COVERAGE, got %v", err)
	}

	// Contract ID leaked inside case
	d3 := writeMiniCore(t, validCore, validTax, map[string]string{
		"pos.json": `{"id":"c-pos","label":"positive","taxonomy":["concrete-open"],"prompt":"see DEMO-CORE-01"}`,
		"neg.json": negCase,
	})
	if _, err := Resolve(d3); err == nil || !strings.Contains(err.Error(), "CONTRACT_ID_IN_CASE") {
		t.Fatalf("expected CONTRACT_ID_IN_CASE, got %v", err)
	}

	// Overlong taxonomy description (prevents pasting CORE.md verbatim into taxonomy.json)
	longDesc := strings.Repeat("a", MaxTaxonomyDescriptionRunes+10)
	d4 := writeMiniCore(t, validCore, `[{"id":"DEMO-CORE-01","key":"concrete-open","description":"`+longDesc+`"}]`, map[string]string{"pos.json": posCase, "neg.json": negCase})
	if _, err := Resolve(d4); err == nil || !strings.Contains(err.Error(), "TAXONOMY_DESCRIPTION_TOO_LONG") {
		t.Fatalf("expected TAXONOMY_DESCRIPTION_TOO_LONG, got %v", err)
	}

	// Unnumbered paragraph in CORE.md
	d5 := writeMiniCore(t, "# Demo\n\n1. First rule.\n\nUnnumbered stray paragraph.\n", validTax, map[string]string{"pos.json": posCase, "neg.json": negCase})
	if _, err := Resolve(d5); err == nil || !strings.Contains(err.Error(), "CORE_INVARIANTS_INVALID") {
		t.Fatalf("expected CORE_INVARIANTS_INVALID, got %v", err)
	}

	// Ambiguous taxonomy containers
	d6 := writeMiniCore(t, validCore, `{"contracts":[],"taxonomy":[]}`, map[string]string{"pos.json": posCase, "neg.json": negCase})
	if _, err := Resolve(d6); err == nil || !strings.Contains(err.Error(), "TAXONOMY_AMBIGUOUS") {
		t.Fatalf("expected TAXONOMY_AMBIGUOUS, got %v", err)
	}
}
