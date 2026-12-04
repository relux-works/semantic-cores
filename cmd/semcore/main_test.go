package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/relux-works/semantic-cores/internal/resolver"
)

func TestCLICheckAndSubcommands(t *testing.T) {
	proj := filepath.Join("..", "..")
	if code := run([]string{"check", "--project", proj, "--core", "developer-writer"}); code != 0 {
		t.Fatalf("semcore check exited %d", code)
	}
	if code := run([]string{"runtime", "--project", proj, "--core", "developer-writer", "--json"}); code != 0 {
		t.Fatalf("semcore runtime exited %d", code)
	}
	if code := run([]string{"runtime", "--project", proj, "--core", "writer", "--json"}); code != 0 {
		t.Fatalf("semcore runtime writer exited %d", code)
	}
	if code := run([]string{"discover", "--project", proj}); code != 0 {
		t.Fatalf("semcore discover exited %d", code)
	}

	// Verify writer CORE.md passes <= 3500 B gate in both flag orders and parses as 11 invariants.
	writerCore := filepath.Join(proj, "cores", "writer", "CORE.md")
	if code := run([]string{"gate-runtime-plane", "--max-bytes", "3500", writerCore}); code != 0 {
		t.Fatalf("gate-runtime-plane flag-first failed for writer: %d", code)
	}
	if code := run([]string{"gate-runtime-plane", writerCore, "--max-bytes", "3500"}); code != 0 {
		t.Fatalf("gate-runtime-plane trailing-flag failed for writer: %d", code)
	}
	nInv, err := resolver.CountRuntimeInvariants(filepath.Join(proj, "cores", "writer"))
	if err != nil || nInv != 11 {
		t.Fatalf("expected 11 runtime invariants in cores/writer/CORE.md, got n=%d err=%v", nInv, err)
	}

	// Verify all 5 composable writer mixins pass <= 800 B runtime-plane gate and have 4 consecutive invariants.
	mixins := []string{
		"voice-systems-engineer",
		"evidence-benchmarks",
		"voice-field-notes",
		"lens-agent-harness",
		"lens-startup-builder",
	}
	for _, m := range mixins {
		mixinDir := filepath.Join(proj, "cores", "writer-mixins", m)
		mixinCore := filepath.Join(mixinDir, "CORE.md")
		if code := run([]string{"gate-runtime-plane", "--max-bytes", "800", mixinCore}); code != 0 {
			t.Fatalf("gate-runtime-plane flag-first failed for mixin %s: %d", m, code)
		}
		if code := run([]string{"gate-runtime-plane", mixinCore, "--max-bytes", "800"}); code != 0 {
			t.Fatalf("gate-runtime-plane trailing-flag failed for mixin %s: %d", m, code)
		}
		mInv, mErr := resolver.CountRuntimeInvariants(mixinDir)
		if mErr != nil || mInv != 4 {
			t.Fatalf("expected 4 runtime invariants in mixin %s, got n=%d err=%v", m, mInv, mErr)
		}
	}

	tmp := t.TempDir()

	// Negative control: oversized 850 B mixin fails --max-bytes 800.
	overMixin := filepath.Join(tmp, "OVER-MIXIN.md")
	_ = os.WriteFile(overMixin, []byte("# Over Mixin\n\n1. "+strings.Repeat("a", 850)+"\n"), 0o600)
	if code := run([]string{"gate-runtime-plane", "--max-bytes", "800", overMixin}); code == 0 {
		t.Fatalf("expected oversized mixin to fail --max-bytes 800")
	}

	// Negative controls: oversized 3600 B core fails --max-bytes 3500 in BOTH flag orders; extra positional rejected.
	overCore := filepath.Join(tmp, "OVER.md")
	_ = os.WriteFile(overCore, []byte("# Over\n\n1. "+strings.Repeat("a", 3600)+"\n"), 0o600)
	if code := run([]string{"gate-runtime-plane", "--max-bytes", "3500", overCore}); code == 0 {
		t.Fatalf("expected oversized core to fail flag-first --max-bytes 3500")
	}
	if code := run([]string{"gate-runtime-plane", overCore, "--max-bytes", "3500"}); code == 0 {
		t.Fatalf("expected oversized core to fail trailing --max-bytes 3500")
	}
	if code := run([]string{"gate-runtime-plane", writerCore, overCore}); code != 2 {
		t.Fatalf("expected exit 2 on extra positional core path, got %d", code)
	}

	// Negative control: unnumbered paragraph rejected by CountRuntimeInvariants.
	badDir := filepath.Join(tmp, "bad-core")
	_ = os.MkdirAll(badDir, 0o700)
	_ = os.WriteFile(filepath.Join(badDir, "CORE.md"), []byte("# Bad\n\n1. First rule.\n\nStray paragraph.\n"), 0o600)
	if _, err := resolver.CountRuntimeInvariants(badDir); err == nil || !strings.Contains(err.Error(), "CORE_INVARIANTS_INVALID") {
		t.Fatalf("expected CORE_INVARIANTS_INVALID on unnumbered paragraph, got %v", err)
	}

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
