// Package resolver joins eval cases (readable keys) to taxonomy.json (stable
// contract IDs) and produces a fail-closed coverage report.
package resolver

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"unicode/utf8"

	"github.com/relux-works/semantic-cores/internal/cases"
	"github.com/relux-works/semantic-cores/internal/contracts"
)

// MaxTaxonomyDescriptionRunes caps taxonomy descriptions so eval metadata stays
// decoupled from full runtime CORE.md paragraphs.
const MaxTaxonomyDescriptionRunes = 300

// Error is a named, fail-closed resolver failure.
type Error struct {
	Code   string
	Source string
	Detail string
}

func (e *Error) Error() string {
	return fmt.Sprintf("%s: %s: %s", e.Code, e.Source, e.Detail)
}

// TaxonomyEntry is one validated taxonomy.json row.
type TaxonomyEntry struct {
	ID          string `json:"id"`
	Key         string `json:"key"`
	Description string `json:"description"`
}

// CaseReport is one resolved case row in the coverage report.
type CaseReport struct {
	File        string   `json:"file"`
	ID          string   `json:"id"`
	Label       string   `json:"label"`
	Taxonomy    []string `json:"taxonomy"`
	ContractIDs []string `json:"contract_ids"`
}

// ContractReport summarises cases for one contract.
type ContractReport struct {
	ID              string   `json:"id"`
	Key             string   `json:"key"`
	Description     string   `json:"description"`
	CaseIDs         []string `json:"case_ids"`
	CaseCount       int      `json:"case_count"`
	PositiveCaseIDs []string `json:"positive_case_ids"`
	NegativeCaseIDs []string `json:"negative_case_ids"`
	PositiveCount   int      `json:"positive_count"`
	NegativeCount   int      `json:"negative_count"`
}

// CoverageRow summarises positive/negative control representation for one invariant.
type CoverageRow struct {
	ID              string   `json:"id"`
	Key             string   `json:"key"`
	PositiveCaseIDs []string `json:"positive_case_ids"`
	NegativeCaseIDs []string `json:"negative_case_ids"`
	PositiveCount   int      `json:"positive_count"`
	NegativeCount   int      `json:"negative_count"`
	Represented     bool     `json:"represented"`
	Complete        bool     `json:"complete"`
}

// CoverageSummary holds aggregate coverage counts and ratios.
type CoverageSummary struct {
	CoveredContractIDs         []string `json:"covered_contract_ids"`
	UncoveredContractIDs       []string `json:"uncovered_contract_ids"`
	CoveredCount               int      `json:"covered_count"`
	TotalCount                 int      `json:"total_count"`
	Ratio                      string   `json:"ratio"`
	PositiveControlContractIDs []string `json:"positive_control_contract_ids"`
	NegativeControlContractIDs []string `json:"negative_control_contract_ids"`
	PositiveControlCount       int      `json:"positive_control_count"`
	NegativeControlCount       int      `json:"negative_control_count"`
	ControlCoverageRatio       string   `json:"control_coverage_ratio"`
	CompleteCount              int      `json:"complete_count"`
	CompleteRatio              string   `json:"complete_ratio"`
}

// Report is the deterministic JSON coverage report emitted by Resolve.
type Report struct {
	Core                  string           `json:"core"`
	RuntimeInvariantCount int              `json:"runtime_invariant_count"`
	Cases                 []CaseReport     `json:"cases"`
	Contracts             []ContractReport `json:"contracts"`
	CoverageMatrix        []CoverageRow    `json:"coverage_matrix"`
	Coverage              CoverageSummary  `json:"coverage"`
}

var (
	paragraphSplitRe   = regexp.MustCompile(`\n[ \t]*\n`)
	runtimeTitleRe     = regexp.MustCompile(`^#{1,6}\s+\S.*$`)
	runtimeInvariantRe = regexp.MustCompile(`(?m)^[ \t]*(\d+)\.[ \t]+\S`)
)

func extractRawTaxonomy(doc any, path string) ([]any, error) {
	switch val := doc.(type) {
	case []any:
		return val, nil
	case map[string]any:
		var containers []string
		for _, f := range []string{"contracts", "taxonomy"} {
			if _, ok := val[f]; ok {
				containers = append(containers, f)
			}
		}
		if len(containers) > 1 {
			return nil, &Error{
				Code:   "TAXONOMY_AMBIGUOUS",
				Source: path,
				Detail: "taxonomy defines multiple entry containers: " + strings.Join(containers, ", "),
			}
		}
		if len(containers) == 1 {
			entries, ok := val[containers[0]].([]any)
			if !ok {
				return nil, &Error{
					Code:   "TAXONOMY_INVALID",
					Source: path,
					Detail: fmt.Sprintf("taxonomy entry container %q must be an array", containers[0]),
				}
			}
			return entries, nil
		}
	}
	return nil, &Error{
		Code:   "TAXONOMY_INVALID",
		Source: path,
		Detail: "top-level JSON must be an array or an object containing one contracts or taxonomy array",
	}
}

// LoadTaxonomy reads and validates taxonomy.json fail-closed.
func LoadTaxonomy(path string) ([]TaxonomyEntry, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, &Error{Code: "TAXONOMY_MISSING", Source: path, Detail: "file does not exist"}
		}
		return nil, &Error{Code: "TAXONOMY_INVALID", Source: path, Detail: err.Error()}
	}
	if !utf8.Valid(data) {
		return nil, &Error{Code: "TAXONOMY_INVALID", Source: path, Detail: "invalid UTF-8"}
	}
	var doc any
	if err := json.Unmarshal(data, &doc); err != nil {
		return nil, &Error{Code: "TAXONOMY_INVALID", Source: path, Detail: err.Error()}
	}
	rawEntries, err := extractRawTaxonomy(doc, path)
	if err != nil {
		return nil, err
	}
	if len(rawEntries) == 0 {
		return nil, &Error{Code: "TAXONOMY_INVALID", Source: path, Detail: "taxonomy must contain at least one entry"}
	}

	entries := make([]TaxonomyEntry, 0, len(rawEntries))
	seenKeys := make(map[string]int, len(rawEntries))
	seenIDs := make(map[string]int, len(rawEntries))

	for i, raw := range rawEntries {
		src := fmt.Sprintf("%s[%d]", path, i)
		obj, ok := raw.(map[string]any)
		if !ok {
			return nil, &Error{Code: "TAXONOMY_ENTRY_INVALID", Source: src, Detail: "entry must be an object"}
		}
		var missing []string
		for _, f := range []string{"description", "id", "key"} {
			if _, ok := obj[f]; !ok {
				missing = append(missing, f)
			}
		}
		if len(missing) > 0 {
			sort.Strings(missing)
			return nil, &Error{Code: "TAXONOMY_ENTRY_INVALID", Source: src, Detail: "missing field(s): " + strings.Join(missing, ", ")}
		}
		cid, ok := obj["id"].(string)
		if !ok || !contracts.IsContractID(cid) {
			return nil, &Error{Code: "INVALID_CONTRACT_ID", Source: src, Detail: "id does not match the canonical contract-ID pattern"}
		}
		key, ok := obj["key"].(string)
		if !ok || strings.TrimSpace(key) == "" {
			return nil, &Error{Code: "TAXONOMY_ENTRY_INVALID", Source: src, Detail: "key must be a non-empty string"}
		}
		if contracts.IsContractID(key) {
			return nil, &Error{Code: "TAXONOMY_KEY_INVALID", Source: src, Detail: "readable key must not be a contract ID"}
		}
		desc, ok := obj["description"].(string)
		if !ok || strings.TrimSpace(desc) == "" {
			return nil, &Error{Code: "TAXONOMY_ENTRY_INVALID", Source: src, Detail: "description must be a non-empty string"}
		}
		if utf8.RuneCountInString(desc) > MaxTaxonomyDescriptionRunes {
			return nil, &Error{
				Code:   "TAXONOMY_DESCRIPTION_TOO_LONG",
				Source: src,
				Detail: fmt.Sprintf("description is %d runes (max %d); keep taxonomy descriptions concise and decoupled from CORE.md", utf8.RuneCountInString(desc), MaxTaxonomyDescriptionRunes),
			}
		}
		if prev, exists := seenKeys[key]; exists {
			return nil, &Error{Code: "DUPLICATE_TAXONOMY_KEY", Source: src, Detail: fmt.Sprintf("readable key %q already appears at entry %d", key, prev)}
		}
		if prev, exists := seenIDs[cid]; exists {
			return nil, &Error{Code: "DUPLICATE_CONTRACT_ID", Source: src, Detail: fmt.Sprintf("contract ID %q already appears at entry %d", cid, prev)}
		}
		seenKeys[key] = i
		seenIDs[cid] = i
		entries = append(entries, TaxonomyEntry{ID: cid, Key: key, Description: desc})
	}
	return entries, nil
}

// CountRuntimeInvariants parses numbered invariant paragraphs in CORE.md.
func CountRuntimeInvariants(coreDir string) (int, error) {
	corePath := filepath.Join(coreDir, "CORE.md")
	data, err := os.ReadFile(corePath)
	if err != nil {
		if os.IsNotExist(err) {
			return 0, &Error{Code: "CORE_MISSING", Source: corePath, Detail: "CORE.md does not exist"}
		}
		return 0, &Error{Code: "CORE_READ_ERROR", Source: corePath, Detail: err.Error()}
	}
	if !utf8.Valid(data) {
		return 0, &Error{Code: "CORE_READ_ERROR", Source: corePath, Detail: "invalid UTF-8"}
	}
	normalized := strings.ReplaceAll(string(data), "\r\n", "\n")
	rawParts := paragraphSplitRe.Split(strings.TrimSpace(normalized), -1)
	var paragraphs []string
	for _, p := range rawParts {
		if s := strings.TrimSpace(p); s != "" {
			paragraphs = append(paragraphs, s)
		}
	}
	if len(paragraphs) > 0 && runtimeTitleRe.MatchString(paragraphs[0]) {
		paragraphs = paragraphs[1:]
	}
	var numbers []int
	for _, p := range paragraphs {
		matches := runtimeInvariantRe.FindAllStringSubmatchIndex(p, -1)
		if len(matches) == 0 || matches[0][0] != 0 {
			return 0, &Error{Code: "CORE_INVARIANTS_INVALID", Source: corePath, Detail: "every runtime invariant paragraph must start with a numbered marker"}
		}
		if len(matches) != 1 {
			return 0, &Error{Code: "CORE_INVARIANTS_INVALID", Source: corePath, Detail: "every runtime invariant paragraph must contain exactly one numbered marker at its start"}
		}
		n, _ := strconv.Atoi(p[matches[0][2]:matches[0][3]])
		numbers = append(numbers, n)
	}
	if len(numbers) == 0 {
		return 0, &Error{Code: "CORE_INVARIANTS_INVALID", Source: corePath, Detail: "runtime invariants must be numbered consecutively from 1"}
	}
	for i, n := range numbers {
		if n != i+1 {
			return 0, &Error{Code: "CORE_INVARIANTS_INVALID", Source: corePath, Detail: "runtime invariants must be numbered consecutively from 1"}
		}
	}
	return len(numbers), nil
}

// ResolveCoreDir resolves a core name or path.
func ResolveCoreDir(target string) string {
	if _, err := os.Stat(target); err == nil || filepath.IsAbs(target) {
		return target
	}
	return filepath.Join("cores", target)
}

// Resolve joins a core's taxonomy, CORE.md invariant count, and cases fail-closed.
func Resolve(coreDir string) (*Report, error) {
	taxPath := filepath.Join(coreDir, "taxonomy.json")
	taxonomy, err := LoadTaxonomy(taxPath)
	if err != nil {
		return nil, err
	}
	invCount, err := CountRuntimeInvariants(coreDir)
	if err != nil {
		return nil, err
	}
	if len(taxonomy) != invCount {
		return nil, &Error{
			Code:   "INVARIANT_COUNT_MISMATCH",
			Source: taxPath,
			Detail: fmt.Sprintf("taxonomy has %d entries but CORE.md has %d numbered invariants", len(taxonomy), invCount),
		}
	}
	casesDir := filepath.Join(coreDir, "cases")
	caseList, err := cases.ValidateDir(casesDir)
	if err != nil {
		if ve, ok := err.(*cases.ValidationError); ok {
			return nil, &Error{Code: ve.Code, Source: ve.Source, Detail: ve.Detail}
		}
		return nil, err
	}

	keyToEntry := make(map[string]TaxonomyEntry, len(taxonomy))
	allByID := make(map[string][]string, len(taxonomy))
	posByID := make(map[string][]string, len(taxonomy))
	negByID := make(map[string][]string, len(taxonomy))
	for _, e := range taxonomy {
		keyToEntry[e.Key] = e
		allByID[e.ID] = []string{}
		posByID[e.ID] = []string{}
		negByID[e.ID] = []string{}
	}

	resolvedCases := make([]CaseReport, 0, len(caseList))
	for _, c := range caseList {
		cids := make([]string, 0, len(c.TaxonomyKeys))
		for _, k := range c.TaxonomyKeys {
			entry, exists := keyToEntry[k]
			if !exists {
				return nil, &Error{
					Code:   "UNKNOWN_KEY",
					Source: c.Path,
					Detail: fmt.Sprintf("readable taxonomy key %q is not defined in taxonomy.json", k),
				}
			}
			cids = append(cids, entry.ID)
			allByID[entry.ID] = append(allByID[entry.ID], c.ID)
			if c.Label == "positive" {
				posByID[entry.ID] = append(posByID[entry.ID], c.ID)
			} else {
				negByID[entry.ID] = append(negByID[entry.ID], c.ID)
			}
		}
		rel, _ := filepath.Rel(casesDir, c.Path)
		resolvedCases = append(resolvedCases, CaseReport{
			File:        filepath.ToSlash(rel),
			ID:          c.ID,
			Label:       c.Label,
			Taxonomy:    c.TaxonomyKeys,
			ContractIDs: cids,
		})
	}

	contractReports := make([]ContractReport, 0, len(taxonomy))
	matrix := make([]CoverageRow, 0, len(taxonomy))
	covered := []string{}
	uncovered := []string{}
	posCovered := []string{}
	negCovered := []string{}

	for _, e := range taxonomy {
		cids := allByID[e.ID]
		pids := posByID[e.ID]
		nids := negByID[e.ID]
		if len(pids) == 0 || len(nids) == 0 {
			var missing []string
			if len(pids) == 0 {
				missing = append(missing, "positive")
			}
			if len(nids) == 0 {
				missing = append(missing, "negative")
			}
			return nil, &Error{
				Code:   "INCOMPLETE_CONTROL_COVERAGE",
				Source: casesDir,
				Detail: fmt.Sprintf("readable key %q is missing %s control", e.Key, strings.Join(missing, " and ")),
			}
		}
		contractReports = append(contractReports, ContractReport{
			ID:              e.ID,
			Key:             e.Key,
			Description:     e.Description,
			CaseIDs:         cids,
			CaseCount:       len(cids),
			PositiveCaseIDs: pids,
			NegativeCaseIDs: nids,
			PositiveCount:   len(pids),
			NegativeCount:   len(nids),
		})
		matrix = append(matrix, CoverageRow{
			ID:              e.ID,
			Key:             e.Key,
			PositiveCaseIDs: pids,
			NegativeCaseIDs: nids,
			PositiveCount:   len(pids),
			NegativeCount:   len(nids),
			Represented:     len(cids) > 0,
			Complete:        len(pids) > 0 && len(nids) > 0,
		})
		if len(cids) > 0 {
			covered = append(covered, e.ID)
		} else {
			uncovered = append(uncovered, e.ID)
		}
		if len(pids) > 0 {
			posCovered = append(posCovered, e.ID)
		}
		if len(nids) > 0 {
			negCovered = append(negCovered, e.ID)
		}
	}

	return &Report{
		Core:                  filepath.Base(coreDir),
		RuntimeInvariantCount: invCount,
		Cases:                 resolvedCases,
		Contracts:             contractReports,
		CoverageMatrix:        matrix,
		Coverage: CoverageSummary{
			CoveredContractIDs:         covered,
			UncoveredContractIDs:       uncovered,
			CoveredCount:               len(covered),
			TotalCount:                 invCount,
			Ratio:                      fmt.Sprintf("%d/%d", len(covered), invCount),
			PositiveControlContractIDs: posCovered,
			NegativeControlContractIDs: negCovered,
			PositiveControlCount:       len(posCovered),
			NegativeControlCount:       len(negCovered),
			ControlCoverageRatio:       fmt.Sprintf("%d/%d", len(posCovered), invCount),
			CompleteCount:              len(matrix),
			CompleteRatio:              fmt.Sprintf("%d/%d", len(matrix), invCount),
		},
	}, nil
}
