// Package markers implements reversible, eval-only instruction-marker
// instrumentation ([DW-01..DW-12]) and deterministic structural citation
// verification for semantic cores without ever modifying production CORE.md.
package markers

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"regexp"
	"strconv"
	"strings"
)

var (
	prefixRe       = regexp.MustCompile(`^[A-Z]{2,6}$`)
	numberedLineRe = regexp.MustCompile(`^([1-9][0-9]*)\.\s+(.+)$`)
	existingTagRe  = regexp.MustCompile(`\[[A-Z]{2,6}-[0-9]{2,3}\]`)
)

// RuleUnit records one deterministically anchored invariant from a frozen CORE.md.
type RuleUnit struct {
	ID         string `json:"id"`
	Ordinal    int    `json:"ordinal"`
	Anchor     string `json:"anchor"`
	Text       string `json:"text"`
	TaggedLine string `json:"tagged_line"`
}

// TaggedCore holds a disposable, pinned-SHA-256 tagged evaluation copy of CORE.md.
type TaggedCore struct {
	Prefix       string     `json:"prefix"`
	SourceSHA256 string     `json:"source_sha256"`
	SourceBytes  int        `json:"source_bytes"`
	TaggedSHA256 string     `json:"tagged_sha256"`
	TaggedBytes  []byte     `json:"-"`
	Units        []RuleUnit `json:"units"`
}

// UnitByID returns the RuleUnit for a marker ID if present.
func (tc *TaggedCore) UnitByID(id string) (RuleUnit, bool) {
	for _, u := range tc.Units {
		if u.ID == id {
			return u, true
		}
	}
	return RuleUnit{}, false
}

func sha256Hex(b []byte) string {
	sum := sha256.Sum256(b)
	return hex.EncodeToString(sum[:])
}

func makeAnchor(text string) string {
	const maxRunes = 48
	r := []rune(strings.TrimSpace(text))
	if len(r) <= maxRunes {
		return string(r)
	}
	return string(r[:maxRunes])
}

// TagCore deterministically inserts [<prefix>-01]..[<prefix>-NN] into a
// disposable in-memory copy of CORE.md and fails closed unless:
//   - prefix matches ^[A-Z]{2,6}$
//   - source CORE.md contains no pre-existing diagnostic markers
//   - invariants are consecutively numbered 1..N (N >= 1) with unique anchors
//   - UntagCore recovers byte-for-byte identical source bytes matching SourceSHA256.
func TagCore(coreBytes []byte, prefix string) (*TaggedCore, error) {
	if prefix == "" {
		prefix = "DW"
	}
	if !prefixRe.MatchString(prefix) {
		return nil, fmt.Errorf("INVALID_PREFIX: %q must match ^[A-Z]{2,6}$", prefix)
	}
	if len(bytes.TrimSpace(coreBytes)) == 0 {
		return nil, fmt.Errorf("CORE_EMPTY: cannot tag empty core")
	}
	if existingTagRe.Match(coreBytes) {
		return nil, fmt.Errorf("SOURCE_ALREADY_TAGGED: production CORE.md must not contain diagnostic markers")
	}

	sourceSHA := sha256Hex(coreBytes)
	raw := string(coreBytes)
	lines := strings.Split(raw, "\n")
	outLines := make([]string, len(lines))
	var units []RuleUnit
	seenAnchors := make(map[string]bool)
	expectedOrdinal := 1

	for i, line := range lines {
		m := numberedLineRe.FindStringSubmatch(line)
		if m == nil {
			outLines[i] = line
			continue
		}
		ord, err := strconv.Atoi(m[1])
		if err != nil || ord != expectedOrdinal {
			return nil, fmt.Errorf("NON_CONSECUTIVE_INVARIANT: line %d expected %d, got %q", i+1, expectedOrdinal, m[1])
		}
		body := m[2]
		anchor := makeAnchor(body)
		if seenAnchors[anchor] {
			return nil, fmt.Errorf("AMBIGUOUS_ANCHOR: duplicate rule anchor %q at ordinal %d", anchor, ord)
		}
		seenAnchors[anchor] = true

		id := fmt.Sprintf("%s-%02d", prefix, ord)
		// Preserve exact original whitespace between "N." and body by splitting on m[2].
		sepIdx := strings.Index(line, body)
		taggedLine := line[:sepIdx] + "[" + id + "] " + body
		outLines[i] = taggedLine
		units = append(units, RuleUnit{
			ID:         id,
			Ordinal:    ord,
			Anchor:     anchor,
			Text:       body,
			TaggedLine: taggedLine,
		})
		expectedOrdinal++
	}
	if len(units) == 0 {
		return nil, fmt.Errorf("NO_INVARIANTS_FOUND: core has no numbered invariants")
	}

	taggedBytes := []byte(strings.Join(outLines, "\n"))
	recovered, err := UntagCore(taggedBytes, prefix)
	if err != nil {
		return nil, fmt.Errorf("REVERSIBILITY_CHECK_FAILED: %w", err)
	}
	if !bytes.Equal(recovered, coreBytes) || sha256Hex(recovered) != sourceSHA {
		return nil, fmt.Errorf("REVERSIBILITY_HASH_MISMATCH: untagged copy does not match source SHA-256 %s", sourceSHA)
	}

	return &TaggedCore{
		Prefix:       prefix,
		SourceSHA256: sourceSHA,
		SourceBytes:  len(coreBytes),
		TaggedSHA256: sha256Hex(taggedBytes),
		TaggedBytes:  taggedBytes,
		Units:        units,
	}, nil
}

// UntagCore deterministically reverses TagCore, restoring the untagged CORE.md bytes.
func UntagCore(taggedBytes []byte, prefix string) ([]byte, error) {
	if prefix == "" {
		prefix = "DW"
	}
	if !prefixRe.MatchString(prefix) {
		return nil, fmt.Errorf("INVALID_PREFIX: %q must match ^[A-Z]{2,6}$", prefix)
	}
	tagPattern := regexp.MustCompile(`^([1-9][0-9]*\.\s+)\[` + regexp.QuoteMeta(prefix) + `-([0-9]{2,3})\] (.*)$`)
	lines := strings.Split(string(taggedBytes), "\n")
	outLines := make([]string, len(lines))
	stripped := 0
	for i, line := range lines {
		if m := tagPattern.FindStringSubmatch(line); m != nil {
			outLines[i] = m[1] + m[3]
			stripped++
		} else {
			outLines[i] = line
		}
	}
	if stripped == 0 {
		return nil, fmt.Errorf("NO_MARKERS_STRIPPED: expected [%s-NN] markers", prefix)
	}
	return []byte(strings.Join(outLines, "\n")), nil
}
