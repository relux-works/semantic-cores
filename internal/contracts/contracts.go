// Package contracts defines the shared contract-ID vocabulary used across
// eval-plane tools and runtime-plane gates so they cannot drift apart.
package contracts

import "regexp"

// Pattern matches canonical eval-plane contract IDs: an uppercase,
// hyphen-separated namespace with at least one named segment before a numeric
// suffix (for example, "DEV-WRITER-01" or "CAV-SEM-02"). Single-prefix domain
// identifiers like "T-209" do not match and remain usable in case prompts.
const Pattern = `\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-[0-9]+\b`

var (
	contractIDRe     = regexp.MustCompile(Pattern)
	contractIDFullRe = regexp.MustCompile(`^` + Pattern + `$`)
)

// FindIDs returns all canonical contract IDs in s in source order.
func FindIDs(s string) []string {
	return contractIDRe.FindAllString(s, -1)
}

// FindAllIndex returns start/end byte indices for all contract IDs in s.
func FindAllIndex(s string) [][]int {
	return contractIDRe.FindAllStringIndex(s, -1)
}

// IsContractID reports whether s is exactly one canonical contract ID.
func IsContractID(s string) bool {
	return contractIDFullRe.MatchString(s)
}
