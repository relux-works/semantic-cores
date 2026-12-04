package writereval

import (
	"fmt"
	"regexp"
	"strings"
	"unicode"
)

type Block struct {
	Number  int
	Kind    string
	Text    string
	Ordered bool
}
type Article struct {
	Title         string
	Blocks        []Block
	Opening       string
	SegmentedBody string
}

var headingRE = regexp.MustCompile(`^#{1,6}\s+`)
var listRE = regexp.MustCompile(`^(?:[-+*]|[0-9]+[.)])\s+`)
var orderedRE = regexp.MustCompile(`^[0-9]+[.)]\s+`)
var tableDividerRE = regexp.MustCompile(`^\|?\s*:?-{3,}:?\s*\|`)

// SegmentArticle assigns stable block indices; fenced code attaches to its predecessor.
func SegmentArticle(text string) Article {
	lines := strings.Split(strings.ReplaceAll(text, "\r\n", "\n"), "\n")
	a := Article{}
	first := -1
	for i, l := range lines {
		if strings.TrimSpace(l) != "" {
			first = i
			a.Title = strings.TrimSpace(strings.TrimPrefix(strings.TrimSpace(l), "# "))
			break
		}
	}
	if first < 0 {
		return a
	}
	// Prefer the explicit H1 title when present, preserving prior text as body.
	titleIndex := first
	inFence := ""
	for i, l := range lines {
		s := strings.TrimSpace(l)
		if strings.HasPrefix(s, "```") || strings.HasPrefix(s, "~~~") {
			marker := s[:3]
			if inFence == "" {
				inFence = marker
			} else if marker == inFence {
				inFence = ""
			}
			continue
		}
		if inFence == "" && strings.HasPrefix(s, "# ") {
			a.Title = strings.TrimSpace(s[2:])
			titleIndex = i
			break
		}
	}
	var current []string
	kind := ""
	ordered := false
	var presentation []string
	var blockPositions []int
	flush := func() {
		if len(current) == 0 {
			return
		}
		n := len(a.Blocks) + 1
		t := strings.Join(current, "\n")
		a.Blocks = append(a.Blocks, Block{n, kind, t, ordered})
		blockPositions = append(blockPositions, len(presentation))
		presentation = append(presentation, fmt.Sprintf("[P%d] %s", n, t))
		current = nil
	}
	for i := 0; i < len(lines); i++ {
		if i == titleIndex {
			flush()
			continue
		}
		s := strings.TrimSpace(lines[i])
		if s == "" {
			flush()
			continue
		}
		if strings.HasPrefix(s, "```") || strings.HasPrefix(s, "~~~") {
			flush()
			marker := s[:3]
			fence := []string{lines[i]}
			for i++; i < len(lines); i++ {
				fence = append(fence, lines[i])
				if strings.HasPrefix(strings.TrimSpace(lines[i]), marker) {
					break
				}
			}
			code := strings.Join(fence, "\n")
			if len(a.Blocks) == 0 {
				a.Blocks = append(a.Blocks, Block{1, "code", code, false})
				blockPositions = append(blockPositions, len(presentation))
				presentation = append(presentation, "[P1] "+code)
			} else {
				j := len(a.Blocks) - 1
				a.Blocks[j].Text += "\n" + code
				presentation[blockPositions[j]] += "\n" + code
			}
			continue
		}
		if headingRE.MatchString(s) {
			flush()
			presentation = append(presentation, s)
			continue
		}
		next := "prose"
		ord := false
		if listRE.MatchString(s) {
			next = "list"
			ord = orderedRE.MatchString(s)
		} else if strings.HasPrefix(s, ">") {
			next = "quote"
		} else if strings.Contains(s, "|") && (strings.HasPrefix(s, "|") || (len(current) > 0 && kind == "table") || (i+1 < len(lines) && tableDividerRE.MatchString(strings.TrimSpace(lines[i+1])))) {
			next = "table"
		}
		if len(current) > 0 && kind == "list" && next == "prose" {
			current = append(current, lines[i])
			continue
		}
		if next == "list" || kind != next {
			flush()
		}
		if len(current) == 0 {
			kind = next
			ordered = ord
		}
		current = append(current, lines[i])
	}
	flush()
	a.SegmentedBody = strings.Join(presentation, "\n\n")
	a.Opening = openingSlice(a.Blocks)
	return a
}

func withoutCode(text string) string {
	var out []string
	fence := ""
	for _, l := range strings.Split(text, "\n") {
		s := strings.TrimSpace(l)
		if strings.HasPrefix(s, "```") || strings.HasPrefix(s, "~~~") {
			m := s[:3]
			if fence == "" {
				fence = m
			} else if fence == m {
				fence = ""
			}
			continue
		}
		if fence == "" {
			out = append(out, l)
		}
	}
	return strings.Join(out, "\n")
}
func sentences(s string) []string {
	r := []rune(strings.Join(strings.Fields(s), " "))
	start := 0
	var out []string
	for i, c := range r {
		if strings.ContainsRune(".!?。！？", c) && (i+1 == len(r) || unicode.IsSpace(r[i+1])) {
			out = append(out, strings.TrimSpace(string(r[start:i+1])))
			start = i + 1
		}
	}
	if tail := strings.TrimSpace(string(r[start:])); tail != "" {
		out = append(out, tail)
	}
	return out
}
func openingSlice(blocks []Block) string {
	if len(blocks) == 0 {
		return ""
	}
	first := strings.Join(strings.Fields(withoutCode(blocks[0].Text)), " ")
	if n := len(strings.Fields(first)); n >= 40 && n <= 140 {
		return first
	}
	var all []string
	for _, b := range blocks {
		all = append(all, sentences(withoutCode(b.Text))...)
	}
	var chosen []string
	n := 0
	for _, s := range all {
		w := len(strings.Fields(s))
		if n+w > 140 && n >= 40 {
			break
		}
		chosen = append(chosen, s)
		n += w
		if n >= 40 && len(strings.Fields(first)) < 40 {
			break
		}
		if n >= 140 {
			break
		}
	}
	return strings.Join(chosen, " ")
}

// VerifyP2Canary fails closed whenever a planted sentinel reaches the entry request.
func VerifyP2Canary(prompt, sentinel string) error {
	if sentinel == "" || strings.Contains(prompt, sentinel) {
		return fmt.Errorf("CANARY_LEAK_DETECTED: sentinel in entry request")
	}
	return nil
}
