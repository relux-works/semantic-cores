// Package skills discovers per-core runtime skills and loads strictly isolated
// CORE.md runtime prompts (keeping eval-plane files opt-in only).
package skills

import (
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"unicode/utf8"
)

const (
	DefaultCore = "developer-writer"
	SkillPrefix = "semantic-core-"
)

var (
	safeNameRe        = regexp.MustCompile(`^[a-z0-9]+(?:-[a-z0-9]+)*$`)
	fmClosingRe       = regexp.MustCompile(`(?m)^---[ \t]*(?:\r?\n|$)`)
	fmNameRe          = regexp.MustCompile(`(?m)^name:\s*(\S+)\s*$`)
	fmDescriptionRe   = regexp.MustCompile(`(?m)^description:\s*(?:\S.*|>|\|)\s*$`)
)

// Error is a named, fail-closed skill loader error.
type Error struct {
	Code   string
	Source string
	Detail string
}

func (e *Error) Error() string {
	return fmt.Sprintf("%s: %s: %s", e.Code, e.Source, e.Detail)
}

// CoreSpec represents one discovered runtime core.
type CoreSpec struct {
	Name        string
	Directory   string
	RuntimePath string
}

// SkillSpec represents one project-local skill source.
type SkillSpec struct {
	Name         string `json:"name"`
	Core         string `json:"core"`
	Path         string `json:"path"`
	DocumentPath string `json:"-"`
}

// EvaluationContext holds opt-in evaluation files (never appended to Prompt).
type EvaluationContext struct {
	Files     []string
	Documents map[string]string
}

// RuntimeContext is the loaded runtime payload for one core.
type RuntimeContext struct {
	Core          CoreSpec
	CoreText      string
	RoleGuidance  []string
	GuidanceTexts []string
	Evaluation    *EvaluationContext
	LoadedPaths   []string
}

// Prompt returns the runtime prompt string without any eval metadata.
func (r RuntimeContext) Prompt() string {
	var parts []string
	if r.CoreText != "" {
		parts = append(parts, r.CoreText)
	}
	for _, g := range r.GuidanceTexts {
		if g != "" {
			parts = append(parts, g)
		}
	}
	if len(parts) == 0 {
		return ""
	}
	if len(parts) == 1 {
		return parts[0]
	}
	trimmed := make([]string, len(parts))
	for i, p := range parts {
		trimmed[i] = strings.TrimRight(p, "\n")
	}
	return strings.Join(trimmed, "\n\n") + "\n"
}

func projectRoot(p string) (string, error) {
	abs, err := filepath.Abs(p)
	if err != nil {
		return "", &Error{Code: "PROJECT_MISSING", Source: p, Detail: err.Error()}
	}
	resolved, err := filepath.EvalSymlinks(abs)
	if err != nil {
		return "", &Error{Code: "PROJECT_MISSING", Source: abs, Detail: "project root is not a directory"}
	}
	info, err := os.Stat(resolved)
	if err != nil || !info.IsDir() {
		return "", &Error{Code: "PROJECT_MISSING", Source: resolved, Detail: "project root is not a directory"}
	}
	return resolved, nil
}

func ensureWithin(target, root, code, detail string) (string, error) {
	resolved, err := filepath.EvalSymlinks(target)
	if err != nil {
		return "", &Error{Code: code, Source: target, Detail: detail}
	}
	rel, err := filepath.Rel(root, resolved)
	if err != nil || rel == ".." || strings.HasPrefix(rel, ".."+string(os.PathSeparator)) {
		return "", &Error{Code: code, Source: target, Detail: detail}
	}
	return resolved, nil
}

func readUTF8(p, code string) (string, error) {
	data, err := os.ReadFile(p)
	if err != nil {
		if os.IsNotExist(err) {
			return "", &Error{Code: code + "_MISSING", Source: p, Detail: "file does not exist"}
		}
		return "", &Error{Code: code + "_READ_ERROR", Source: p, Detail: err.Error()}
	}
	if !utf8.Valid(data) {
		return "", &Error{Code: code + "_READ_ERROR", Source: p, Detail: "invalid UTF-8"}
	}
	return string(data), nil
}

// DiscoverCores lists direct cores/<name>/CORE.md entries in sorted order.
func DiscoverCores(proj string) ([]CoreSpec, error) {
	root, err := projectRoot(proj)
	if err != nil {
		return nil, err
	}
	coresRoot := filepath.Join(root, "cores")
	entries, err := os.ReadDir(coresRoot)
	if err != nil {
		return nil, &Error{Code: "CORE_ROOT_MISSING", Source: coresRoot, Detail: "cores directory does not exist"}
	}
	var out []CoreSpec
	for _, e := range entries {
		if !e.IsDir() || strings.HasPrefix(e.Name(), ".") {
			continue
		}
		if !safeNameRe.MatchString(e.Name()) {
			return nil, &Error{Code: "INVALID_CORE_NAME", Source: filepath.Join(coresRoot, e.Name()), Detail: "core directory names must be lowercase hyphenated"}
		}
		rt := filepath.Join(coresRoot, e.Name(), "CORE.md")
		if info, err := os.Stat(rt); err == nil && !info.IsDir() {
			if _, err := ensureWithin(rt, coresRoot, "CORE_OUTSIDE_ROOT", "runtime core must remain inside cores/"); err != nil {
				return nil, err
			}
			out = append(out, CoreSpec{Name: e.Name(), Directory: filepath.Join(coresRoot, e.Name()), RuntimePath: rt})
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Name < out[j].Name })
	return out, nil
}

func validateSkillDoc(path, expectedName string) error {
	text, err := readUTF8(path, "SKILL")
	if err != nil {
		return err
	}
	openingEnd := 0
	switch {
	case strings.HasPrefix(text, "---\n"):
		openingEnd = 4
	case strings.HasPrefix(text, "---\r\n"):
		openingEnd = 5
	default:
		return &Error{Code: "SKILL_FRONTMATTER_INVALID", Source: path, Detail: "frontmatter must start on line 1"}
	}
	loc := fmClosingRe.FindStringIndex(text[openingEnd:])
	if loc == nil {
		return &Error{Code: "SKILL_FRONTMATTER_INVALID", Source: path, Detail: "frontmatter is not closed"}
	}
	fm := text[openingEnd : openingEnd+loc[0]]
	m := fmNameRe.FindStringSubmatch(fm)
	if len(m) < 2 || m[1] != expectedName {
		return &Error{Code: "SKILL_FRONTMATTER_INVALID", Source: path, Detail: fmt.Sprintf("frontmatter name must be %q", expectedName)}
	}
	if !fmDescriptionRe.MatchString(fm) {
		return &Error{Code: "SKILL_FRONTMATTER_INVALID", Source: path, Detail: "frontmatter description is required"}
	}
	return nil
}

// DiscoverSkillSources finds and validates per-core SKILL.md directories.
func DiscoverSkillSources(proj string) ([]SkillSpec, error) {
	root, err := projectRoot(proj)
	if err != nil {
		return nil, err
	}
	skillsRoot := filepath.Join(root, "agents", "skills")
	entries, err := os.ReadDir(skillsRoot)
	if err != nil {
		return nil, &Error{Code: "SKILL_ROOT_MISSING", Source: skillsRoot, Detail: "agents/skills directory does not exist"}
	}
	var out []SkillSpec
	for _, e := range entries {
		if !e.IsDir() || strings.HasPrefix(e.Name(), ".") || !strings.HasPrefix(e.Name(), SkillPrefix) {
			continue
		}
		coreName := strings.TrimPrefix(e.Name(), SkillPrefix)
		if !safeNameRe.MatchString(coreName) {
			return nil, &Error{Code: "INVALID_NAME", Source: coreName, Detail: "invalid skill core name"}
		}
		docPath := filepath.Join(skillsRoot, e.Name(), "SKILL.md")
		if info, err := os.Stat(docPath); err != nil || info.IsDir() {
			return nil, &Error{Code: "SKILL_DOCUMENT_MISSING", Source: docPath, Detail: "SKILL.md does not exist"}
		}
		if _, err := ensureWithin(docPath, skillsRoot, "SKILL_OUTSIDE_ROOT", "skill source must remain inside agents/skills/"); err != nil {
			return nil, err
		}
		if err := validateSkillDoc(docPath, e.Name()); err != nil {
			return nil, err
		}
		out = append(out, SkillSpec{
			Name:         e.Name(),
			Core:         coreName,
			Path:         filepath.Join(skillsRoot, e.Name()),
			DocumentPath: docPath,
		})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Name < out[j].Name })
	return out, nil
}

// LoadRuntimeContext reads ONLY cores/<core>/CORE.md by default (plus explicit role guidance or opt-in eval).
func LoadRuntimeContext(proj, coreName string, roleGuidance []string, includeEval bool) (RuntimeContext, error) {
	root, err := projectRoot(proj)
	if err != nil {
		return RuntimeContext{}, err
	}
	if !safeNameRe.MatchString(coreName) {
		return RuntimeContext{}, &Error{Code: "INVALID_NAME", Source: coreName, Detail: "invalid core name"}
	}
	coresRoot := filepath.Join(root, "cores")
	coreDir := filepath.Join(coresRoot, coreName)
	runtimePath := filepath.Join(coreDir, "CORE.md")
	if info, err := os.Stat(runtimePath); err != nil || info.IsDir() {
		return RuntimeContext{}, &Error{Code: "CORE_MISSING", Source: runtimePath, Detail: "selected core has no CORE.md"}
	}
	if _, err := ensureWithin(runtimePath, coresRoot, "CORE_OUTSIDE_ROOT", "selected runtime core must remain inside cores/"); err != nil {
		return RuntimeContext{}, err
	}
	coreText, err := readUTF8(runtimePath, "CORE")
	if err != nil {
		return RuntimeContext{}, err
	}

	loaded := []string{runtimePath}
	var guidancePaths []string
	var guidanceTexts []string
	seen := make(map[string]bool)
	for _, g := range roleGuidance {
		cand := g
		if !filepath.IsAbs(cand) {
			cand = filepath.Join(root, cand)
		}
		resolved, err := ensureWithin(cand, root, "GUIDANCE_OUTSIDE_PROJECT", "role guidance must be inside the project root")
		if err != nil {
			return RuntimeContext{}, err
		}
		info, err := os.Stat(resolved)
		if err != nil || info.IsDir() {
			return RuntimeContext{}, &Error{Code: "GUIDANCE_MISSING", Source: resolved, Detail: "requested role guidance is not a file"}
		}
		if seen[resolved] {
			continue
		}
		seen[resolved] = true
		txt, err := readUTF8(resolved, "GUIDANCE")
		if err != nil {
			return RuntimeContext{}, err
		}
		guidancePaths = append(guidancePaths, resolved)
		guidanceTexts = append(guidanceTexts, txt)
		loaded = append(loaded, resolved)
	}

	var evalCtx *EvaluationContext
	if includeEval {
		taxPath := filepath.Join(coreDir, "taxonomy.json")
		if info, err := os.Stat(taxPath); err != nil || info.IsDir() {
			return RuntimeContext{}, &Error{Code: "EVALUATION_MISSING", Source: taxPath, Detail: "taxonomy.json does not exist"}
		}
		files := []string{taxPath}
		for _, sub := range []string{"cases", "reports"} {
			dir := filepath.Join(coreDir, sub)
			if info, err := os.Stat(dir); err != nil || !info.IsDir() {
				return RuntimeContext{}, &Error{Code: "EVALUATION_MISSING", Source: dir, Detail: "evaluation directory does not exist"}
			}
			var subFiles []string
			err := filepath.WalkDir(dir, func(p string, d fs.DirEntry, wErr error) error {
				if wErr != nil {
					return wErr
				}
				if !d.IsDir() {
					subFiles = append(subFiles, p)
				}
				return nil
			})
			if err != nil {
				return RuntimeContext{}, &Error{Code: "EVALUATION_READ_ERROR", Source: dir, Detail: err.Error()}
			}
			sort.Strings(subFiles)
			files = append(files, subFiles...)
		}
		docs := make(map[string]string, len(files))
		for _, f := range files {
			txt, err := readUTF8(f, "EVALUATION")
			if err != nil {
				return RuntimeContext{}, err
			}
			docs[f] = txt
			loaded = append(loaded, f)
		}
		evalCtx = &EvaluationContext{Files: files, Documents: docs}
	}

	return RuntimeContext{
		Core:          CoreSpec{Name: coreName, Directory: coreDir, RuntimePath: runtimePath},
		CoreText:      coreText,
		RoleGuidance:  guidancePaths,
		GuidanceTexts: guidanceTexts,
		Evaluation:    evalCtx,
		LoadedPaths:   loaded,
	}, nil
}
