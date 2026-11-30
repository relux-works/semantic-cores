// Package casesamples verifies the integrity of contrastive sample pairs inside
// a core's eval cases. It never judges prose readability of an article.
package casesamples

import (
	"fmt"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"unicode"

	"github.com/relux-works/semantic-cores/internal/cases"
	"github.com/relux-works/semantic-cores/internal/wordchoice"
)

const requiredLanguageCount = 2

var knownSymptoms = map[string]bool{
	"unnamed-referent":     true,
	"absent-actor":         true,
	"unstated-comparison":  true,
	"calqued-causal-chain": true,
}

var mechanicalSymptoms = map[string]bool{
	"unnamed-referent": true,
}

var (
	cyrillicPlaceholderRe = regexp.MustCompile(`(?i)(?:^|[^\pL\pN_-])(?:то|того|тому|тем|том)\s*,?\s+(?:что|чего|чему|чем)(?:$|[^\pL\pN_-])`)
	latinPlaceholders     = []*regexp.Regexp{
		regexp.MustCompile(`(?i)(?:^|[^\pL\pN_-])what(?:ever)?(?:$|[^\pL\pN_-])`),
		regexp.MustCompile(`(?i)(?:^|[^\pL\pN_-])whichever(?:$|[^\pL\pN_-])`),
		regexp.MustCompile(`(?i)(?:^|[^\pL\pN_-])that\s+which(?:$|[^\pL\pN_-])`),
		regexp.MustCompile(`(?i)(?:^|[^\pL\pN_-])the\s+(?:thing|things|one|ones|part|parts)\s+(?:that|which)(?:$|[^\pL\pN_-])`),
	}
	numberRe       = regexp.MustCompile(`\d+(?:[.,]\d+)*`)
	snakeCaseRe    = regexp.MustCompile(`(?:^|[^\pL\pN_-])([A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+)(?:$|[^\pL\pN_-])`)
	innerCapitalRe = regexp.MustCompile(`(?:^|[^\pL\pN_-])([A-Za-z][a-z0-9]+[A-Z][A-Za-z0-9]*)(?:$|[^\pL\pN_-])`)
)

// Error is a fail-closed gate error (not a sample defect).
type Error struct {
	Code   string
	Source string
	Detail string
}

func (e *Error) Error() string {
	return fmt.Sprintf("%s: %s: %s", e.Code, e.Source, e.Detail)
}

// Violation is one contrastive-control defect.
type Violation struct {
	Code   string `json:"code"`
	Case   string `json:"case"`
	Sample string `json:"sample"`
	Side   string `json:"side"`
	Detail string `json:"detail"`
}

func (v Violation) Format() string {
	return fmt.Sprintf("%s: %s:%s:%s: %s", v.Code, v.Case, v.Sample, v.Side, v.Detail)
}

// Report summarizes contrastive control checks across a core.
type Report struct {
	Core             string      `json:"core"`
	CasesWithSamples int         `json:"cases_with_samples"`
	Samples          int         `json:"samples"`
	HeldOutSamples   int         `json:"held_out_samples"`
	Languages        []string    `json:"languages"`
	MechanicalChecks int         `json:"mechanical_checks"`
	PreservedTerms   int         `json:"preserved_terms"`
	ViolationCount   int         `json:"violation_count"`
	Violations       []Violation `json:"violations"`
}

func (r Report) Summary() string {
	return fmt.Sprintf(
		"core=%s; cases with samples %d; pairs %d (%d held out) in %d languages: %s; mechanically checked symptoms %d; preserved terms %d; violations %d",
		r.Core, r.CasesWithSamples, r.Samples, r.HeldOutSamples,
		len(r.Languages), strings.Join(r.Languages, ", "),
		r.MechanicalChecks, r.PreservedTerms, len(r.Violations),
	)
}

func collapseDigitGroupSpaces(s string) string {
	runes := []rune(s)
	out := make([]rune, 0, len(runes))
	for i, r := range runes {
		if (r == ' ' || r == '\u00a0' || r == '\u202f') && i > 0 && i+1 < len(runes) &&
			unicode.IsDigit(runes[i-1]) && unicode.IsDigit(runes[i+1]) {
			continue
		}
		out = append(out, r)
	}
	return string(out)
}

func extractCodeSpans(s string) []string {
	runes := []rune(s)
	n := len(runes)
	var out []string
	for i := 0; i < n; {
		if runes[i] != '`' {
			i++
			continue
		}
		ticks := 0
		for i < n && runes[i] == '`' {
			ticks++
			i++
		}
		contentStart := i
		found := -1
		for j := i; j < n; {
			if runes[j] != '`' {
				j++
				continue
			}
			cStart := j
			cTicks := 0
			for j < n && runes[j] == '`' {
				cTicks++
				j++
			}
			if cTicks == ticks && cStart > contentStart {
				out = append(out, strings.TrimSpace(string(runes[contentStart:cStart])))
				found = j
				break
			}
		}
		if found > 0 {
			i = found
		}
	}
	return out
}

// FindPlaceholders returns placeholder-reference matches in prose for language.
func FindPlaceholders(text, language string) ([]string, error) {
	prose, err := wordchoice.ExtractProse(text)
	if err != nil {
		return nil, err
	}
	script := wordchoice.LanguageScripts[language]
	var hits []string
	switch script {
	case "CYRILLIC":
		for _, m := range cyrillicPlaceholderRe.FindAllString(prose, -1) {
			hits = append(hits, strings.TrimSpace(m))
		}
	case "LATIN":
		for _, re := range latinPlaceholders {
			for _, m := range re.FindAllString(prose, -1) {
				hits = append(hits, strings.TrimSpace(m))
			}
		}
	}
	return hits, nil
}

// FindTerms returns figures and identifiers that a rewrite must preserve.
func FindTerms(text string) []string {
	collapsed := collapseDigitGroupSpaces(text)
	var candidates []string
	candidates = append(candidates, numberRe.FindAllString(collapsed, -1)...)
	candidates = append(candidates, extractCodeSpans(text)...)
	for _, m := range snakeCaseRe.FindAllStringSubmatch(text, -1) {
		candidates = append(candidates, m[1])
	}
	for _, m := range innerCapitalRe.FindAllStringSubmatch(text, -1) {
		candidates = append(candidates, m[1])
	}
	seen := make(map[string]bool)
	var out []string
	for _, c := range candidates {
		if c == "" || seen[c] {
			continue
		}
		seen[c] = true
		out = append(out, c)
	}
	return out
}

func figurePresent(fig, collapsed string) bool {
	start := 0
	for {
		idx := strings.Index(collapsed[start:], fig)
		if idx < 0 {
			return false
		}
		abs := start + idx
		end := abs + len(fig)
		beforeOK := true
		if abs > 0 {
			prev := collapsed[abs-1]
			if prev >= '0' && prev <= '9' {
				beforeOK = false
			} else if (prev == '.' || prev == ',') && abs >= 2 && collapsed[abs-2] >= '0' && collapsed[abs-2] <= '9' {
				beforeOK = false
			}
		}
		afterOK := true
		if end < len(collapsed) {
			next := collapsed[end]
			if next >= '0' && next <= '9' {
				afterOK = false
			} else if (next == '.' || next == ',') && end+1 < len(collapsed) && collapsed[end+1] >= '0' && collapsed[end+1] <= '9' {
				afterOK = false
			}
		}
		if beforeOK && afterOK {
			return true
		}
		start = abs + 1
	}
}

func termPresent(term, text, collapsed string) bool {
	if numberRe.FindString(term) == term {
		return figurePresent(term, collapsed)
	}
	return strings.Contains(text, term)
}

func dominant(text, language string) bool {
	letters := wordchoice.LettersByScript(text)
	total := 0
	for _, c := range letters {
		total += c
	}
	if total == 0 {
		return false
	}
	return letters[wordchoice.LanguageScripts[language]]*2 > total
}

// Gate checks every contrastive sample pair under coreDir/cases.
func Gate(coreDir string) (Report, error) {
	caseList, err := cases.ValidateDir(filepath.Join(coreDir, "cases"))
	if err != nil {
		if ve, ok := err.(*cases.ValidationError); ok {
			return Report{}, &Error{Code: ve.Code, Source: ve.Source, Detail: ve.Detail}
		}
		return Report{}, err
	}

	violations := []Violation{}
	policyCache := make(map[string]*wordchoice.Policy)
	langSet := make(map[string]bool)
	sampleCount := 0
	heldOut := 0
	mechanicalChecks := 0
	preservedTerms := 0
	casesWithSamples := 0

	for _, c := range caseList {
		if len(c.Samples) == 0 {
			continue
		}
		casesWithSamples++
		caseLangs := make(map[string]bool)
		anyHeldOut := false
		for _, s := range c.Samples {
			caseLangs[s.Language] = true
			if s.HeldOut {
				anyHeldOut = true
			}
		}
		if len(caseLangs) < requiredLanguageCount {
			violations = append(violations, Violation{
				Code:   "SAMPLE_LANGUAGE_COVERAGE",
				Case:   c.ID,
				Sample: "-",
				Side:   "case",
				Detail: fmt.Sprintf("pairs cover %d language(s); at least %d are required", len(caseLangs), requiredLanguageCount),
			})
		}
		if !anyHeldOut {
			violations = append(violations, Violation{
				Code:   "SAMPLE_HELD_OUT_MISSING",
				Case:   c.ID,
				Sample: "-",
				Side:   "case",
				Detail: "no pair is marked held out",
			})
		}

		for _, s := range c.Samples {
			if _, ok := wordchoice.LanguageScripts[s.Language]; !ok {
				return Report{}, &Error{
					Code:   "SAMPLE_LANGUAGE_UNSUPPORTED",
					Source: c.ID + ":" + s.ID,
					Detail: fmt.Sprintf("declared language %q is unsupported", s.Language),
				}
			}
			var mech []string
			for _, sym := range s.Violating.Symptoms {
				if !knownSymptoms[sym] {
					return Report{}, &Error{
						Code:   "SAMPLE_SYMPTOM_UNKNOWN",
						Source: c.ID + ":" + s.ID,
						Detail: fmt.Sprintf("symptom %q is unknown", sym),
					}
				}
				if mechanicalSymptoms[sym] {
					mech = append(mech, sym)
				}
			}
			sort.Strings(mech)

			dom := true
			for _, side := range []struct{ name, text string }{{"violating", s.Violating.Text}, {"satisfying", s.Satisfying.Text}} {
				if !dominant(side.text, s.Language) {
					dom = false
					violations = append(violations, Violation{
						Code:   "SAMPLE_SCRIPT_MISMATCH",
						Case:   c.ID,
						Sample: s.ID,
						Side:   side.name,
						Detail: fmt.Sprintf("text is not written in %q", s.Language),
					})
				}
			}
			if strings.TrimSpace(s.Violating.Text) == strings.TrimSpace(s.Satisfying.Text) {
				violations = append(violations, Violation{
					Code:   "SAMPLE_TEXTS_IDENTICAL",
					Case:   c.ID,
					Sample: s.ID,
					Side:   "satisfying",
					Detail: "the rewrite is identical to the violating text",
				})
			}

			if len(mech) > 0 && dom {
				mechanicalChecks += len(mech)
				vHits, err := FindPlaceholders(s.Violating.Text, s.Language)
				if err != nil {
					return Report{}, &Error{Code: "SAMPLE_PROSE_ERROR", Source: c.ID + ":" + s.ID, Detail: err.Error()}
				}
				if len(vHits) == 0 {
					violations = append(violations, Violation{
						Code:   "SAMPLE_SYMPTOM_ABSENT",
						Case:   c.ID,
						Sample: s.ID,
						Side:   "violating",
						Detail: fmt.Sprintf("declares %q but carries no placeholder reference", mech[0]),
					})
				}
				sHits, err := FindPlaceholders(s.Satisfying.Text, s.Language)
				if err != nil {
					return Report{}, &Error{Code: "SAMPLE_PROSE_ERROR", Source: c.ID + ":" + s.ID, Detail: err.Error()}
				}
				if len(sHits) > 0 {
					violations = append(violations, Violation{
						Code:   "SAMPLE_SYMPTOM_LEAKED",
						Case:   c.ID,
						Sample: s.ID,
						Side:   "satisfying",
						Detail: fmt.Sprintf("rewrite still carries placeholder reference %q", sHits[0]),
					})
				}
			}

			satCollapsed := collapseDigitGroupSpaces(s.Satisfying.Text)
			for _, term := range FindTerms(s.Violating.Text) {
				if termPresent(term, s.Satisfying.Text, satCollapsed) {
					preservedTerms++
				} else {
					violations = append(violations, Violation{
						Code:   "SAMPLE_TERM_DROPPED",
						Case:   c.ID,
						Sample: s.ID,
						Side:   "satisfying",
						Detail: fmt.Sprintf("violating text states %q and rewrite drops it", term),
					})
				}
			}

			if dom {
				pol, ok := policyCache[s.Language]
				if !ok {
					loaded, err := wordchoice.LoadPolicy(filepath.Join(coreDir, wordchoice.PolicyFileName), s.Language)
					if err != nil {
						if we, ok := err.(*wordchoice.Error); ok {
							return Report{}, &Error{Code: we.Code, Source: c.ID + ":" + s.ID, Detail: we.Detail}
						}
						return Report{}, err
					}
					pol = loaded
					policyCache[s.Language] = pol
				}
				wcRep, err := wordchoice.ScanText(s.Satisfying.Text, s.Language, pol)
				if err != nil {
					if we, ok := err.(*wordchoice.Error); ok {
						return Report{}, &Error{Code: we.Code, Source: c.ID + ":" + s.ID + ":satisfying", Detail: we.Detail}
					}
					return Report{}, err
				}
				for _, wv := range wcRep.Violations {
					violations = append(violations, Violation{
						Code:   "SAMPLE_WORD_CHOICE_VIOLATION",
						Case:   c.ID,
						Sample: s.ID,
						Side:   "satisfying",
						Detail: fmt.Sprintf("%q is not admitted in %q prose", wv.Word, s.Language),
					})
				}
			}

			sampleCount++
			langSet[s.Language] = true
			if s.HeldOut {
				heldOut++
			}
		}
	}

	if casesWithSamples == 0 {
		return Report{}, &Error{
			Code:   "SAMPLES_MISSING",
			Source: coreDir,
			Detail: "no case below this core carries a contrastive pair",
		}
	}
	langs := make([]string, 0, len(langSet))
	for l := range langSet {
		langs = append(langs, l)
	}
	sort.Strings(langs)

	return Report{
		Core:             filepath.Base(coreDir),
		CasesWithSamples: casesWithSamples,
		Samples:          sampleCount,
		HeldOutSamples:   heldOut,
		Languages:        langs,
		MechanicalChecks: mechanicalChecks,
		PreservedTerms:   preservedTerms,
		ViolationCount:   len(violations),
		Violations:       violations,
	}, nil
}
