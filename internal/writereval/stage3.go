package writereval

import (
	"encoding/json"
	"fmt"
	"os"
	"regexp"
	"strings"
	"unicode"
)

type TermRule struct {
	Pattern      string   `json:"pattern"`
	DomainExempt []string `json:"domain_exempt"`
	Note         string   `json:"note"`
}
type LanguagePolicy struct {
	AllowlistPrefixes []string   `json:"allowlist_prefixes"`
	LazyCalques       []TermRule `json:"lazy_calques"`
	PuristCalques     []TermRule `json:"purist_calques"`
}
type WordChoicePolicy struct {
	Languages map[string]LanguagePolicy `json:"languages"`
}
type TermFlag struct {
	Direction string `json:"direction"`
	Term      string `json:"term"`
	Excerpt   string `json:"excerpt"`
}
type Stage3Telemetry struct {
	Bytes              int        `json:"bytes"`
	Words              int        `json:"words"`
	NonWSRunes         int        `json:"non_ws_runes"`
	DashCount          int        `json:"dash_count"`
	DashPer1KRunes     float64    `json:"dash_per_1k_runes"`
	AntithesisHits     int        `json:"antithesis_hits"`
	ListWordShare      float64    `json:"list_word_share"`
	TermFlags          []TermFlag `json:"term_flags"`
	ForeignScriptShare float64    `json:"foreign_script_share"`
}

func compileTerm(pattern string) (*regexp.Regexp, error) {
	return regexp.Compile(`(?i)(?:^|[^\p{L}\p{N}_])(?:` + pattern + `)`)
}
func LoadWordChoice(path string) (WordChoicePolicy, error) {
	var p WordChoicePolicy
	data, e := os.ReadFile(path)
	if e != nil {
		return p, e
	}
	if e = json.Unmarshal(data, &p); e != nil {
		return p, e
	}
	if len(p.Languages) == 0 {
		return p, fmt.Errorf("INVALID_WORD_POLICY: no languages")
	}
	for _, l := range p.Languages {
		for _, set := range [][]TermRule{l.LazyCalques, l.PuristCalques} {
			for _, r := range set {
				if r.Pattern == "" {
					return p, fmt.Errorf("INVALID_WORD_POLICY: empty pattern")
				}
				if _, e := compileTerm(r.Pattern); e != nil {
					return p, e
				}
			}
		}
	}
	return p, nil
}
func ScanWordChoice(text, lang, taskDomain string, p WordChoicePolicy) ([]TermFlag, error) {
	flags := []TermFlag{}
	l, ok := p.Languages[lang]
	if !ok {
		return flags, nil
	}
	for i, set := range [][]TermRule{l.LazyCalques, l.PuristCalques} {
		for _, r := range set {
			exempt := false
			for _, d := range r.DomainExempt {
				if d != "" && strings.Contains(strings.ToLower(taskDomain), strings.ToLower(d)) {
					exempt = true
				}
			}
			if exempt {
				continue
			}
			re, e := compileTerm(r.Pattern)
			if e != nil {
				return nil, e
			}
			// Start one rune after each match's start to permit adjacent matches sharing a boundary.
			offset := 0
			for offset < len(text) {
				loc := re.FindStringIndex(text[offset:])
				if loc == nil {
					break
				}
				start, end := offset+loc[0], offset+loc[1]
				match := text[start:end]
				match = strings.TrimLeftFunc(match, func(r rune) bool { return !unicode.IsLetter(r) && !unicode.IsNumber(r) && r != '_' })
				word := regexp.MustCompile(`^[\p{L}\p{N}_]+`).FindString(match)
				allowed := false
				for _, prefix := range l.AllowlistPrefixes {
					if strings.HasPrefix(strings.ToLower(word), strings.ToLower(prefix)) {
						allowed = true
					}
				}
				if !allowed {
					direction := "lazy_calque"
					if i == 1 {
						direction = "purist_calque"
					}
					flags = append(flags, TermFlag{direction, match, match})
				}
				offset = end
				if end <= start {
					break
				}
			}
		}
	}
	return flags, nil
}

var antithesisREs = []*regexp.Regexp{
	regexp.MustCompile(`(?i)(?:^|[^\p{L}])not\s+[^.!?\n]{1,160},?\s+but\s+[^.!?\n]{1,160}`),
	regexp.MustCompile(`(?i)(?:^|[^\p{L}])it\s+(?:isn't|isn’t|is not)\s+[^.!?\n]{1,160}\.\s+it(?:'s|’s| is)\s+[^.!?\n]{1,160}`),
	regexp.MustCompile(`(?i)(?:^|[^\p{L}])не\s+[^.!?\n]{1,160},\s+а\s+[^.!?\n]{1,160}`),
	regexp.MustCompile(`(?i)(?:^|[^\p{L}])это\s+не\s+[^.!?\n]{1,160}\.\s+это\s+[^.!?\n]{1,160}`),
}

func MeasureStage3(text, lang, genre, domain string, p WordChoicePolicy) (Stage3Telemetry, error) {
	m := Stage3Telemetry{TermFlags: []TermFlag{}}
	a := SegmentArticle(text)
	var prose []string
	listWords := 0
	for _, b := range a.Blocks {
		s := withoutCode(b.Text)
		lines := strings.Split(s, "\n")
		for i, line := range lines {
			line = strings.TrimSpace(line)
			switch b.Kind {
			case "list":
				line = listRE.ReplaceAllString(line, "")
			case "quote":
				line = strings.TrimSpace(strings.TrimLeft(line, ">"))
			case "table":
				if tableDividerRE.MatchString(line) {
					line = ""
				} else {
					line = strings.ReplaceAll(line, "|", " ")
				}
			}
			lines[i] = line
		}
		s = strings.Join(lines, "\n")
		w := len(strings.Fields(s))
		m.Words += w
		if b.Kind == "list" && !(genre == "guide" && b.Ordered) {
			listWords += w
		}
		prose = append(prose, s)
	}
	body := strings.Join(prose, "\n\n")
	m.Bytes = len(body)
	letters, foreign := 0, 0
	runes := []rune(body)
	for i, r := range runes {
		if !unicode.IsSpace(r) {
			m.NonWSRunes++
		}
		if r == '—' || r == '–' {
			m.DashCount++
		}
		if r == '-' && i > 0 && i+1 < len(runes) && runes[i-1] == ' ' && runes[i+1] == ' ' {
			m.DashCount++
		}
		if unicode.IsLetter(r) {
			letters++
			if (lang == "ru" && !unicode.In(r, unicode.Cyrillic)) || (lang == "en" && !unicode.In(r, unicode.Latin)) {
				foreign++
			}
		}
	}
	if m.NonWSRunes > 0 {
		m.DashPer1KRunes = float64(m.DashCount) * 1000 / float64(m.NonWSRunes)
	}
	if m.Words > 0 {
		m.ListWordShare = float64(listWords) / float64(m.Words)
	}
	if letters > 0 {
		m.ForeignScriptShare = float64(foreign) / float64(letters)
	}
	for _, re := range antithesisREs {
		m.AntithesisHits += len(re.FindAllStringIndex(body, -1))
	}
	var e error
	m.TermFlags, e = ScanWordChoice(body, lang, domain, p)
	return m, e
}
