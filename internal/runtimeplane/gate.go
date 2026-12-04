// Package runtimeplane enforces strict runtime/eval plane separation and
// compact runtime byte budgets on CORE.md and per-core SKILL.md surfaces.
package runtimeplane

import (
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"unicode/utf8"

	"github.com/relux-works/semantic-cores/internal/contracts"
)

const (
	// DefaultCoreMaxBytes caps CORE.md at 4 KiB to prevent phrasebook/rubric bloat.
	DefaultCoreMaxBytes = 4096
	// DefaultSkillMaxBytes caps runtime SKILL.md at 2 KiB (pure runtime routing only).
	DefaultSkillMaxBytes = 2048
)

// GateError represents a fail-closed read/missing error on a runtime surface.
type GateError struct {
	Code   string
	Source string
	Detail string
}

func (e *GateError) Error() string {
	return fmt.Sprintf("%s: %s: %s", e.Code, e.Source, e.Detail)
}

// Violation is one located runtime-plane defect.
type Violation struct {
	Code   string
	Source string
	Line   int
	Column int
	Detail string
}

func (v Violation) Format() string {
	if v.Line > 0 {
		return fmt.Sprintf("%s: %s:%d:%d: %s", v.Code, v.Source, v.Line, v.Column, v.Detail)
	}
	return fmt.Sprintf("%s: %s: %s", v.Code, v.Source, v.Detail)
}

type metadataPattern struct {
	label string
	re    *regexp.Regexp
}

var evalMetadataPatterns = []metadataPattern{
	{"writer judge schema", regexp.MustCompile(`(?i)\b(?:lead\.clear|facts_preserved|must_carry_facts)\b`)},
	{"taxonomy", regexp.MustCompile(`(?i)\btaxonomy(?:\.json)?\b`)},
	{"contract metadata", regexp.MustCompile(`(?i)\bcontract[_ -]?ids?\b|\bcase[_ -]?ids?\b`)},
	{"coverage metadata", regexp.MustCompile(`(?i)\bcoverage\s+(?:matrix|report|data)\b|\bcoverage\s*[:=]`)},
	{"eval metadata", regexp.MustCompile(`(?i)\beval(?:uation)?\s+(?:metadata|plane|case|report|routing|protocol)\b|\beval(?:uation)?\s*[:=]`)},
	{"case taxonomy mapping", regexp.MustCompile(`(?i)\bcases?[- ]to[- ]invariants?\b`)},
	{"citation matrix", regexp.MustCompile(`(?i)\bcitation\s+matrix\b`)},
	{"scoring instructions", regexp.MustCompile(`(?i)\bscoring\s+instructions?\b`)},
	{"evaluation criteria", regexp.MustCompile(`(?i)\bevaluation\s+criteria\b`)},
	{"eval harness command", regexp.MustCompile(`(?i)\b(?:build-judge-prompt|merge-judge-slices|merge-counterpart-audits|derive-lossless-judgment-shape|run_judge_slices|evaluate_mutations)\b`)},
}

var forbiddenSkillFileRe = regexp.MustCompile(`(?i)(?:eval|evaluation|taxonomy|judge|mutation|protocol|rubric)`)

func location(text string, byteIdx int) (line, col int) {
	prefix := text[:byteIdx]
	line = strings.Count(prefix, "\n") + 1
	lastNL := strings.LastIndexByte(prefix, '\n')
	if lastNL < 0 {
		col = utf8.RuneCountInString(prefix) + 1
	} else {
		col = utf8.RuneCountInString(prefix[lastNL+1:]) + 1
	}
	return line, col
}

// ScanText returns all contract-ID and eval-metadata violations in text.
func ScanText(source, text string) []Violation {
	type matchItem struct {
		pos int
		v   Violation
	}
	var items []matchItem

	for _, loc := range contracts.FindAllIndex(text) {
		line, col := location(text, loc[0])
		tok := text[loc[0]:loc[1]]
		items = append(items, matchItem{
			pos: loc[0],
			v: Violation{
				Code:   "CONTRACT_ID_LEAK",
				Source: source,
				Line:   line,
				Column: col,
				Detail: fmt.Sprintf("contract ID %q is eval-plane metadata", tok),
			},
		})
	}
	for _, p := range evalMetadataPatterns {
		for _, loc := range p.re.FindAllStringIndex(text, -1) {
			line, col := location(text, loc[0])
			tok := text[loc[0]:loc[1]]
			items = append(items, matchItem{
				pos: loc[0],
				v: Violation{
					Code:   "EVAL_METADATA_LEAK",
					Source: source,
					Line:   line,
					Column: col,
					Detail: fmt.Sprintf("eval metadata marker %q (%q) is not allowed", p.label, tok),
				},
			})
		}
	}

	sort.Slice(items, func(i, j int) bool {
		if items[i].pos != items[j].pos {
			return items[i].pos < items[j].pos
		}
		if items[i].v.Code != items[j].v.Code {
			return items[i].v.Code < items[j].v.Code
		}
		return items[i].v.Detail < items[j].v.Detail
	})
	out := make([]Violation, len(items))
	for i, it := range items {
		out[i] = it.v
	}
	return out
}

// ResolveCoreFile resolves a core name, directory, or CORE.md file path.
func ResolveCoreFile(target string) string {
	info, err := os.Stat(target)
	if err == nil {
		if !info.IsDir() {
			return target
		}
		return filepath.Join(target, "CORE.md")
	}
	if filepath.IsAbs(target) {
		return filepath.Join(target, "CORE.md")
	}
	return filepath.Join("cores", target, "CORE.md")
}

// GateCore validates CORE.md for UTF-8, non-empty content, byte budget, and zero eval leaks.
func GateCore(coreFile string, maxBytes int) ([]Violation, int, error) {
	if maxBytes <= 0 {
		maxBytes = DefaultCoreMaxBytes
	}
	data, err := os.ReadFile(coreFile)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, 0, &GateError{Code: "CORE_MISSING", Source: coreFile, Detail: "CORE.md does not exist"}
		}
		return nil, 0, &GateError{Code: "CORE_READ_ERROR", Source: coreFile, Detail: err.Error()}
	}
	if !utf8.Valid(data) {
		return nil, len(data), &GateError{Code: "CORE_READ_ERROR", Source: coreFile, Detail: "invalid UTF-8"}
	}
	text := string(data)
	var violations []Violation
	if strings.TrimSpace(text) == "" {
		violations = append(violations, Violation{
			Code:   "CORE_EMPTY",
			Source: coreFile,
			Detail: "CORE.md must not be empty",
		})
	}
	if len(data) > maxBytes {
		violations = append(violations, Violation{
			Code:   "RUNTIME_BUDGET_EXCEEDED",
			Source: coreFile,
			Detail: fmt.Sprintf("CORE.md is %d bytes, exceeding runtime budget of %d bytes", len(data), maxBytes),
		})
	}
	violations = append(violations, ScanText(coreFile, text)...)
	return violations, len(data), nil
}

// GateSkill scans a runtime skill directory (SKILL.md + any sibling files) for
// eval-plane leaks, forbidden eval reference files, and size budget.
func GateSkill(skillDir string, maxBytes int) ([]Violation, int, error) {
	if maxBytes <= 0 {
		maxBytes = DefaultSkillMaxBytes
	}
	skillFile := filepath.Join(skillDir, "SKILL.md")
	data, err := os.ReadFile(skillFile)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, 0, &GateError{Code: "SKILL_MISSING", Source: skillFile, Detail: "SKILL.md does not exist"}
		}
		return nil, 0, &GateError{Code: "SKILL_READ_ERROR", Source: skillFile, Detail: err.Error()}
	}
	if !utf8.Valid(data) {
		return nil, len(data), &GateError{Code: "SKILL_READ_ERROR", Source: skillFile, Detail: "invalid UTF-8"}
	}
	var violations []Violation
	if len(data) > maxBytes {
		violations = append(violations, Violation{
			Code:   "SKILL_BUDGET_EXCEEDED",
			Source: skillFile,
			Detail: fmt.Sprintf("SKILL.md is %d bytes, exceeding runtime skill budget of %d bytes", len(data), maxBytes),
		})
	}
	violations = append(violations, ScanText(skillFile, string(data))...)

	// Refuse any eval/protocol/taxonomy files inside the runtime skill directory.
	err = filepath.WalkDir(skillDir, func(p string, d fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if d.IsDir() {
			return nil
		}
		rel, _ := filepath.Rel(skillDir, p)
		relSlash := filepath.ToSlash(rel)
		if relSlash == "SKILL.md" || relSlash == "agent-skill.json" {
			return nil
		}
		if forbiddenSkillFileRe.MatchString(relSlash) {
			violations = append(violations, Violation{
				Code:   "SKILL_EVAL_FILE_LEAK",
				Source: p,
				Detail: fmt.Sprintf("eval-plane file %q is not allowed inside runtime skill directory", relSlash),
			})
		}
		return nil
	})
	if err != nil {
		return nil, len(data), &GateError{Code: "SKILL_READ_ERROR", Source: skillDir, Detail: err.Error()}
	}
	return violations, len(data), nil
}
