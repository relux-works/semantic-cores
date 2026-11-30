package markers

import (
	"encoding/json"
	"fmt"
	"strings"
)

// ArmKind identifies the three matched diagnostic arms.
type ArmKind string

const (
	// ArmCleanProd uses untagged production CORE.md with standard Markdown output.
	ArmCleanProd ArmKind = "clean-prod"
	// ArmCleanSeg uses untagged CORE.md inside the exact segmented JSON envelope (links must stay empty).
	ArmCleanSeg ArmKind = "clean-seg"
	// ArmTaggedSeg uses disposable [DW-01..DW-12] eval CORE.md inside the segmented JSON envelope.
	ArmTaggedSeg ArmKind = "tagged-seg"
)

// SegmentLink attaches one inspectable instruction citation to a returned text segment.
type SegmentLink struct {
	ID          string `json:"id"`
	SourceQuote string `json:"source_quote"`
}

// Segment is one contiguous returned article block with structurally attached links.
type Segment struct {
	Text  string        `json:"text"`
	Links []SegmentLink `json:"links"`
}

// SegmentedResponse is the v2 response envelope: the article equals the concatenation
// of returned segments, eliminating detached quote drift.
type SegmentedResponse struct {
	Segments []Segment `json:"segments"`
}

// StructuralViolation records a deterministic Layer 1 failure.
type StructuralViolation struct {
	Code         string `json:"code"`
	SegmentIndex int    `json:"segment_index"`
	MarkerID     string `json:"marker_id,omitempty"`
	Detail       string `json:"detail"`
}

// VerifyReport summarizes Layer 1 deterministic structural verification.
type VerifyReport struct {
	Arm                ArmKind               `json:"arm"`
	Passed             bool                  `json:"passed"`
	ReconstructedText  string                `json:"-"`
	SegmentCount       int                   `json:"segment_count"`
	EmittedLinks       int                   `json:"emitted_links"`
	ValidLinks         int                   `json:"valid_links"`
	EmptyLinkSegments  int                   `json:"empty_link_segments"`
	PhantomIDCount     int                   `json:"phantom_id_count"`
	QuoteMismatchCount int                   `json:"quote_mismatch_count"`
	CrossArmCount      int                   `json:"cross_arm_count"`
	RuleCounts         map[string]int        `json:"rule_counts"`
	Violations         []StructuralViolation `json:"violations,omitempty"`
}

// StripJSONFences strips optional outer markdown ```json ... ``` fences.
func StripJSONFences(raw string) string {
	cleaned := strings.TrimSpace(raw)
	if strings.HasPrefix(cleaned, "```") {
		lines := strings.Split(cleaned, "\n")
		if len(lines) >= 3 && strings.HasPrefix(strings.TrimSpace(lines[len(lines)-1]), "```") {
			cleaned = strings.TrimSpace(strings.Join(lines[1:len(lines)-1], "\n"))
		}
	}
	return cleaned
}

// ParseSegmentedJSON parses a segmented JSON envelope from raw model output.
func ParseSegmentedJSON(raw string) (SegmentedResponse, error) {
	cleaned := StripJSONFences(raw)
	var resp SegmentedResponse
	if err := json.Unmarshal([]byte(cleaned), &resp); err != nil {
		return SegmentedResponse{}, fmt.Errorf("ENVELOPE_INVALID: %w", err)
	}
	return resp, nil
}

// VerifyResponse validates a segmented response against arm-specific marker contracts
// and reconstructs the final article text by concatenating segment bodies.
func VerifyResponse(arm ArmKind, raw string, tagged *TaggedCore) VerifyReport {
	rep := VerifyReport{
		Arm:        arm,
		RuleCounts: make(map[string]int),
	}
	if tagged != nil {
		for _, u := range tagged.Units {
			rep.RuleCounts[u.ID] = 0
		}
	}

	if arm == ArmCleanProd {
		txt := strings.TrimSpace(raw)
		rep.ReconstructedText = txt
		if txt == "" {
			rep.Violations = append(rep.Violations, StructuralViolation{
				Code:         "EMPTY_OUTPUT",
				SegmentIndex: -1,
				Detail:       "clean-prod output is empty",
			})
			return rep
		}
		// Ensure production clean output did not spontaneously leak marker IDs.
		if existingTagRe.MatchString(txt) {
			rep.CrossArmCount++
			rep.Violations = append(rep.Violations, StructuralViolation{
				Code:         "CROSS_ARM_LINK",
				SegmentIndex: 0,
				Detail:       "clean-prod text contains diagnostic marker syntax",
			})
			return rep
		}
		rep.SegmentCount = 1
		rep.Passed = true
		return rep
	}

	resp, err := ParseSegmentedJSON(raw)
	if err != nil {
		rep.Violations = append(rep.Violations, StructuralViolation{
			Code:         "ENVELOPE_INVALID",
			SegmentIndex: -1,
			Detail:       err.Error(),
		})
		return rep
	}
	if len(resp.Segments) == 0 {
		rep.Violations = append(rep.Violations, StructuralViolation{
			Code:         "EMPTY_SEGMENTS",
			SegmentIndex: -1,
			Detail:       "segmented response contains zero segments",
		})
		return rep
	}

	parts := make([]string, 0, len(resp.Segments))
	for idx, seg := range resp.Segments {
		text := strings.TrimSpace(seg.Text)
		if text == "" {
			rep.Violations = append(rep.Violations, StructuralViolation{
				Code:         "EMPTY_SEGMENT_TEXT",
				SegmentIndex: idx,
				Detail:       "segment text is empty",
			})
		} else {
			parts = append(parts, text)
		}
		if existingTagRe.MatchString(text) {
			rep.CrossArmCount++
			rep.Violations = append(rep.Violations, StructuralViolation{
				Code:         "MARKER_LEAK_IN_PROSE",
				SegmentIndex: idx,
				Detail:       "returned article segment text must not contain diagnostic marker IDs",
			})
		}
		if len(seg.Links) == 0 {
			rep.EmptyLinkSegments++
			continue
		}

		seenIDs := make(map[string]bool)
		for _, lk := range seg.Links {
			rep.EmittedLinks++
			id := strings.TrimSpace(lk.ID)
			quote := strings.TrimSpace(lk.SourceQuote)

			if arm == ArmCleanSeg {
				rep.CrossArmCount++
				rep.Violations = append(rep.Violations, StructuralViolation{
					Code:         "CROSS_ARM_LINK",
					SegmentIndex: idx,
					MarkerID:     id,
					Detail:       "clean-seg arm must not emit instruction links",
				})
				continue
			}

			if seenIDs[id] {
				rep.Violations = append(rep.Violations, StructuralViolation{
					Code:         "DUPLICATE_SEGMENT_LINK",
					SegmentIndex: idx,
					MarkerID:     id,
					Detail:       fmt.Sprintf("duplicate link %q in segment %d", id, idx),
				})
				continue
			}
			seenIDs[id] = true

			if tagged == nil {
				rep.PhantomIDCount++
				rep.Violations = append(rep.Violations, StructuralViolation{
					Code:         "PHANTOM_MARKER_ID",
					SegmentIndex: idx,
					MarkerID:     id,
					Detail:       "no tagged core reference provided",
				})
				continue
			}
			unit, ok := tagged.UnitByID(id)
			if !ok {
				rep.PhantomIDCount++
				rep.Violations = append(rep.Violations, StructuralViolation{
					Code:         "PHANTOM_MARKER_ID",
					SegmentIndex: idx,
					MarkerID:     id,
					Detail:       fmt.Sprintf("unknown marker ID %q (outside %s-01..%s-%02d)", id, tagged.Prefix, tagged.Prefix, len(tagged.Units)),
				})
				continue
			}
			if quote == "" {
				rep.QuoteMismatchCount++
				rep.Violations = append(rep.Violations, StructuralViolation{
					Code:         "EMPTY_SOURCE_QUOTE",
					SegmentIndex: idx,
					MarkerID:     id,
					Detail:       fmt.Sprintf("empty source_quote for %s", id),
				})
				continue
			}
			if !strings.Contains(unit.Text, quote) {
				rep.QuoteMismatchCount++
				rep.Violations = append(rep.Violations, StructuralViolation{
					Code:         "SOURCE_QUOTE_MISMATCH",
					SegmentIndex: idx,
					MarkerID:     id,
					Detail:       fmt.Sprintf("source_quote %q is not an exact substring of %s", quote, id),
				})
				continue
			}

			rep.ValidLinks++
			rep.RuleCounts[id]++
		}
	}

	rep.SegmentCount = len(resp.Segments)
	rep.ReconstructedText = strings.Join(parts, "\n\n")
	rep.Passed = len(rep.Violations) == 0 && strings.TrimSpace(rep.ReconstructedText) != ""
	return rep
}
