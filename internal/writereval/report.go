package writereval

import (
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/relux-works/semantic-cores/internal/eval"
)

type HumanSubgroup struct {
	Wins         int  `json:"wins"`
	Losses       int  `json:"losses"`
	Investigated bool `json:"investigated"`
}
type HumanGate struct {
	UnexposedReaders bool                     `json:"unexposed_readers"`
	ColdBeforeBrief  bool                     `json:"cold_before_brief"`
	Raters           int                      `json:"raters"`
	RegisteredPairs  int                      `json:"registered_pairs"`
	DecisivePairs    int                      `json:"decisive_pairs"`
	Wins             int                      `json:"wins"`
	Models           int                      `json:"models"`
	Languages        []string                 `json:"languages"`
	Genres           []string                 `json:"genres"`
	Subgroups        map[string]HumanSubgroup `json:"subgroups"`
}
type PromotionInput struct {
	CalibrationPassed         bool                          `json:"calibration_passed"`
	CompleteValid             bool                          `json:"complete_valid"`
	InfraFailures             int                           `json:"infra_failures"`
	GenreComplianceResolved   bool                          `json:"genre_compliance_resolved"`
	Stage1                    map[string]float64            `json:"stage1"`
	Stage2                    map[string]float64            `json:"stage2"`
	Subchecks                 map[string]map[string]float64 `json:"subchecks"`
	PerModelFacts             map[string]map[string]float64 `json:"per_model_facts"`
	ModelDispositionComplete  bool                          `json:"model_disposition_complete"`
	NewAdjudicatedRegressions int                           `json:"new_adjudicated_regressions"`
	Human                     HumanGate                     `json:"human"`
}
type PromotionDecision struct {
	Promote bool     `json:"promote"`
	Reasons []string `json:"reasons"`
}

// PromotionEvidence records the human judgments automation cannot infer. It is
// optionally read from promotion-evidence.json; automated rates always come
// from the registered run and original judge ballots.
type PromotionEvidence struct {
	Human                     HumanGate `json:"human"`
	Adjudicator               string    `json:"adjudicator"`
	Rationale                 string    `json:"rationale"`
	NewAdjudicatedRegressions int       `json:"new_adjudicated_regressions"`
	ModelDispositionComplete  bool      `json:"model_disposition_complete"`
	GenreComplianceResolved   bool      `json:"genre_compliance_resolved"`
}

func validRates(r map[string]float64) bool {
	for _, arm := range []string{"bare", "developer-writer", "writer"} {
		v, ok := r[arm]
		if !ok || math.IsNaN(v) || math.IsInf(v, 0) || v < 0 || v > 1 {
			return false
		}
	}
	return true
}

// EvaluatePromotion is conjunctive and fails closed on missing evidence.
func EvaluatePromotion(p PromotionInput) PromotionDecision {
	d := PromotionDecision{Reasons: []string{}}
	fail := func(s string) { d.Reasons = append(d.Reasons, s) }
	if !p.CalibrationPassed {
		fail("calibration is not 100%")
	}
	if !p.CompleteValid || p.InfraFailures != 0 {
		fail("incomplete execution or unresolved infrastructure failure")
	}
	if !p.GenreComplianceResolved {
		fail("explicit genre compliance unresolved")
	}
	if !validRates(p.Stage1) || p.Stage1["writer"] <= p.Stage1["bare"] || p.Stage1["writer"] <= p.Stage1["developer-writer"] {
		fail("Stage 1 must beat both comparison arms")
	}
	for _, key := range []string{"title", "lead", "unexplained", "drop_off", "voice", "pacing", "hedging", "genre"} {
		r := p.Subchecks[key]
		if !validRates(r) || r["writer"] < r["bare"] || r["writer"] < r["developer-writer"] {
			fail("Stage 1 subcheck regression or missing evidence: " + key)
		}
	}
	if !validRates(p.Stage2) || p.Stage2["writer"] < p.Stage2["bare"] || p.Stage2["writer"] < p.Stage2["developer-writer"] || p.NewAdjudicatedRegressions != 0 {
		fail("absolute Stage 2 fidelity or adjudicated regression")
	}
	if !p.ModelDispositionComplete || len(p.PerModelFacts) < 2 {
		fail("per-model disposition incomplete")
	}
	for model, r := range p.PerModelFacts {
		if !validRates(r) || r["writer"] < r["bare"] || r["writer"] < r["developer-writer"] {
			fail("per-model factual regression: " + model)
		}
	}
	h := p.Human
	humanOK := h.UnexposedReaders && h.ColdBeforeBrief && h.Models >= 2 && h.DecisivePairs >= h.RegisteredPairs && h.Wins <= h.DecisivePairs
	switch h.Raters {
	case 1:
		humanOK = humanOK && h.RegisteredPairs >= 16 && h.Wins*16 >= 12*h.DecisivePairs
	case 2:
		humanOK = humanOK && h.RegisteredPairs >= 32 && h.Wins*32 >= 21*h.DecisivePairs
	default:
		humanOK = false
	}
	for _, lang := range []string{"en", "ru"} {
		humanOK = humanOK && oneOf(lang, h.Languages...)
	}
	for _, genre := range []string{"research", "narrative", "essay", "guide"} {
		humanOK = humanOK && oneOf(genre, h.Genres...)
	}
	if len(h.Subgroups) == 0 {
		humanOK = false
	}
	for _, s := range h.Subgroups {
		if s.Wins <= 0 || s.Losses < 0 || (s.Losses > s.Wins && !s.Investigated) {
			humanOK = false
		}
	}
	if !humanOK {
		fail("blind human gate incomplete or below threshold")
	}
	sort.Strings(d.Reasons)
	d.Promote = len(d.Reasons) == 0
	return d
}

type tally struct {
	Total, Cold, Facts, Infra int
	Sub                       map[string]int
}

func rate(n, d int) float64 {
	if d == 0 {
		return 0
	}
	return float64(n) / float64(d)
}
func readJudgments(dir string) ([]Judgment, error) {
	files, e := filepath.Glob(filepath.Join(dir, "judgments", "*.json"))
	if e != nil {
		return nil, e
	}
	var out []Judgment
	for _, p := range files {
		var j Judgment
		if e = readJSON(p, &j); e != nil {
			return nil, e
		}
		out = append(out, j)
	}
	return out, nil
}
func validCold(j Judgment, c Cell) bool {
	if !j.Live || !c.Live || c.Status != "SUCCESS" || j.Cold.InfraError != "" {
		return false
	}
	if ValidateColdLead(j.Cold.Call1a) != nil || ValidateColdBody(j.Cold.Call1b, len(SegmentArticle(c.Article).Blocks)) != nil {
		return false
	}
	return j.Cold.Passed == Stage1Pass(j.Cold.Call1a, j.Cold.Call1b)
}
func validFacts(j Judgment, c Cell) bool {
	return j.Live && c.Live && c.Status == "SUCCESS" && j.Facts.InfraError == "" && ValidateFactCheck(j.Facts, c.Article, c.Task.Brief) == nil
}
func validJudgment(j Judgment, c Cell) bool { return validCold(j, c) && validFacts(j, c) }

// Report includes every registered cell in denominators, including missing/invalid judgments.
func Report(runDir string) (string, error) {
	var m Manifest
	if e := readJSON(filepath.Join(runDir, "manifest.json"), &m); e != nil {
		return "", e
	}
	js, e := readJudgments(runDir)
	if e != nil {
		return "", e
	}
	var roster struct {
		Judges []eval.Spec `json:"judges"`
	}
	e = readJSON(filepath.Join(runDir, "judge-manifest.json"), &roster)
	if e != nil && !os.IsNotExist(e) {
		return "", e
	}
	if len(roster.Judges) == 0 {
		for _, j := range js {
			found := false
			for _, sp := range roster.Judges {
				found = found || targetID(sp) == targetID(j.Judge)
			}
			if !found {
				roster.Judges = append(roster.Judges, j.Judge)
			}
		}
	}
	byID := map[string]Judgment{}
	for _, j := range js {
		key := j.CellID + targetID(j.Judge)
		if _, exists := byID[key]; exists {
			return "", fmt.Errorf("DUPLICATE_JUDGMENT")
		}
		byID[key] = j
	}
	groups := map[string]*tally{}
	var keys []string
	infra := 0
	expected := 0
	missing := 0
	genreMismatch := 0
	var b strings.Builder
	fmt.Fprintf(&b, "# Writer evaluation: %s\n\nLive generation: %t. Samples per cell: %d. Registered articles: %d.\n\n", m.Suite.Name, m.Live, m.Samples, len(m.Cells))
	if !m.Live {
		b.WriteString("OFFLINE DRY RUN: placeholders and schema checks only; no calibration, quality, or promotion evidence.\n\n")
	}
	if m.Samples < 3 {
		b.WriteString("Single/low-sample pilot; not a replicated evaluation.\n\n")
	}
	var cal CalibrationReport
	calOK := readJSON(filepath.Join(runDir, "calibration.json"), &cal) == nil && calibrationCovers(cal, roster.Judges)
	fmt.Fprintf(&b, "Live calibration gate passed: %t. Pilot scores are provisional unless every judge passed live calibration.\n\n", calOK)
	b.WriteString("| Task | Arm | Writer / effort | Sample | Judge / effort | Stage 1 | Facts | Infrastructure |\n| --- | --- | --- | ---: | --- | --- | --- | --- |\n")
	for _, c := range m.Cells {
		for _, sp := range roster.Judges {
			expected++
			j, ok := byID[c.ID+targetID(sp)]
			valid := ok && validJudgment(j, c)
			cold, facts := validCold(j, c) && j.Cold.Passed, validFacts(j, c) && j.Facts.FactsPreserved
			status := "none"
			if !valid {
				infra++
				status = "FAIL (missing, invalid, dry, or INFRA_ERROR)"
			}
			if !ok {
				missing++
			}
			if c.Task.GenreExplicit && (!validCold(j, c) || !j.ExplicitGenreCompliant) {
				genreMismatch++
			}
			for _, key := range []string{c.Arm, "language=" + c.Task.Language + " / " + c.Arm, "model=" + string(c.Spec.Harness) + ":" + c.Spec.Model + ":" + c.Spec.Effort + " / " + c.Arm} {
				g := groups[key]
				if g == nil {
					g = &tally{Sub: map[string]int{}}
					groups[key] = g
					keys = append(keys, key)
				}
				g.Total++
				if cold {
					g.Cold++
				}
				if facts {
					g.Facts++
				}
				if !valid {
					g.Infra++
				}
				if validCold(j, c) {
					for sub, pass := range Stage1Subchecks(j.Cold.Call1a, j.Cold.Call1b) {
						if pass {
							g.Sub[sub]++
						}
					}
				}
			}
			fmt.Fprintf(&b, "| %s | %s | %s:%s / %s | %d | %s:%s / %s | %t | %t | %s |\n", c.Task.ID, c.Arm, c.Spec.Harness, c.Spec.Model, c.Spec.Effort, c.Sample, sp.Harness, sp.Model, sp.Effort, cold, facts, status)
		}
	}
	fmt.Fprintf(&b, "\nExpected ballots: %d; failures retained in denominator: %d; missing ballots: %d; explicit-genre mismatches/unresolved: %d.\n\n", expected, infra, missing, genreMismatch)
	sort.Strings(keys)
	b.WriteString("| Group | Ballots | Stage 1 PASS | Facts preserved | INFRA / missing |\n| --- | ---: | ---: | ---: | ---: |\n")
	for _, key := range keys {
		g := groups[key]
		fmt.Fprintf(&b, "| %s | %d | %.3f | %.3f | %d |\n", key, g.Total, rate(g.Cold, g.Total), rate(g.Facts, g.Total), g.Infra)
	}
	b.WriteString("\n| Group | title | lead | unexplained | drop_off | voice | pacing | hedging | genre |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n")
	for _, arm := range []string{"bare", "developer-writer", "writer"} {
		g := groups[arm]
		if g == nil {
			continue
		}
		fmt.Fprintf(&b, "| %s", arm)
		for _, sub := range []string{"title", "lead", "unexplained", "drop_off", "voice", "pacing", "hedging", "genre"} {
			fmt.Fprintf(&b, " | %.3f", rate(g.Sub[sub], g.Total))
		}
		b.WriteString(" |\n")
	}
	// Compare like-for-like ballots; no totals are interpreted as prose preference.
	type pair struct {
		cell Cell
		j    Judgment
	}
	matched := map[string]map[string]pair{}
	for _, c := range m.Cells {
		for _, sp := range roster.Judges {
			key := identity(struct {
				Task          string
				Writer, Judge eval.Spec
				Sample        int
			}{c.Task.ID, targetSpec(c.Spec), targetSpec(sp), c.Sample})
			if matched[key] == nil {
				matched[key] = map[string]pair{}
			}
			matched[key][c.Arm] = pair{c, byID[c.ID+targetID(sp)]}
		}
	}
	for _, arm := range []string{"bare", "developer-writer"} {
		wins, losses, ties, factualReg := 0, 0, 0, 0
		for _, arms := range matched {
			w, wok := arms["writer"]
			base, bok := arms[arm]
			if !wok || !bok {
				continue
			}
			wp := validCold(w.j, w.cell) && w.j.Cold.Passed
			bp := validCold(base.j, base.cell) && base.j.Cold.Passed
			switch {
			case wp && !bp:
				wins++
			case bp && !wp:
				losses++
			default:
				ties++
			}
			if validFacts(base.j, base.cell) && base.j.Facts.FactsPreserved && !(validFacts(w.j, w.cell) && w.j.Facts.FactsPreserved) {
				factualReg++
			}
		}
		fmt.Fprintf(&b, "\nStage 1 binary comparisons, writer vs %s: wins=%d, losses=%d, ties=%d; factual regression ballots=%d (unadjudicated).\n", arm, wins, losses, ties, factualReg)
	}
	b.WriteString("\nMechanical telemetry is review-only. Candidate minus bare deltas by language:\n\n| Language | Arm | Articles | Dashes/1k runes | Antithesis/article | List word share | Delta dashes | Delta antithesis | Delta list share |\n| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n")
	type mech struct {
		n                int
		dash, anti, list float64
	}
	ms := map[string]mech{}
	for _, c := range m.Cells {
		key := c.Task.Language + "/" + c.Arm
		g := ms[key]
		g.n++
		g.dash += c.Telemetry.DashPer1KRunes
		g.anti += float64(c.Telemetry.AntithesisHits)
		g.list += c.Telemetry.ListWordShare
		ms[key] = g
	}
	for _, lang := range []string{"en", "ru"} {
		base := ms[lang+"/bare"]
		for _, arm := range []string{"bare", "developer-writer", "writer"} {
			g := ms[lang+"/"+arm]
			if g.n == 0 {
				continue
			}
			dn, an, ln := g.dash/float64(g.n), g.anti/float64(g.n), g.list/float64(g.n)
			delta := "unavailable | unavailable | unavailable"
			if base.n > 0 {
				delta = fmt.Sprintf("%+.3f | %+.3f | %+.3f", dn-base.dash/float64(base.n), an-base.anti/float64(base.n), ln-base.list/float64(base.n))
			}
			fmt.Fprintf(&b, "| %s | %s | %d | %.3f | %.3f | %.3f | %s |\n", lang, arm, g.n, dn, an, ln, delta)
		}
	}
	b.WriteString("\nToken telemetry (provider-reported output_tokens; reasoning_tokens shown separately and never added speculatively):\n\n| Cell | Output tokens | Reasoning tokens | Latency ms |\n| --- | ---: | ---: | ---: |\n")
	for _, c := range m.Cells {
		if c.Usage.Parsed {
			reasoning := "unavailable"
			if c.Usage.ReasoningTokens > 0 {
				reasoning = fmt.Sprint(c.Usage.ReasoningTokens)
			}
			fmt.Fprintf(&b, "| %s | %d | %s | %d |\n", c.ID, c.Usage.OutputTokens, reasoning, c.DurationMS)
		} else {
			fmt.Fprintf(&b, "| %s | unavailable | unavailable | %d |\n", c.ID, c.DurationMS)
		}
	}
	agree, total := 0, 0
	for _, c := range m.Cells {
		if len(roster.Judges) < 2 {
			continue
		}
		a, aok := byID[c.ID+targetID(roster.Judges[0])]
		d, dok := byID[c.ID+targetID(roster.Judges[1])]
		if aok && dok && validFacts(a, c) && validFacts(d, c) {
			total++
			if a.Facts.FactsPreserved == d.Facts.FactsPreserved {
				agree++
			}
		}
	}
	fmt.Fprintf(&b, "\nStage 2 agreement (first two judge families): %d/%d valid paired ballots. Disputes require a named blind human adjudicator; original ballots remain in judgments/.\n", agree, total)
	p := PromotionInput{CalibrationPassed: calOK, CompleteValid: m.Live && expected > 0 && infra == 0, InfraFailures: infra, GenreComplianceResolved: genreMismatch == 0, Stage1: map[string]float64{}, Stage2: map[string]float64{}, Subchecks: map[string]map[string]float64{}, PerModelFacts: map[string]map[string]float64{}, NewAdjudicatedRegressions: -1}
	for _, arm := range []string{"bare", "developer-writer", "writer"} {
		g := groups[arm]
		if g == nil || g.Total == 0 {
			p.CompleteValid = false
			continue
		}
		p.Stage1[arm] = rate(g.Cold, g.Total)
		p.Stage2[arm] = rate(g.Facts, g.Total)
		for sub, passed := range g.Sub {
			if p.Subchecks[sub] == nil {
				p.Subchecks[sub] = map[string]float64{}
			}
			p.Subchecks[sub][arm] = rate(passed, g.Total)
		}
	}
	for _, c := range m.Cells {
		model := string(c.Spec.Harness) + ":" + c.Spec.Model + ":" + c.Spec.Effort
		if p.PerModelFacts[model] == nil {
			p.PerModelFacts[model] = map[string]float64{}
		}
		if g := groups["model="+model+" / "+c.Arm]; g != nil {
			p.PerModelFacts[model][c.Arm] = rate(g.Facts, g.Total)
		}
	}
	var evidence PromotionEvidence
	evidenceData, evidenceErr := os.ReadFile(filepath.Join(runDir, "promotion-evidence.json"))
	if evidenceErr == nil {
		if err := strictJSON(evidenceData, &evidence, "INVALID_PROMOTION_EVIDENCE"); err != nil {
			return "", err
		}
		p.Human = evidence.Human
		if nonempty(evidence.Adjudicator) && nonempty(evidence.Rationale) {
			p.NewAdjudicatedRegressions = evidence.NewAdjudicatedRegressions
			p.ModelDispositionComplete = evidence.ModelDispositionComplete
			p.GenreComplianceResolved = p.GenreComplianceResolved || evidence.GenreComplianceResolved
			fmt.Fprintf(&b, "\nHuman adjudication by %s: %s\n", evidence.Adjudicator, evidence.Rationale)
		}
	} else if !os.IsNotExist(evidenceErr) {
		return "", evidenceErr
	}
	decision := EvaluatePromotion(p)
	if decision.Promote {
		b.WriteString("\nPromotion predicate: PROMOTE. All five clauses have recorded evidence.\n")
	} else {
		b.WriteString("\nPromotion predicate: BLOCKED.\n\n")
		for _, reason := range decision.Reasons {
			fmt.Fprintf(&b, "- %s\n", reason)
		}
	}
	b.WriteString("\nLimitations: baseline-vs-baseline token noise floor unavailable; no overhead outlier thresholds inferred. No human preference or factual adjudication is inferred from automated ballots. Human gate and adjudication evidence may be recorded in promotion-evidence.json; both original judge ballots remain unchanged. Blind assignments, if exported, reside only in the separately sealed key.\n")
	return b.String(), nil
}
