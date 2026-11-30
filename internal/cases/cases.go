// Package cases validates labelled eval case documents and contrastive samples.
package cases

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"

	"github.com/relux-works/semantic-cores/internal/contracts"
)

// ValidationError is a named, fail-closed case validation failure.
type ValidationError struct {
	Code   string
	Source string
	Detail string
}

func (e *ValidationError) Error() string {
	return fmt.Sprintf("%s: %s: %s", e.Code, e.Source, e.Detail)
}

// SampleSide holds one side of a contrastive sample pair.
type SampleSide struct {
	Text     string
	Symptoms []string
}

// Sample is a contrastive pair contrasting a violating text with its rewrite.
type Sample struct {
	ID         string
	Language   string
	HeldOut    bool
	Violating  SampleSide
	Satisfying SampleSide
}

// Case is a validated eval case document.
type Case struct {
	Path         string
	ID           string
	Label        string
	TaxonomyKeys []string
	Samples      []Sample
	Document     map[string]any
}

var (
	requiredCaseFields   = []string{"id", "label", "prompt", "taxonomy"}
	requiredSampleFields = []string{"held_out", "id", "language", "satisfying", "violating"}
	contractIDFieldRe    = regexp.MustCompile(`(?i)^contract[_ -]?ids?$`)
)

func validateNoContractIDs(v any, source, location string) error {
	switch val := v.(type) {
	case map[string]any:
		keys := make([]string, 0, len(val))
		for k := range val {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		for _, k := range keys {
			if contractIDFieldRe.MatchString(k) {
				return &ValidationError{
					Code:   "CONTRACT_ID_IN_CASE",
					Source: source,
					Detail: fmt.Sprintf("reserved contract-ID field %q is not allowed", k),
				}
			}
			if err := validateNoContractIDs(val[k], source, location+"."+k); err != nil {
				return err
			}
		}
	case []any:
		for i, item := range val {
			if err := validateNoContractIDs(item, source, fmt.Sprintf("%s[%d]", location, i)); err != nil {
				return err
			}
		}
	case string:
		if ids := contracts.FindIDs(val); len(ids) > 0 {
			return &ValidationError{
				Code:   "CONTRACT_ID_IN_CASE",
				Source: source,
				Detail: fmt.Sprintf("%s found at %s; cases use readable taxonomy keys only", ids[0], location),
			}
		}
	}
	return nil
}

func nonEmptyString(v any, code, source, detail string) (string, error) {
	s, ok := v.(string)
	if !ok || strings.TrimSpace(s) == "" {
		return "", &ValidationError{Code: code, Source: source, Detail: detail}
	}
	return s, nil
}

func validateSampleSide(v any, source, location string, requireSymptoms bool) (SampleSide, error) {
	obj, ok := v.(map[string]any)
	if !ok {
		return SampleSide{}, &ValidationError{Code: "MALFORMED_SAMPLE", Source: source, Detail: location + " must be an object"}
	}
	text, err := nonEmptyString(obj["text"], "MALFORMED_SAMPLE", source, location+".text must be a non-empty string")
	if err != nil {
		return SampleSide{}, err
	}
	rawSymptoms, hasSymptoms := obj["symptoms"]
	if !hasSymptoms || rawSymptoms == nil {
		if requireSymptoms {
			return SampleSide{}, &ValidationError{
				Code:   "MALFORMED_SAMPLE",
				Source: source,
				Detail: location + ".symptoms must list the symptoms this text carries",
			}
		}
		return SampleSide{Text: text}, nil
	}
	if !requireSymptoms {
		return SampleSide{}, &ValidationError{
			Code:   "MALFORMED_SAMPLE",
			Source: source,
			Detail: location + ".symptoms is not allowed on a satisfying text",
		}
	}
	arr, ok := rawSymptoms.([]any)
	if !ok || len(arr) == 0 {
		return SampleSide{}, &ValidationError{
			Code:   "MALFORMED_SAMPLE",
			Source: source,
			Detail: location + ".symptoms must be a non-empty list of readable symptom names",
		}
	}
	seen := make(map[string]bool, len(arr))
	symptoms := make([]string, 0, len(arr))
	for i, item := range arr {
		sym, err := nonEmptyString(item, "MALFORMED_SAMPLE", source, fmt.Sprintf("%s.symptoms[%d] must be a non-empty readable name", location, i))
		if err != nil {
			return SampleSide{}, err
		}
		if seen[sym] {
			return SampleSide{}, &ValidationError{
				Code:   "MALFORMED_SAMPLE",
				Source: source,
				Detail: fmt.Sprintf("%s.symptoms duplicates %q", location, sym),
			}
		}
		seen[sym] = true
		symptoms = append(symptoms, sym)
	}
	return SampleSide{Text: text, Symptoms: symptoms}, nil
}

func validateSamples(v any, source string) ([]Sample, error) {
	arr, ok := v.([]any)
	if !ok || len(arr) == 0 {
		return nil, &ValidationError{
			Code:   "MALFORMED_SAMPLE",
			Source: source,
			Detail: "$.samples must be a non-empty list of contrastive pairs",
		}
	}
	seen := make(map[string]bool, len(arr))
	out := make([]Sample, 0, len(arr))
	for i, item := range arr {
		loc := fmt.Sprintf("$.samples[%d]", i)
		entry, ok := item.(map[string]any)
		if !ok {
			return nil, &ValidationError{Code: "MALFORMED_SAMPLE", Source: source, Detail: loc + " must be an object"}
		}
		var missing []string
		for _, f := range requiredSampleFields {
			if _, exists := entry[f]; !exists {
				missing = append(missing, f)
			}
		}
		if len(missing) > 0 {
			return nil, &ValidationError{
				Code:   "MALFORMED_SAMPLE",
				Source: source,
				Detail: fmt.Sprintf("%s is missing required field(s): %s", loc, strings.Join(missing, ", ")),
			}
		}
		id, err := nonEmptyString(entry["id"], "MALFORMED_SAMPLE", source, loc+".id must be a non-empty string")
		if err != nil {
			return nil, err
		}
		if seen[id] {
			return nil, &ValidationError{
				Code:   "DUPLICATE_SAMPLE_ID",
				Source: source,
				Detail: fmt.Sprintf("sample id %q already appears in this case", id),
			}
		}
		seen[id] = true
		lang, err := nonEmptyString(entry["language"], "MALFORMED_SAMPLE", source, loc+".language must be a non-empty string")
		if err != nil {
			return nil, err
		}
		heldOut, ok := entry["held_out"].(bool)
		if !ok {
			return nil, &ValidationError{Code: "MALFORMED_SAMPLE", Source: source, Detail: loc + ".held_out must be true or false"}
		}
		viol, err := validateSampleSide(entry["violating"], source, loc+".violating", true)
		if err != nil {
			return nil, err
		}
		sat, err := validateSampleSide(entry["satisfying"], source, loc+".satisfying", false)
		if err != nil {
			return nil, err
		}
		out = append(out, Sample{ID: id, Language: lang, HeldOut: heldOut, Violating: viol, Satisfying: sat})
	}
	return out, nil
}

// ValidateDocument validates a decoded JSON case object.
func ValidateDocument(raw any, source string) (Case, error) {
	doc, ok := raw.(map[string]any)
	if !ok {
		return Case{}, &ValidationError{Code: "MALFORMED_CASE", Source: source, Detail: "top-level JSON value must be an object"}
	}
	var missing []string
	for _, f := range requiredCaseFields {
		if _, exists := doc[f]; !exists {
			missing = append(missing, f)
		}
	}
	if len(missing) > 0 {
		return Case{}, &ValidationError{
			Code:   "MALFORMED_CASE",
			Source: source,
			Detail: fmt.Sprintf("missing required field(s): %s", strings.Join(missing, ", ")),
		}
	}
	id, err := nonEmptyString(doc["id"], "MALFORMED_CASE", source, "id must be a non-empty string")
	if err != nil {
		return Case{}, err
	}
	label, ok := doc["label"].(string)
	if !ok || (label != "positive" && label != "negative") {
		return Case{}, &ValidationError{
			Code:   "INVALID_CASE_LABEL",
			Source: source,
			Detail: "label must be one of: negative, positive",
		}
	}
	rawTax, ok := doc["taxonomy"].([]any)
	if !ok || len(rawTax) == 0 {
		return Case{}, &ValidationError{
			Code:   "MALFORMED_CASE",
			Source: source,
			Detail: "taxonomy must be a non-empty list of readable keys",
		}
	}
	seenKeys := make(map[string]bool, len(rawTax))
	taxKeys := make([]string, 0, len(rawTax))
	for i, item := range rawTax {
		k, err := nonEmptyString(item, "MALFORMED_CASE", source, fmt.Sprintf("taxonomy[%d] must be a non-empty readable key", i))
		if err != nil {
			return Case{}, err
		}
		if seenKeys[k] {
			return Case{}, &ValidationError{
				Code:   "MALFORMED_CASE",
				Source: source,
				Detail: fmt.Sprintf("duplicate taxonomy key %q", k),
			}
		}
		seenKeys[k] = true
		taxKeys = append(taxKeys, k)
	}
	if _, err := nonEmptyString(doc["prompt"], "MALFORMED_CASE", source, "prompt must be a non-empty string"); err != nil {
		return Case{}, err
	}
	var samples []Sample
	if rawSamples, exists := doc["samples"]; exists {
		samples, err = validateSamples(rawSamples, source)
		if err != nil {
			return Case{}, err
		}
	}
	if err := validateNoContractIDs(doc, source, "$"); err != nil {
		return Case{}, err
	}
	return Case{
		Path:         source,
		ID:           id,
		Label:        label,
		TaxonomyKeys: taxKeys,
		Samples:      samples,
		Document:     doc,
	}, nil
}

// LoadFile reads and validates one UTF-8 JSON case file.
func LoadFile(path string) (Case, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return Case{}, &ValidationError{Code: "MALFORMED_CASE", Source: path, Detail: err.Error()}
	}
	var raw any
	if err := json.Unmarshal(data, &raw); err != nil {
		return Case{}, &ValidationError{Code: "MALFORMED_CASE", Source: path, Detail: err.Error()}
	}
	return ValidateDocument(raw, path)
}

// ValidateDir validates all JSON case files under casesDir in deterministic order.
func ValidateDir(casesDir string) ([]Case, error) {
	info, err := os.Stat(casesDir)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, &ValidationError{Code: "CASES_MISSING", Source: casesDir, Detail: "cases directory does not exist"}
		}
		return nil, &ValidationError{Code: "CASES_INVALID", Source: casesDir, Detail: err.Error()}
	}
	if !info.IsDir() {
		return nil, &ValidationError{Code: "CASES_INVALID", Source: casesDir, Detail: "cases path is not a directory"}
	}

	var paths []string
	err = filepath.WalkDir(casesDir, func(p string, d fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if !d.IsDir() && strings.HasSuffix(d.Name(), ".json") {
			paths = append(paths, p)
		}
		return nil
	})
	if err != nil {
		return nil, &ValidationError{Code: "CASES_INVALID", Source: casesDir, Detail: err.Error()}
	}
	sort.Slice(paths, func(i, j int) bool {
		ri, _ := filepath.Rel(casesDir, paths[i])
		rj, _ := filepath.Rel(casesDir, paths[j])
		return filepath.ToSlash(ri) < filepath.ToSlash(rj)
	})

	out := make([]Case, 0, len(paths))
	seenIDs := make(map[string]string, len(paths))
	for _, p := range paths {
		c, err := LoadFile(p)
		if err != nil {
			return nil, err
		}
		if prev, exists := seenIDs[c.ID]; exists {
			return nil, &ValidationError{
				Code:   "DUPLICATE_CASE_ID",
				Source: p,
				Detail: fmt.Sprintf("case id %q already appears in %s", c.ID, prev),
			}
		}
		seenIDs[c.ID] = p
		out = append(out, c)
	}
	return out, nil
}
