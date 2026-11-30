package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestCLICheckAndSubcommands(t *testing.T) {
	proj := filepath.Join("..", "..")
	if code := run([]string{"check", "--project", proj, "--core", "developer-writer"}); code != 0 {
		t.Fatalf("semcore check exited %d", code)
	}
	if code := run([]string{"runtime", "--project", proj, "--core", "developer-writer", "--json"}); code != 0 {
		t.Fatalf("semcore runtime exited %d", code)
	}
	if code := run([]string{"discover", "--project", proj}); code != 0 {
		t.Fatalf("semcore discover exited %d", code)
	}

	tmp := t.TempDir()

	// Verify resolver accepts --output after positional core path
	covOut := filepath.Join(tmp, "coverage.json")
	if code := run([]string{"resolver", filepath.Join(proj, "cores", "developer-writer"), "--output", covOut}); code != 0 {
		t.Fatalf("semcore resolver with trailing --output exited %d", code)
	}
	if info, err := os.Stat(covOut); err != nil || info.Size() == 0 {
		t.Fatalf("expected non-empty coverage report at %s: err=%v", covOut, err)
	}

	// Dry-run eval smoke via CLI
	suiteFile := filepath.Join(tmp, "suite.json")
	_ = os.WriteFile(suiteFile, []byte(`{"name":"cli-smoke","core":"developer-writer","tasks":[{"id":"smoke","language":"en","kind":"draft","prompt":"Explain cache invalidation tradeoffs."}]}`), 0o600)
	outDir := filepath.Join(tmp, "out")
	if code := run([]string{"eval", "run", "--suite", suiteFile, "--out", outDir, "--core", filepath.Join(proj, "cores", "developer-writer")}); code != 0 {
		t.Fatalf("semcore eval run dry-run exited %d", code)
	}
}
