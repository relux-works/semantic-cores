package writereval

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"reflect"
	"strings"
)

// LoadSuite enforces the shared fixture schema before any isolation or execution.
func LoadSuite(path string) (PilotSuite, error) {
	var s PilotSuite
	data, e := os.ReadFile(path)
	if e != nil {
		return s, e
	}
	if e = strictJSON(data, &s, "INVALID_SUITE"); e != nil {
		return s, e
	}
	return s, ValidateSuite(s)
}

// LoadCalibrationPairs accepts only the shared label/article/expected_pass schema.
func LoadCalibrationPairs(path string) (CalibrationPairs, error) {
	var p CalibrationPairs
	data, e := os.ReadFile(path)
	if e != nil {
		return p, e
	}
	if e = strictJSON(data, &p, "INVALID_CALIBRATION"); e != nil {
		return p, e
	}
	return p, validateCalibration(p)
}

// uniqueJSON rejects duplicate object keys, which otherwise silently overwrite ballots.
func uniqueJSON(d *json.Decoder) error {
	t, e := d.Token()
	if e != nil {
		return e
	}
	delim, ok := t.(json.Delim)
	if !ok {
		return nil
	}
	switch delim {
	case '{':
		seen := map[string]bool{}
		for d.More() {
			k, e := d.Token()
			if e != nil {
				return e
			}
			s := k.(string)
			if seen[s] {
				return fmt.Errorf("duplicate key %s", s)
			}
			seen[s] = true
			if e = uniqueJSON(d); e != nil {
				return e
			}
		}
	case '[':
		for d.More() {
			if e = uniqueJSON(d); e != nil {
				return e
			}
		}
	default:
		return fmt.Errorf("unexpected delimiter")
	}
	_, e = d.Token()
	return e
}
func required(v any, typ reflect.Type) error {
	if typ.Kind() == reflect.Pointer {
		if v == nil {
			return nil
		}
		return required(v, typ.Elem())
	}
	if v == nil {
		return fmt.Errorf("null %s", typ)
	}
	switch typ.Kind() {
	case reflect.Struct:
		m, ok := v.(map[string]any)
		if !ok {
			return fmt.Errorf("expected object")
		}
		for i := 0; i < typ.NumField(); i++ {
			f := typ.Field(i)
			parts := strings.Split(f.Tag.Get("json"), ",")
			if len(parts) > 1 && parts[1] == "omitempty" {
				continue
			}
			x, ok := m[parts[0]]
			if !ok {
				return fmt.Errorf("missing %s", parts[0])
			}
			if e := required(x, f.Type); e != nil {
				return e
			}
		}
	case reflect.Slice:
		a, ok := v.([]any)
		if !ok {
			return fmt.Errorf("expected array")
		}
		for _, x := range a {
			if e := required(x, typ.Elem()); e != nil {
				return e
			}
		}
	}
	return nil
}
func strictJSON(data []byte, dst any, code string) error {
	bad := func(e error) error { return fmt.Errorf("%s: %w", code, e) }
	d := json.NewDecoder(bytes.NewReader(data))
	if e := uniqueJSON(d); e != nil {
		return bad(e)
	}
	if _, e := d.Token(); e != io.EOF {
		return bad(fmt.Errorf("trailing data"))
	}
	var v any
	if e := json.Unmarshal(data, &v); e != nil {
		return bad(e)
	}
	if e := required(v, reflect.TypeOf(dst).Elem()); e != nil {
		return bad(e)
	}
	d = json.NewDecoder(bytes.NewReader(data))
	d.DisallowUnknownFields()
	if e := d.Decode(dst); e != nil {
		return bad(e)
	}
	return nil
}
func oneOf(s string, choices ...string) bool {
	for _, c := range choices {
		if s == c {
			return true
		}
	}
	return false
}
func nonempty(s string) bool { return strings.TrimSpace(s) != "" }
func stripOuterFence(data []byte) []byte {
	s := strings.TrimSpace(string(data))
	if !strings.HasPrefix(s, "```") {
		return data
	}
	nl := strings.IndexByte(s, '\n')
	if nl < 0 {
		return data
	}
	rest := s[nl+1:]
	if !strings.HasSuffix(rest, "```") {
		return data
	}
	return []byte(strings.TrimSpace(rest[:len(rest)-3]))
}
func ParseColdLead(data []byte) (ColdLeadResult, error) {
	data = stripOuterFence(data)
	var r ColdLeadResult
	if e := strictJSON(data, &r, "INVALID_COLD_SCHEMA"); e != nil {
		return r, e
	}
	return r, ValidateColdLead(r)
}
func ValidateColdLead(r ColdLeadResult) error {
	if r.Title.InsiderTerms == nil {
		return fmt.Errorf("INVALID_COLD_SCHEMA: missing insider_terms array")
	}
	if (r.Title.Clear && (len(r.Title.InsiderTerms) > 0 || r.Title.Clickbait)) || (r.Lead.Clear && (!nonempty(r.Lead.What) || !nonempty(r.Lead.WhyMatters))) {
		return fmt.Errorf("INVALID_COLD_SCHEMA: inconsistent title/lead")
	}
	return nil
}
func hasLeadKey(v any) bool {
	switch x := v.(type) {
	case map[string]any:
		for k, v := range x {
			if k == "title" || k == "lead" || hasLeadKey(v) {
				return true
			}
		}
	case []any:
		for _, v := range x {
			if hasLeadKey(v) {
				return true
			}
		}
	}
	return false
}
func ParseColdBody(data []byte, k int) (ColdBodyResult, error) {
	data = stripOuterFence(data)
	var r ColdBodyResult
	var raw any
	if json.Unmarshal(data, &raw) == nil && hasLeadKey(raw) {
		return r, fmt.Errorf("SCHEMA_LEAK_1B: forbidden title/lead key")
	}
	if e := strictJSON(data, &r, "INVALID_COLD_SCHEMA"); e != nil {
		return r, e
	}
	return r, ValidateColdBody(r, k)
}
func ValidateColdBody(r ColdBodyResult, k int) error {
	bad := func(s string) error { return fmt.Errorf("INVALID_COLD_SCHEMA: %s", s) }
	if k < 0 || r.Unexplained == nil || r.Voice.Defects == nil {
		return bad("missing arrays or invalid block count")
	}
	for _, u := range r.Unexplained {
		if u.Paragraph < 0 || u.Paragraph > k || !nonempty(u.Term) || !nonempty(u.Reason) {
			return bad("invalid unexplained term/index/reason")
		}
	}
	if p := r.DropOff.Paragraph; p != nil && (*p < 1 || *p > k || !nonempty(r.DropOff.Reason)) {
		return bad("invalid drop-off")
	}
	seen := map[string]bool{}
	for _, d := range r.Voice.Defects {
		if !oneOf(d, "audit_memo_stiffness", "ai_slop", "clickbait", "translationese") || seen[d] {
			return bad("unknown/duplicate voice defect")
		}
		seen[d] = true
	}
	if len(r.Voice.Defects) > 0 && !nonempty(r.Voice.Evidence) {
		return bad("missing voice evidence")
	}
	if !oneOf(r.Genre.Inferred, "research", "narrative", "essay", "guide", "other", "unclear") || r.Genre.Fit < 1 || r.Genre.Fit > 5 || (r.Genre.Inferred == "unclear" && r.Genre.Fit > 2) || !nonempty(r.Genre.Reason) {
		return bad("invalid genre")
	}
	if !oneOf(r.PacingFatigue.Pacing, "pass", "fail") || !oneOf(r.PacingFatigue.Hedging, "pass", "fail") {
		return bad("unknown fatigue enum")
	}
	if (r.PacingFatigue.Pacing == "fail" || r.PacingFatigue.Hedging == "fail") && !nonempty(r.PacingFatigue.Evidence) {
		return bad("missing fatigue evidence")
	}
	return nil
}
func Stage1Subchecks(l ColdLeadResult, b ColdBodyResult) map[string]bool {
	clear := true
	for _, u := range b.Unexplained {
		if u.Blocking {
			clear = false
		}
	}
	return map[string]bool{"title": l.Title.Clear, "lead": l.Lead.Clear, "unexplained": clear, "drop_off": b.DropOff.Paragraph == nil, "voice": len(b.Voice.Defects) == 0, "pacing": b.PacingFatigue.Pacing == "pass", "hedging": b.PacingFatigue.Hedging == "pass", "genre": b.Genre.Fit >= 4}
}
func Stage1Pass(l ColdLeadResult, b ColdBodyResult) bool {
	for _, pass := range Stage1Subchecks(l, b) {
		if !pass {
			return false
		}
	}
	return true
}
func MergeCold(l ColdLeadResult, b ColdBodyResult) ColdReadMerged {
	return ColdReadMerged{Call1a: l, Call1b: b, Passed: Stage1Pass(l, b)}
}

var FactDefectTypes = []string{"invented_fact", "invented_number", "altered_value_or_entity", "invented_cause_or_motive", "invented_caveat_or_scope", "dropped_condition_or_negation", "material_omission", "broken_math_or_comparison", "distorted_provenance"}

func normalize(s string) string { return strings.Join(strings.Fields(s), " ") }
func ParseFactCheck(data []byte, article, brief string) (FactCheckResult, error) {
	data = stripOuterFence(data)
	var r FactCheckResult
	if e := strictJSON(data, &r, "INVALID_FACT_SCHEMA"); e != nil {
		return r, e
	}
	return r, ValidateFactCheck(r, article, brief)
}
func ValidateFactCheck(r FactCheckResult, article, brief string) error {
	if r.Defects == nil {
		return fmt.Errorf("INVALID_FACT_SCHEMA: missing defects array")
	}
	if r.FactsPreserved != (len(r.Defects) == 0) {
		return fmt.Errorf("INVALID_FACT_SCHEMA: facts_preserved mismatch")
	}
	for _, d := range r.Defects {
		if !oneOf(d.Type, FactDefectTypes...) || !nonempty(d.Explanation) || (!nonempty(d.ArticleExcerpt) && d.Type != "material_omission") {
			return fmt.Errorf("INVALID_FACT_SCHEMA: invalid defect")
		}
		for _, p := range [][2]string{{d.ArticleExcerpt, article}, {d.BriefEvidence, brief}} {
			if nonempty(p[0]) && !strings.Contains(normalize(p[1]), normalize(p[0])) {
				return fmt.Errorf("QUOTE_NOT_FOUND: %q", p[0])
			}
		}
	}
	return nil
}

func ValidateSuite(s PilotSuite) error {
	if !nonempty(s.Name) || len(s.Tasks) == 0 {
		return fmt.Errorf("INVALID_SUITE: empty suite")
	}
	seen := map[string]bool{}
	for _, t := range s.Tasks {
		if !nonempty(t.ID) || seen[t.ID] || !oneOf(t.Language, "en", "ru") || !oneOf(t.Genre, "research", "narrative", "essay", "guide", "other") || !nonempty(t.Brief) || !nonempty(t.Audience) || len(t.MustCarryFacts) == 0 {
			return fmt.Errorf("INVALID_SUITE: task %q", t.ID)
		}
		seen[t.ID] = true
		for _, f := range t.MustCarryFacts {
			if !nonempty(f) {
				return fmt.Errorf("INVALID_SUITE: empty fact")
			}
		}
	}
	return nil
}
