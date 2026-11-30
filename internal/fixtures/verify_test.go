package fixtures

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestVerifyLiveBlogFixtures(t *testing.T) {
	res, err := Verify(filepath.Join("..", "..", "fixtures", "blog"))
	if err != nil {
		t.Fatalf("Verify failed: %v", err)
	}
	if res.Count != 14 {
		t.Fatalf("expected 14 fixtures, got %d", res.Count)
	}
}

func TestVerifyNegativeControls(t *testing.T) {
	tmp := t.TempDir()
	_ = os.MkdirAll(filepath.Join(tmp, "en"), 0o700)
	body := []byte("# Sample\n")
	_ = os.WriteFile(filepath.Join(tmp, "en", "a.md"), body, 0o600)
	sum := sha256.Sum256(body)
	manifest := map[string]any{
		"schema_version":    1,
		"source_repository": "https://github.com/relux-works/blog",
		"pinned_commit":     strings.Repeat("a", 40),
		"pinned_date":       "2026-09-16",
		"files": []map[string]any{{
			"path":        "en/a.md",
			"language":    "en",
			"sha256":      hex.EncodeToString(sum[:]),
			"size_bytes":  len(body),
			"source_path": "posts/a.en.md",
		}},
	}
	raw, _ := json.Marshal(manifest)
	_ = os.WriteFile(filepath.Join(tmp, "manifest.json"), raw, 0o600)

	if _, err := Verify(tmp); err != nil {
		t.Fatalf("valid fixture failed: %v", err)
	}

	// Unmanifested file
	_ = os.WriteFile(filepath.Join(tmp, "en", "extra.md"), []byte("x"), 0o600)
	if _, err := Verify(tmp); err == nil || !strings.Contains(err.Error(), "UNMANIFESTED_FILE") {
		t.Fatalf("expected UNMANIFESTED_FILE, got %v", err)
	}
	_ = os.Remove(filepath.Join(tmp, "en", "extra.md"))

	// Tampered byte (same size -> SHA256_MISMATCH)
	_ = os.WriteFile(filepath.Join(tmp, "en", "a.md"), []byte("# Xample\n"), 0o600)
	if _, err := Verify(tmp); err == nil || !strings.Contains(err.Error(), "SHA256_MISMATCH") {
		t.Fatalf("expected SHA256_MISMATCH, got %v", err)
	}
}
