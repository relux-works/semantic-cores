package profiles

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestGateLiveProfilesPass(t *testing.T) {
	if err := Gate(filepath.Join("..", "..")); err != nil {
		t.Fatalf("Gate failed: %v", err)
	}
}

func TestGateCatchesCoreDriftAndDuplicateKeys(t *testing.T) {
	root := t.TempDir()
	_ = os.MkdirAll(filepath.Join(root, "cores", "developer-writer"), 0o700)
	_ = os.WriteFile(filepath.Join(root, "cores", "developer-writer", "CORE.md"), []byte("# Core\n\n1. Rule.\n"), 0o600)

	for _, p := range expectedProfiles {
		ctxDir := filepath.Join(root, "agents", "profiles", p.name, "context")
		_ = os.MkdirAll(ctxDir, 0o700)
		_ = os.WriteFile(filepath.Join(ctxDir, "PROFILE.md"), []byte("Profile: "+p.name+"\n"), 0o600)
		if p.name == "semantic-cores-devwriter" {
			_ = os.WriteFile(filepath.Join(ctxDir, "CORE.md"), []byte("# Core\n\n1. DRIFT.\n"), 0o600)
			_ = os.WriteFile(filepath.Join(root, "agents", "profiles", p.name, "agent-context.json"), []byte(`{
  "schema_version": 1,
  "name": "semantic-cores-devwriter",
  "version": "1.0.0",
  "context": { "modules": [
    {"path": "PROFILE.md", "class": "root", "environments": ["codex_cli"]},
    {"path": "CORE.md", "class": "root", "environments": ["codex_cli"]}
  ] }
}`), 0o600)
		} else {
			_ = os.WriteFile(filepath.Join(root, "agents", "profiles", p.name, "agent-context.json"), []byte(`{
  "schema_version": 1,
  "name": "semantic-cores-writer-baseline",
  "version": "1.0.0",
  "context": { "modules": [
    {"path": "PROFILE.md", "class": "root", "environments": ["codex_cli"]}
  ] }
}`), 0o600)
		}
	}

	if err := Gate(root); err == nil || !strings.Contains(err.Error(), "CORE_DRIFT") {
		t.Fatalf("expected CORE_DRIFT, got %v", err)
	}

	// Fix CORE copy, inject duplicate JSON key
	_ = os.WriteFile(filepath.Join(root, "agents", "profiles", "semantic-cores-devwriter", "context", "CORE.md"), []byte("# Core\n\n1. Rule.\n"), 0o600)
	_ = os.WriteFile(filepath.Join(root, "agents", "profiles", "semantic-cores-writer-baseline", "agent-context.json"), []byte(`{"schema_version":1,"schema_version":1}`), 0o600)
	if err := Gate(root); err == nil || !strings.Contains(err.Error(), "MANIFEST_INVALID") {
		t.Fatalf("expected MANIFEST_INVALID on duplicate key, got %v", err)
	}
}
