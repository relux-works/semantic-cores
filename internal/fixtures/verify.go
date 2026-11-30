// Package fixtures verifies pinned offline fixture snapshots against manifest.json.
package fixtures

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io/fs"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"unicode/utf8"
)

// Error is a named, fail-closed fixture verification error.
type Error struct {
	Code   string
	Source string
	Detail string
}

func (e *Error) Error() string {
	if e.Source != "" {
		return fmt.Sprintf("%s: %s: %s", e.Code, e.Source, e.Detail)
	}
	return fmt.Sprintf("%s: %s", e.Code, e.Detail)
}

// Entry is one validated file entry from manifest.json.
type Entry struct {
	Path       string
	Language   string
	SHA256     string
	SizeBytes  int64
	SourcePath string
}

// Result reports verified fixture count and pinned commit.
type Result struct {
	Count        int
	PinnedCommit string
}

var (
	sha1Re   = regexp.MustCompile(`^[0-9a-fA-F]{40}$`)
	sha256Re = regexp.MustCompile(`^[0-9a-fA-F]{64}$`)
)

func isSymlink(p string) bool {
	info, err := os.Lstat(p)
	return err == nil && info.Mode()&os.ModeSymlink != 0
}

func safeRelPath(raw, source, field string) (string, error) {
	if raw == "" {
		return "", &Error{Code: "FILE_ENTRY_INVALID", Source: source, Detail: field + " must be a non-empty string"}
	}
	if strings.ContainsRune(raw, 0) {
		return "", &Error{Code: "FILE_PATH_INVALID", Detail: "embedded NUL in " + field}
	}
	if strings.ContainsRune(raw, '\\') {
		return "", &Error{Code: "FILE_PATH_INVALID", Source: source, Detail: field + " must use POSIX separators"}
	}
	if strings.HasPrefix(raw, "/") {
		return "", &Error{Code: "FILE_PATH_INVALID", Source: source, Detail: fmt.Sprintf("unsafe relative %s %q", field, raw)}
	}
	parts := strings.Split(raw, "/")
	for _, part := range parts {
		if part == "" || part == "." || part == ".." {
			return "", &Error{Code: "FILE_PATH_INVALID", Source: source, Detail: fmt.Sprintf("unsafe relative %s %q", field, raw)}
		}
	}
	cleaned := path.Clean(raw)
	if cleaned != raw {
		return "", &Error{Code: "FILE_PATH_INVALID", Source: source, Detail: fmt.Sprintf("non-canonical relative %s %q", field, raw)}
	}
	return cleaned, nil
}

func loadManifest(root string) (string, []Entry, error) {
	if isSymlink(root) {
		return "", nil, &Error{Code: "SYMLINK_NOT_ALLOWED", Detail: "fixture root"}
	}
	info, err := os.Stat(root)
	if err != nil {
		if os.IsNotExist(err) {
			return "", nil, &Error{Code: "FIXTURE_ROOT_MISSING", Source: root, Detail: "fixture directory does not exist"}
		}
		return "", nil, &Error{Code: "FIXTURE_ROOT_INVALID", Source: root, Detail: err.Error()}
	}
	if !info.IsDir() {
		return "", nil, &Error{Code: "FIXTURE_ROOT_INVALID", Source: root, Detail: "fixture path is not a directory"}
	}

	manifestPath := filepath.Join(root, "manifest.json")
	if isSymlink(manifestPath) {
		return "", nil, &Error{Code: "SYMLINK_NOT_ALLOWED", Detail: "manifest.json"}
	}
	data, err := os.ReadFile(manifestPath)
	if err != nil {
		if os.IsNotExist(err) {
			return "", nil, &Error{Code: "MANIFEST_MISSING", Detail: "manifest.json"}
		}
		return "", nil, &Error{Code: "MANIFEST_INVALID", Detail: err.Error()}
	}
	if !utf8.Valid(data) {
		return "", nil, &Error{Code: "MANIFEST_INVALID", Detail: "invalid UTF-8"}
	}
	dec := json.NewDecoder(strings.NewReader(string(data)))
	dec.UseNumber()
	var raw any
	if err := dec.Decode(&raw); err != nil {
		return "", nil, &Error{Code: "MANIFEST_INVALID", Detail: err.Error()}
	}
	doc, ok := raw.(map[string]any)
	if !ok {
		return "", nil, &Error{Code: "MANIFEST_INVALID", Detail: "top-level JSON value must be an object"}
	}
	var missing []string
	for _, f := range []string{"files", "pinned_commit", "pinned_date", "schema_version", "source_repository"} {
		if _, exists := doc[f]; !exists {
			missing = append(missing, f)
		}
	}
	if len(missing) > 0 {
		return "", nil, &Error{Code: "MANIFEST_FIELD_MISSING", Detail: strings.Join(missing, ", ")}
	}
	verNum, ok := doc["schema_version"].(json.Number)
	if !ok {
		return "", nil, &Error{Code: "MANIFEST_INVALID", Detail: "unsupported schema"}
	}
	verInt, err := verNum.Int64()
	if err != nil || verInt != 1 || strings.ContainsAny(verNum.String(), ".eE") {
		return "", nil, &Error{Code: "MANIFEST_INVALID", Detail: "unsupported schema"}
	}
	for _, f := range []string{"source_repository", "pinned_date"} {
		s, ok := doc[f].(string)
		if !ok || strings.TrimSpace(s) == "" {
			return "", nil, &Error{Code: "MANIFEST_INVALID", Detail: f + " must be a non-empty string"}
		}
	}
	commit, ok := doc["pinned_commit"].(string)
	if !ok || !sha1Re.MatchString(commit) {
		return "", nil, &Error{Code: "PINNED_COMMIT_INVALID", Detail: "pinned_commit must be a 40-character hexadecimal Git commit"}
	}
	rawFiles, ok := doc["files"].([]any)
	if !ok {
		return "", nil, &Error{Code: "MANIFEST_INVALID", Detail: "files must be a list"}
	}

	entries := make([]Entry, 0, len(rawFiles))
	seen := make(map[string]bool, len(rawFiles))
	for i, item := range rawFiles {
		src := fmt.Sprintf("%s[files][%d]", manifestPath, i)
		obj, ok := item.(map[string]any)
		if !ok {
			return "", nil, &Error{Code: "FILE_ENTRY_INVALID", Detail: "required field missing"}
		}
		for _, f := range []string{"path", "language", "sha256", "size_bytes", "source_path"} {
			if _, exists := obj[f]; !exists {
				return "", nil, &Error{Code: "FILE_ENTRY_INVALID", Detail: "required field missing"}
			}
		}
		relRaw, ok1 := obj["path"].(string)
		lang, ok2 := obj["language"].(string)
		digest, ok3 := obj["sha256"].(string)
		sizeNum, ok4 := obj["size_bytes"].(json.Number)
		srcRaw, ok5 := obj["source_path"].(string)
		if !ok1 || !ok2 || !ok3 || !ok4 || !ok5 {
			return "", nil, &Error{Code: "FILE_ENTRY_INVALID", Detail: "invalid field type"}
		}
		sizeVal, err := sizeNum.Int64()
		if err != nil || sizeVal < 0 || strings.ContainsAny(sizeNum.String(), ".eE") {
			return "", nil, &Error{Code: "FILE_ENTRY_INVALID", Detail: "invalid field type"}
		}
		rel, err := safeRelPath(relRaw, src, "path")
		if err != nil {
			return "", nil, err
		}
		parts := strings.Split(rel, "/")
		if len(parts) != 2 {
			return "", nil, &Error{Code: "FILE_PATH_INVALID", Source: src, Detail: fmt.Sprintf("%q must be language/filename", rel)}
		}
		if rel == "manifest.json" || rel == "README.md" {
			return "", nil, &Error{Code: "FILE_PATH_INVALID", Source: src, Detail: fmt.Sprintf("%q is reserved", rel)}
		}
		if seen[rel] {
			return "", nil, &Error{Code: "DUPLICATE_PATH", Source: src, Detail: fmt.Sprintf("path %q appears more than once", rel)}
		}
		seen[rel] = true
		if strings.TrimSpace(lang) == "" {
			return "", nil, &Error{Code: "FILE_ENTRY_INVALID", Source: src, Detail: "language must be a non-empty string"}
		}
		if parts[0] != lang {
			return "", nil, &Error{Code: "LANGUAGE_MISMATCH", Source: src, Detail: fmt.Sprintf("path %q is not under %q", rel, lang)}
		}
		if !sha256Re.MatchString(digest) {
			return "", nil, &Error{Code: "FILE_ENTRY_INVALID", Source: src, Detail: "sha256 must be 64 hexadecimal characters"}
		}
		srcRel, err := safeRelPath(srcRaw, src, "source_path")
		if err != nil {
			return "", nil, err
		}
		entries = append(entries, Entry{
			Path:       rel,
			Language:   lang,
			SHA256:     digest,
			SizeBytes:  sizeVal,
			SourcePath: srcRel,
		})
	}
	return commit, entries, nil
}

// Verify checks all declared bytes and the complete fixture inventory offline.
func Verify(root string) (Result, error) {
	commit, entries, err := loadManifest(root)
	if err != nil {
		return Result{}, err
	}
	declared := make(map[string]Entry, len(entries))
	for _, e := range entries {
		declared[e.Path] = e
	}

	actual := make(map[string]bool)
	err = filepath.WalkDir(root, func(p string, d fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return &Error{Code: "DIRECTORY_READ_ERROR", Detail: p}
		}
		if p == root {
			return nil
		}
		rel, _ := filepath.Rel(root, p)
		relSlash := filepath.ToSlash(rel)
		if d.Type()&os.ModeSymlink != 0 {
			return &Error{Code: "SYMLINK_NOT_ALLOWED", Detail: relSlash}
		}
		if d.IsDir() {
			return nil
		}
		if relSlash != "manifest.json" && relSlash != "README.md" {
			actual[relSlash] = true
		}
		return nil
	})
	if err != nil {
		return Result{}, err
	}

	var unexpected []string
	for p := range actual {
		if _, ok := declared[p]; !ok {
			unexpected = append(unexpected, p)
		}
	}
	if len(unexpected) > 0 {
		sort.Strings(unexpected)
		return Result{}, &Error{Code: "UNMANIFESTED_FILE", Detail: unexpected[0]}
	}
	var missing []string
	for p := range declared {
		if !actual[p] {
			missing = append(missing, p)
		}
	}
	if len(missing) > 0 {
		sort.Strings(missing)
		return Result{}, &Error{Code: "FILE_MISSING", Detail: missing[0]}
	}

	for _, e := range entries {
		full := filepath.Join(root, filepath.FromSlash(e.Path))
		data, err := os.ReadFile(full)
		if err != nil {
			if os.IsNotExist(err) {
				return Result{}, &Error{Code: "FILE_MISSING", Detail: e.Path}
			}
			return Result{}, &Error{Code: "FILE_UNREADABLE", Detail: fmt.Sprintf("%s: %v", e.Path, err)}
		}
		if int64(len(data)) != e.SizeBytes {
			return Result{}, &Error{
				Code:   "SIZE_MISMATCH",
				Detail: fmt.Sprintf("%s: expected %d, got %d", e.Path, e.SizeBytes, len(data)),
			}
		}
		sum := sha256.Sum256(data)
		got := hex.EncodeToString(sum[:])
		if !strings.EqualFold(got, e.SHA256) {
			return Result{}, &Error{
				Code:   "SHA256_MISMATCH",
				Detail: fmt.Sprintf("%s: expected %s, got %s", e.Path, e.SHA256, got),
			}
		}
	}
	return Result{Count: len(entries), PinnedCommit: commit}, nil
}
