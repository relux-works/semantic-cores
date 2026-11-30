// Package wordchoice fails closed when prose in a target language keeps
// gratuitous foreign words outside canonical terms, exact proper names,
// identifiers by shape, or blockquoted quotations.
package wordchoice

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"unicode"
	"unicode/utf8"
)

// PolicyFileName is the expected policy filename under a core directory.
const PolicyFileName = "word-choice.json"

// LanguageScripts maps supported target language codes to Unicode script names.
var LanguageScripts = map[string]string{
	"en": "LATIN",
	"ru": "CYRILLIC",
	"uk": "CYRILLIC",
	"hy": "ARMENIAN",
	"ka": "GEORGIAN",
}

// Error represents a named, fail-closed gate error (not a prose violation).
type Error struct {
	Code   string
	Source string
	Detail string
}

func (e *Error) Error() string {
	return fmt.Sprintf("%s: %s: %s", e.Code, e.Source, e.Detail)
}

type maskEntry struct {
	text string
	kind string // "canonical" or "name"
}

// Policy holds exemptions split into letters-only lookups and pre-tokenization masks.
type Policy struct {
	Names          map[string]bool
	CanonicalWords map[string]bool
	Masks          []maskEntry
}

// Violation is one located gratuitous foreign word in prose.
type Violation struct {
	Code   string `json:"code"`
	Line   int    `json:"line"`
	Column int    `json:"column"`
	Word   string `json:"word"`
	Detail string `json:"detail"`
}

func (v Violation) Format(source string) string {
	return fmt.Sprintf("%s: %s:%d:%d: %s", v.Code, source, v.Line, v.Column, v.Detail)
}

// Report is the measured word-choice gate output.
type Report struct {
	Language       string      `json:"language"`
	Script         string      `json:"script"`
	TargetLetters  int         `json:"target_letters"`
	TotalLetters   int         `json:"total_letters"`
	ForeignWords   int         `json:"foreign_words"`
	Canonical      int         `json:"canonical"`
	Names          int         `json:"names"`
	Identifiers    int         `json:"identifiers"`
	ViolationCount int         `json:"violation_count"`
	Violations     []Violation `json:"violations"`
}

// Summary returns the concise human-readable report line.
func (r Report) Summary() string {
	return fmt.Sprintf(
		"target=%s script=%s; letters %d/%d in target script; foreign words %d: canonical %d, names %d, identifiers %d, violations %d",
		r.Language, r.Script, r.TargetLetters, r.TotalLetters,
		r.ForeignWords, r.Canonical, r.Names, r.Identifiers, len(r.Violations),
	)
}

var (
	fenceRe           = regexp.MustCompile("^[ \t]{0,3}(```|~~~)")
	blockquoteRe      = regexp.MustCompile(`^[ \t]{0,3}>`)
	frontMatterKeyRe  = regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_.-]*:(?:[ \t]|$)`)
	urlRe             = regexp.MustCompile(`(?:https?://|www\.)[^\s<>()\[\]]+`)
	linkDestRe        = regexp.MustCompile(`\]\((?:<[^<>\n]*>|[^\s()]*)(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\)))?[ \t]*\)`)
	autolinkRe        = regexp.MustCompile(`<[^<>\s]+@[^<>\s]+>|<[A-Za-z][A-Za-z0-9+.-]*:[^<>\s]*>`)
	htmlCommentRe     = regexp.MustCompile(`(?s)<!--.*?-->`)
	htmlTagRe         = regexp.MustCompile(`</?[A-Za-z][A-Za-z0-9-]*(?:\s+[A-Za-z_:][\w.:-]*(?:\s*=\s*(?:"[^"\n]*"|'[^'\n]*'|[^\s"'=<>` + "`" + `]+))?)*\s*/?>`)
	policyEntryToken  = func(r rune) bool {
		return unicode.IsLetter(r) || unicode.IsDigit(r) || strings.ContainsRune(".'’-/#@+_", r)
	}
	wordStripChars = ".'’-/#@+"
)

// ScriptOf returns the uppercase Unicode script name of a letter rune, or "".
func ScriptOf(r rune) string {
	if !unicode.IsLetter(r) {
		return ""
	}
	switch {
	case unicode.In(r, unicode.Latin):
		return "LATIN"
	case unicode.In(r, unicode.Cyrillic):
		return "CYRILLIC"
	case unicode.In(r, unicode.Armenian):
		return "ARMENIAN"
	case unicode.In(r, unicode.Georgian):
		return "GEORGIAN"
	}
	for name, table := range unicode.Scripts {
		if unicode.In(r, table) {
			return strings.ToUpper(name)
		}
	}
	return "OTHER"
}

// LettersByScript counts letter runes grouped by script.
func LettersByScript(text string) map[string]int {
	counts := make(map[string]int)
	for _, r := range text {
		if s := ScriptOf(r); s != "" {
			counts[s]++
		}
	}
	return counts
}

func isAllLetters(s string) bool {
	if s == "" {
		return false
	}
	for _, r := range s {
		if !unicode.IsLetter(r) {
			return false
		}
	}
	return true
}

func validPolicyEntry(s string) bool {
	if s == "" || strings.TrimSpace(s) != s {
		return false
	}
	prevSpace := false
	for _, r := range s {
		if r == ' ' {
			if prevSpace {
				return false
			}
			prevSpace = true
			continue
		}
		prevSpace = false
		if !policyEntryToken(r) {
			return false
		}
	}
	return !prevSpace
}

func parseStringList(v any, source, loc string) ([]string, error) {
	arr, ok := v.([]any)
	if !ok {
		return nil, &Error{Code: "POLICY_INVALID", Source: source, Detail: loc + " must be an array of strings"}
	}
	out := make([]string, 0, len(arr))
	seen := make(map[string]bool, len(arr))
	for i, item := range arr {
		s, ok := item.(string)
		if !ok || strings.TrimSpace(s) == "" || s != strings.TrimSpace(s) {
			return nil, &Error{Code: "POLICY_INVALID", Source: source, Detail: fmt.Sprintf("%s[%d] must be a trimmed non-empty string", loc, i)}
		}
		if !validPolicyEntry(s) {
			return nil, &Error{
				Code:   "POLICY_INVALID",
				Source: source,
				Detail: fmt.Sprintf("%s[%d] entry %q contains characters the gate cannot match in prose", loc, i, s),
			}
		}
		folded := strings.ToLower(s)
		if seen[folded] {
			return nil, &Error{Code: "POLICY_INVALID", Source: source, Detail: fmt.Sprintf("%s[%d] duplicates %q", loc, i, s)}
		}
		seen[folded] = true
		out = append(out, s)
	}
	return out, nil
}

// LoadPolicy loads and validates word-choice.json for one target language.
func LoadPolicy(policyPath, language string) (*Policy, error) {
	targetScript, ok := LanguageScripts[language]
	if !ok {
		return nil, &Error{Code: "LANGUAGE_UNSUPPORTED", Source: language, Detail: "unsupported target language"}
	}
	data, err := os.ReadFile(policyPath)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, &Error{Code: "POLICY_MISSING", Source: policyPath, Detail: "word-choice policy does not exist"}
		}
		return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: err.Error()}
	}
	if !utf8.Valid(data) {
		return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: "invalid UTF-8"}
	}
	var raw any
	if err := json.Unmarshal(data, &raw); err != nil {
		return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: err.Error()}
	}
	doc, ok := raw.(map[string]any)
	if !ok {
		return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: "top-level JSON value must be an object"}
	}
	for _, req := range []string{"languages", "names"} {
		if _, exists := doc[req]; !exists {
			return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: "missing required field: " + req}
		}
	}
	namesList, err := parseStringList(doc["names"], policyPath, "$.names")
	if err != nil {
		return nil, err
	}
	langsObj, ok := doc["languages"].(map[string]any)
	if !ok {
		return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: "$.languages must be an object"}
	}
	rawSec, exists := langsObj[language]
	if !exists {
		return nil, &Error{
			Code:   "LANGUAGE_NOT_IN_POLICY",
			Source: policyPath,
			Detail: fmt.Sprintf("policy has no section for target language %q", language),
		}
	}
	sec, ok := rawSec.(map[string]any)
	if !ok {
		return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: fmt.Sprintf("$.languages.%s must be an object", language)}
	}
	rawCan, exists := sec["canonical"]
	if !exists {
		return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: fmt.Sprintf("$.languages.%s must contain a canonical array", language)}
	}
	canonicalList, err := parseStringList(rawCan, policyPath, fmt.Sprintf("$.languages.%s.canonical", language))
	if err != nil {
		return nil, err
	}

	p := &Policy{
		Names:          make(map[string]bool),
		CanonicalWords: make(map[string]bool),
	}
	for _, name := range namesList {
		if len(LettersByScript(name)) == 0 {
			return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: fmt.Sprintf("$.names entry %q contains no letters", name)}
		}
		if !isAllLetters(name) {
			p.Masks = append(p.Masks, maskEntry{text: name, kind: "name"})
		} else {
			p.Names[name] = true
		}
	}
	for _, term := range canonicalList {
		scripts := LettersByScript(term)
		if len(scripts) == 0 {
			return nil, &Error{Code: "POLICY_INVALID", Source: policyPath, Detail: fmt.Sprintf("canonical entry %q contains no letters", term)}
		}
		if scripts[targetScript] > 0 {
			return nil, &Error{
				Code:   "POLICY_INVALID",
				Source: policyPath,
				Detail: fmt.Sprintf("canonical entry %q is written in target script %s", term, targetScript),
			}
		}
		if !isAllLetters(term) {
			p.Masks = append(p.Masks, maskEntry{text: term, kind: "canonical"})
		} else {
			p.CanonicalWords[strings.ToLower(term)] = true
		}
	}
	sort.SliceStable(p.Masks, func(i, j int) bool {
		return utf8.RuneCountInString(p.Masks[i].text) > utf8.RuneCountInString(p.Masks[j].text)
	})
	return p, nil
}

func blankPreservingNewlines(s string) string {
	var b strings.Builder
	b.Grow(len(s))
	for _, r := range s {
		if r == '\n' {
			b.WriteByte('\n')
		} else {
			b.WriteByte(' ')
		}
	}
	return b.String()
}

func blankRegex(text string, re *regexp.Regexp) string {
	return re.ReplaceAllStringFunc(text, blankPreservingNewlines)
}

func blankFrontMatter(text string) string {
	lines := strings.Split(text, "\n")
	if len(lines) < 3 {
		return text
	}
	first := strings.TrimRight(lines[0], " \t")
	if first != "---" {
		return text
	}
	if !frontMatterKeyRe.MatchString(lines[1]) {
		return text
	}
	for i := 2; i < len(lines); i++ {
		if strings.TrimRight(lines[i], " \t") == "---" {
			for j := 0; j <= i; j++ {
				lines[j] = strings.Repeat(" ", utf8.RuneCountInString(lines[j]))
			}
			return strings.Join(lines, "\n")
		}
	}
	return text
}

func blankInlineCode(text string) string {
	runes := []rune(text)
	n := len(runes)
	out := make([]rune, n)
	copy(out, runes)
	for i := 0; i < n; {
		if runes[i] != '`' {
			i++
			continue
		}
		start := i
		ticks := 0
		for i < n && runes[i] == '`' {
			ticks++
			i++
		}
		// Find matching closing run of exact length `ticks` on same/subsequent lines.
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
			if cTicks == ticks && cStart > i {
				found = j
				break
			}
		}
		if found > 0 {
			for k := start; k < found; k++ {
				if out[k] != '\n' {
					out[k] = ' '
				}
			}
			i = found
		}
	}
	return string(out)
}

// ExtractProse strips non-prose Markdown constructs while keeping line/column positions.
func ExtractProse(text string) (string, error) {
	text = strings.ReplaceAll(text, "\r\n", "\n")
	text = blankFrontMatter(text)

	lines := strings.Split(text, "\n")
	inFence := ""
	fenceLine := 0
	for i, line := range lines {
		m := fenceRe.FindStringSubmatch(line)
		if inFence == "" {
			if len(m) > 1 {
				inFence = m[1]
				fenceLine = i + 1
				lines[i] = ""
			} else if blockquoteRe.MatchString(line) {
				lines[i] = ""
			}
		} else {
			lines[i] = ""
			if len(m) > 1 && m[1] == inFence {
				inFence = ""
			}
		}
	}
	if inFence != "" {
		return "", &Error{
			Code:   "FENCE_UNCLOSED",
			Source: "<text>",
			Detail: fmt.Sprintf("code fence %s opened on line %d is never closed", inFence, fenceLine),
		}
	}
	text = strings.Join(lines, "\n")
	text = blankInlineCode(text)
	text = blankRegex(text, urlRe)
	text = blankRegex(text, linkDestRe)
	text = blankRegex(text, autolinkRe)
	text = blankRegex(text, htmlCommentRe)
	text = blankRegex(text, htmlTagRe)
	return text, nil
}

func isWordRune(r rune) bool {
	return unicode.IsLetter(r) || unicode.IsDigit(r) || r == '_'
}

func maskListed(text string, masks []maskEntry) (string, int, int) {
	runes := []rune(text)
	canonicalHits := 0
	nameHits := 0
	for _, m := range masks {
		needle := []rune(m.text)
		nLen := len(needle)
		if nLen == 0 || nLen > len(runes) {
			continue
		}
		caseInsensitive := m.kind == "canonical"
		lowerNeedle := []rune(strings.ToLower(m.text))
		for i := 0; i <= len(runes)-nLen; {
			if i > 0 && isWordRune(runes[i-1]) {
				i++
				continue
			}
			if i+nLen < len(runes) && isWordRune(runes[i+nLen]) {
				i++
				continue
			}
			matched := true
			for k := 0; k < nLen; k++ {
				if caseInsensitive {
					if unicode.ToLower(runes[i+k]) != lowerNeedle[k] {
						matched = false
						break
					}
				} else if runes[i+k] != needle[k] {
					matched = false
					break
				}
			}
			if matched {
				for k := 0; k < nLen; k++ {
					if runes[i+k] != '\n' {
						runes[i+k] = ' '
					}
				}
				if caseInsensitive {
					canonicalHits++
				} else {
					nameHits++
				}
				i += nLen
			} else {
				i++
			}
		}
	}
	return string(runes), canonicalHits, nameHits
}

type segment struct {
	text       string
	runeOffset int
	identifier bool
}

func isInnerUnderscore(runes []rune, idx int) bool {
	left := idx - 1
	for left >= 0 && runes[left] == '_' {
		left--
	}
	right := idx + 1
	for right < len(runes) && runes[right] == '_' {
		right++
	}
	return left >= 0 && right < len(runes) &&
		(unicode.IsLetter(runes[left]) || unicode.IsDigit(runes[left])) &&
		(unicode.IsLetter(runes[right]) || unicode.IsDigit(runes[right]))
}

func stripEmphasis(word string) (string, []int) {
	runes := []rune(word)
	var cleaned []rune
	var idxMap []int
	for i, r := range runes {
		if r != '_' || isInnerUnderscore(runes, i) {
			cleaned = append(cleaned, r)
			idxMap = append(idxMap, i)
		}
	}
	return string(cleaned), idxMap
}

func isASCIIExt(s string) bool {
	if len(s) == 0 || len(s) > 4 {
		return false
	}
	for i := 0; i < len(s); i++ {
		if s[i] < 'a' || s[i] > 'z' {
			return false
		}
	}
	return true
}

func joinedSegments(word string) []segment {
	for _, r := range word {
		if unicode.IsDigit(r) || r == '_' || r == '#' || r == '@' {
			return []segment{{text: word, runeOffset: 0, identifier: true}}
		}
	}
	if !strings.ContainsAny(word, "./+") {
		return []segment{{text: word, runeOffset: 0, identifier: false}}
	}
	parts := strings.FieldsFunc(word, func(r rune) bool { return r == '.' || r == '/' || r == '+' })
	// Check for empty parts (repeated joiners) by manual split
	var rawParts []string
	start := 0
	runes := []rune(word)
	for i, r := range runes {
		if r == '.' || r == '/' || r == '+' {
			rawParts = append(rawParts, string(runes[start:i]))
			start = i + 1
		}
	}
	rawParts = append(rawParts, string(runes[start:]))
	_ = parts
	for _, p := range rawParts {
		if !isAllLetters(p) {
			return []segment{{text: word, runeOffset: 0, identifier: true}}
		}
	}
	if strings.ContainsRune(word, '.') && isASCIIExt(rawParts[len(rawParts)-1]) {
		return []segment{{text: word, runeOffset: 0, identifier: true}}
	}
	out := make([]segment, 0, len(rawParts))
	pos := 0
	for _, p := range rawParts {
		out = append(out, segment{text: p, runeOffset: pos, identifier: false})
		pos += utf8.RuneCountInString(p) + 1
	}
	return out
}

func splitCompound(word, targetScript string) []segment {
	runes := []rune(word)
	var parts []string
	start := 0
	for i, r := range runes {
		if r == '-' || r == '_' {
			parts = append(parts, string(runes[start:i]))
			start = i + 1
		}
	}
	parts = append(parts, string(runes[start:]))

	hasTarget := false
	if len(parts) > 1 {
		for _, p := range parts {
			if LettersByScript(p)[targetScript] > 0 {
				hasTarget = true
				break
			}
		}
	}
	if !hasTarget {
		return joinedSegments(word)
	}
	var out []segment
	pos := 0
	for _, p := range parts {
		for _, seg := range joinedSegments(p) {
			out = append(out, segment{text: seg.text, runeOffset: pos + seg.runeOffset, identifier: seg.identifier})
		}
		pos += utf8.RuneCountInString(p) + 1
	}
	return out
}

type pieceItem struct {
	text       string
	runeOffset int
}

func judgedPieces(seg string) []pieceItem {
	var out []pieceItem
	offset := 0
	for _, hPart := range strings.Split(seg, "-") {
		pOff := offset
		runes := []rune(hPart)
		start := 0
		idx := 0
		emit := func(sub string) {
			if idx == 0 || utf8.RuneCountInString(sub) > 1 {
				out = append(out, pieceItem{text: sub, runeOffset: pOff})
			}
			pOff += utf8.RuneCountInString(sub) + 1
			idx++
		}
		for i, r := range runes {
			if r == '\'' || r == '’' {
				emit(string(runes[start:i]))
				start = i + 1
			}
		}
		emit(string(runes[start:]))
		offset += utf8.RuneCountInString(hPart) + 1
	}
	return out
}

func foreignRuns(piece, targetScript string) []pieceItem {
	runes := []rune(piece)
	var out []pieceItem
	for i := 0; i < len(runes); {
		sc := ScriptOf(runes[i])
		j := i + 1
		for j < len(runes) && ScriptOf(runes[j]) == sc {
			j++
		}
		if sc != "" && sc != targetScript {
			out = append(out, pieceItem{text: string(runes[i:j]), runeOffset: i})
		}
		i = j
	}
	return out
}

func isCamelCase(s string) bool {
	runes := []rune(s)
	hasLower := false
	hasInnerUpper := false
	for i, r := range runes {
		if unicode.IsLower(r) {
			hasLower = true
		}
		if i > 0 && unicode.IsUpper(r) {
			hasInnerUpper = true
		}
	}
	return hasLower && hasInnerUpper
}

func runeLineCol(runes []rune, pos int) (line, col int) {
	line = 1
	col = 1
	for i := 0; i < pos && i < len(runes); i++ {
		if runes[i] == '\n' {
			line++
			col = 1
		} else {
			col++
		}
	}
	return line, col
}

// ScanText scans one Markdown text against policy and returns a measured Report.
func ScanText(text, language string, policy *Policy) (Report, error) {
	targetScript, ok := LanguageScripts[language]
	if !ok {
		return Report{}, &Error{Code: "LANGUAGE_UNSUPPORTED", Source: language, Detail: "unsupported target language"}
	}
	prose, err := ExtractProse(text)
	if err != nil {
		return Report{}, err
	}
	letters := LettersByScript(prose)
	totalLetters := 0
	for _, c := range letters {
		totalLetters += c
	}
	targetLetters := letters[targetScript]
	if totalLetters == 0 {
		return Report{}, &Error{Code: "PROSE_EMPTY", Source: "<text>", Detail: "no prose letters remain after stripping non-prose"}
	}
	if targetLetters*2 <= totalLetters {
		return Report{}, &Error{
			Code:   "TARGET_SCRIPT_NOT_DOMINANT",
			Source: "<text>",
			Detail: fmt.Sprintf("only %d/%d prose letters are %s; text is not written in %q", targetLetters, totalLetters, targetScript, language),
		}
	}

	masked, canonical, names := maskListed(prose, policy.Masks)
	foreignWords := canonical + names
	identifiers := 0
	violations := []Violation{}

	runes := []rune(masked)
	for i := 0; i < len(runes); {
		if !policyEntryToken(runes[i]) {
			i++
			continue
		}
		start := i
		for i < len(runes) && policyEntryToken(runes[i]) {
			i++
		}
		rawRunes := runes[start:i]
		// Trim leading/trailing strip chars while tracking rune offset.
		trimStart := 0
		for trimStart < len(rawRunes) && strings.ContainsRune(wordStripChars, rawRunes[trimStart]) {
			trimStart++
		}
		trimEnd := len(rawRunes)
		for trimEnd > trimStart && strings.ContainsRune(wordStripChars, rawRunes[trimEnd-1]) {
			trimEnd--
		}
		if trimStart >= trimEnd {
			continue
		}
		stripped := string(rawRunes[trimStart:trimEnd])
		tokOffset := start + trimStart
		scripts := LettersByScript(stripped)
		if len(scripts) == 0 || (len(scripts) == 1 && scripts[targetScript] > 0) {
			continue
		}
		cleaned, idxMap := stripEmphasis(stripped)
		for _, seg := range splitCompound(cleaned, targetScript) {
			if seg.identifier {
				foreignWords++
				identifiers++
				continue
			}
			for _, p := range judgedPieces(seg.text) {
				for _, run := range foreignRuns(p.text, targetScript) {
					foreignWords++
					folded := strings.ToLower(run.text)
					switch {
					case policy.CanonicalWords[folded]:
						canonical++
					case policy.Names[run.text]:
						names++
					case isCamelCase(run.text):
						identifiers++
					default:
						pos := tokOffset + idxMap[seg.runeOffset+p.runeOffset+run.runeOffset]
						line, col := runeLineCol(runes, pos)
						violations = append(violations, Violation{
							Code:   "FOREIGN_WORD_NOT_CANONICAL",
							Line:   line,
							Column: col,
							Word:   run.text,
							Detail: fmt.Sprintf("%q is not a canonical %s term, listed name, identifier, or blockquoted quotation", run.text, language),
						})
					}
				}
			}
		}
	}

	return Report{
		Language:       language,
		Script:         targetScript,
		TargetLetters:  targetLetters,
		TotalLetters:   totalLetters,
		ForeignWords:   foreignWords,
		Canonical:      canonical,
		Names:          names,
		Identifiers:    identifiers,
		ViolationCount: len(violations),
		Violations:     violations,
	}, nil
}

// GateFile reads textPath and scans it against coreDir/word-choice.json.
func GateFile(textPath, language, coreDir string) (Report, error) {
	if _, ok := LanguageScripts[language]; !ok {
		return Report{}, &Error{Code: "LANGUAGE_UNSUPPORTED", Source: language, Detail: "unsupported target language"}
	}
	policy, err := LoadPolicy(filepath.Join(coreDir, PolicyFileName), language)
	if err != nil {
		return Report{}, err
	}
	data, err := os.ReadFile(textPath)
	if err != nil {
		if os.IsNotExist(err) {
			return Report{}, &Error{Code: "TEXT_MISSING", Source: textPath, Detail: "text file does not exist"}
		}
		return Report{}, &Error{Code: "TEXT_READ_ERROR", Source: textPath, Detail: err.Error()}
	}
	if !utf8.Valid(data) {
		return Report{}, &Error{Code: "TEXT_READ_ERROR", Source: textPath, Detail: "invalid UTF-8"}
	}
	rep, err := ScanText(string(data), language, policy)
	if err != nil {
		if we, ok := err.(*Error); ok {
			return Report{}, &Error{Code: we.Code, Source: textPath, Detail: we.Detail}
		}
		return Report{}, err
	}
	return rep, nil
}
