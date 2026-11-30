package fixtures

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
)

var postNameRe = regexp.MustCompile(`^(?P<slug>.+)\.(?P<language>[a-z]{2,3})\.(?P<ext>md|mdx)$`)

// PinBlog reproduces an offline byte-for-byte blog fixture snapshot at an exact
// upstream Git commit using pure Go + git (zero Python dependency).
func PinBlog(sourceRepo, commit, outDir string) (int, error) {
	if !sha1Re.MatchString(commit) {
		return 0, &Error{Code: "PINNED_COMMIT_INVALID", Detail: "commit must be a 40-character hexadecimal Git commit"}
	}
	cleanOut := filepath.Clean(outDir)
	if cleanOut == "" || cleanOut == "." || cleanOut == "/" || strings.Contains(cleanOut, "..") || isSymlink(cleanOut) {
		return 0, &Error{Code: "UNSAFE_OUTPUT_DIR", Detail: outDir}
	}
	if sourceRepo == "" {
		sourceRepo = "https://github.com/relux-works/blog"
	}

	tmpRepo, err := os.MkdirTemp("", "pin-blog-fixtures-")
	if err != nil {
		return 0, err
	}
	defer os.RemoveAll(tmpRepo)

	runGit := func(args ...string) (string, error) {
		cmd := exec.Command("git", args...)
		out, err := cmd.CombinedOutput()
		if err != nil {
			return "", fmt.Errorf("git %s: %w (%s)", strings.Join(args, " "), err, strings.TrimSpace(string(out)))
		}
		return strings.TrimSpace(string(out)), nil
	}
	if _, err := runGit("clone", "--quiet", "--filter=blob:none", "--no-checkout", sourceRepo, tmpRepo); err != nil {
		return 0, err
	}
	if _, err := runGit("-C", tmpRepo, "fetch", "--quiet", "origin", commit); err != nil {
		return 0, err
	}
	if _, err := runGit("-C", tmpRepo, "checkout", "--quiet", "--detach", commit); err != nil {
		return 0, err
	}
	resolved, err := runGit("-C", tmpRepo, "rev-parse", "HEAD")
	if err != nil {
		return 0, err
	}
	if resolved != commit {
		return 0, fmt.Errorf("commit mismatch: requested %s, got %s", commit, resolved)
	}
	isoDate, err := runGit("-C", tmpRepo, "show", "-s", "--format=%cI", "HEAD")
	if err != nil {
		return 0, err
	}
	pinnedDate := strings.SplitN(isoDate, "T", 2)[0]

	postsDir := filepath.Join(tmpRepo, "posts")
	dirEntries, err := os.ReadDir(postsDir)
	if err != nil {
		return 0, err
	}
	sort.Slice(dirEntries, func(i, j int) bool { return dirEntries[i].Name() < dirEntries[j].Name() })

	if err := os.RemoveAll(cleanOut); err != nil {
		return 0, err
	}
	if err := os.MkdirAll(cleanOut, 0o755); err != nil {
		return 0, err
	}

	type manifestEntry struct {
		Path       string `json:"path"`
		Language   string `json:"language"`
		SHA256     string `json:"sha256"`
		SizeBytes  int    `json:"size_bytes"`
		SourcePath string `json:"source_path"`
	}
	var entries []manifestEntry
	for _, de := range dirEntries {
		if de.IsDir() {
			continue
		}
		m := postNameRe.FindStringSubmatch(de.Name())
		if m == nil {
			continue
		}
		slug, lang, ext := m[1], m[2], m[3]
		src := filepath.Join(postsDir, de.Name())
		data, err := os.ReadFile(src)
		if err != nil {
			return 0, err
		}
		rel := lang + "/" + slug + "." + ext
		dst := filepath.Join(cleanOut, filepath.FromSlash(rel))
		if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
			return 0, err
		}
		if err := os.WriteFile(dst, data, 0o644); err != nil {
			return 0, err
		}
		sum := sha256.Sum256(data)
		entries = append(entries, manifestEntry{
			Path:       rel,
			Language:   lang,
			SHA256:     hex.EncodeToString(sum[:]),
			SizeBytes:  len(data),
			SourcePath: "posts/" + de.Name(),
		})
	}
	if len(entries) == 0 {
		return 0, fmt.Errorf("no Markdown posts found under posts/")
	}

	manifest := map[string]any{
		"schema_version":    1,
		"source_repository": sourceRepo,
		"pinned_commit":     resolved,
		"pinned_date":       pinnedDate,
		"files":             entries,
	}
	mBytes, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		return 0, err
	}
	mBytes = append(mBytes, '\n')
	if err := os.WriteFile(filepath.Join(cleanOut, "manifest.json"), mBytes, 0o644); err != nil {
		return 0, err
	}
	readme := fmt.Sprintf(`# Pinned Relux Works blog fixtures

This directory is an offline, byte-for-byte snapshot of the Markdown post
sources from <%s> at commit `+"`%s`"+`, dated %s.
Files are grouped by their original language; translations are retained as
separate originals rather than merged or rewritten.

Reproduce and verify offline:

`+"```bash\ngo run ./cmd/semcore pin-fixtures %s fixtures/blog\ngo run ./cmd/semcore verify-fixtures fixtures/blog\n```\n", sourceRepo, resolved, pinnedDate, resolved)
	if err := os.WriteFile(filepath.Join(cleanOut, "README.md"), []byte(readme), 0o644); err != nil {
		return 0, err
	}
	return len(entries), nil
}
