package eval

import (
	"crypto/rand"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"

	"github.com/relux-works/semantic-cores/internal/resolver"
	"github.com/relux-works/semantic-cores/internal/wordchoice"
)

// BlindAssignment maps opaque Arm A / Arm B labels back to baseline / core.
type BlindAssignment struct {
	PairID  string  `json:"pair_id"`
	TaskID  string  `json:"task_id"`
	Harness Harness `json:"harness"`
	Model   string  `json:"model"`
	Effort  string  `json:"effort"`
	ArmA    Arm     `json:"arm_a"`
	ArmB    Arm     `json:"arm_b"`
}

// BlindKey stores all assignments for a run directory (kept strictly outside judge inputs).
type BlindKey struct {
	Core        string            `json:"core"`
	Assignments []BlindAssignment `json:"assignments"`
}

// MechanicalMetrics measures deterministic surface properties of one generated article.
type MechanicalMetrics struct {
	Bytes                int  `json:"bytes"`
	Words                int  `json:"words"`
	Headings             int  `json:"headings"`
	BulletLines          int  `json:"bullet_lines"`
	WordChoiceChecked    bool `json:"word_choice_checked"`
	WordChoiceViolations int  `json:"word_choice_violations"`
}

var (
	headingLineRe = regexp.MustCompile(`(?m)^#{1,6}\s+\S`)
	bulletLineRe  = regexp.MustCompile(`(?m)^[ \t]*(?:[-*+]|\d+\.)\s+\S`)
)

// MeasureMechanical computes deterministic text metrics plus word-choice violations when applicable.
func MeasureMechanical(text, language, coreDir string) MechanicalMetrics {
	m := MechanicalMetrics{
		Bytes:       len(text),
		Words:       len(strings.Fields(text)),
		Headings:    len(headingLineRe.FindAllString(text, -1)),
		BulletLines: len(bulletLineRe.FindAllString(text, -1)),
	}
	if language != "" && coreDir != "" {
		if pol, err := wordchoice.LoadPolicy(filepath.Join(coreDir, wordchoice.PolicyFileName), language); err == nil {
			if rep, err := wordchoice.ScanText(text, language, pol); err == nil {
				m.WordChoiceChecked = true
				m.WordChoiceViolations = len(rep.Violations)
			}
		}
	}
	return m
}

func randomFlip() (bool, error) {
	n, err := rand.Int(rand.Reader, big.NewInt(2))
	if err != nil {
		return false, err
	}
	return n.Int64() == 1, nil
}

// AssignBlind creates a cryptographic random Arm A / Arm B assignment.
func AssignBlind(pairID, taskID string, spec Spec) (BlindAssignment, error) {
	flip, err := randomFlip()
	if err != nil {
		return BlindAssignment{}, err
	}
	a, b := ArmBaseline, ArmCore
	if flip {
		a, b = ArmCore, ArmBaseline
	}
	return BlindAssignment{
		PairID:  pairID,
		TaskID:  taskID,
		Harness: spec.Harness,
		Model:   spec.Model,
		Effort:  spec.Effort,
		ArmA:    a,
		ArmB:    b,
	}, nil
}

// JudgeScore represents the structured JSON verdict for one blinded pair.
type JudgeScore struct {
	PairID          string         `json:"pair_id"`
	JudgeHarness    string         `json:"judge_harness"`
	JudgeModel      string         `json:"judge_model"`
	ArmAScores      map[string]int `json:"arm_a_scores"`
	ArmBScores      map[string]int `json:"arm_b_scores"`
	ArmASlopDefects []string       `json:"arm_a_slop_defects"`
	ArmBSlopDefects []string       `json:"arm_b_slop_defects"`
	ArmAFactsOK     bool           `json:"arm_a_facts_preserved"`
	ArmBFactsOK     bool           `json:"arm_b_facts_preserved"`
	Winner          string         `json:"winner"` // "A", "B", or "tie"
	Rationale       string         `json:"rationale"`
}

// BuildJudgePrompt creates a blind evaluation prompt using the core's decoupled taxonomy.
func BuildJudgePrompt(pairID, taskPrompt, armAText, armBText string, taxonomy []resolver.TaxonomyEntry) string {
	var b strings.Builder
	b.WriteString("You are an exacting senior engineering editor performing a BLIND A/B evaluation.\n")
	b.WriteString("You do not know how Candidate A or Candidate B was produced. Judge strictly on text quality, factual preservation, absence of AI slop, and adherence to every invariant below.\n\n")
	b.WriteString("## Scoring Scale per Invariant\n")
	b.WriteString("- 2 = fully satisfied\n- 1 = partially satisfied or minor lapse\n- 0 = clearly violated\n\n")
	b.WriteString("## Invariants (score every readable key)\n")
	for _, e := range taxonomy {
		fmt.Fprintf(&b, "- `%s`: %s\n", e.Key, e.Description)
	}
	b.WriteString("\n## Task Prompt & Source Facts Given to Both Writers\n```markdown\n")
	b.WriteString(taskPrompt)
	b.WriteString("\n```\n\n## Candidate A\n```markdown\n")
	b.WriteString(armAText)
	b.WriteString("\n```\n\n## Candidate B\n```markdown\n")
	b.WriteString(armBText)
	b.WriteString("\n```\n\n## Required Output\n")
	b.WriteString("Return ONLY one valid JSON object (no markdown fences, no commentary) with exact keys:\n")
	b.WriteString(`{
  "pair_id": "` + pairID + `",
  "arm_a_scores": {"<key>": 0|1|2, ...},
  "arm_b_scores": {"<key>": 0|1|2, ...},
  "arm_a_slop_defects": ["concise defect quotes/tags", ...],
  "arm_b_slop_defects": ["concise defect quotes/tags", ...],
  "arm_a_facts_preserved": true|false,
  "arm_b_facts_preserved": true|false,
  "winner": "A"|"B"|"tie",
  "rationale": "concise evidence-backed comparison quoting specific differences"
}` + "\n")
	return b.String()
}

// UnblindedPair combines blind assignment, mechanical metrics, and judge verdict.
type UnblindedPair struct {
	PairID         string            `json:"pair_id"`
	TaskID         string            `json:"task_id"`
	Harness        Harness           `json:"harness"`
	Model          string            `json:"model"`
	Effort         string            `json:"effort"`
	JudgeHarness   string            `json:"judge_harness,omitempty"`
	JudgeModel     string            `json:"judge_model,omitempty"`
	BaselineTotal  int               `json:"baseline_total"`
	CoreTotal      int               `json:"core_total"`
	MaxTotal       int               `json:"max_total"`
	Delta          int               `json:"delta"`
	BaselineSlop   int               `json:"baseline_slop_defects"`
	CoreSlop       int               `json:"core_slop_defects"`
	BaselineFacts  bool              `json:"baseline_facts_preserved"`
	CoreFacts      bool              `json:"core_facts_preserved"`
	WinnerArm      string            `json:"winner_arm"` // "core", "baseline", or "tie"
	BaselineMech   MechanicalMetrics `json:"baseline_mechanical"`
	CoreMech       MechanicalMetrics `json:"core_mechanical"`
	BaselineScores map[string]int    `json:"baseline_scores"`
	CoreScores     map[string]int    `json:"core_scores"`
	Rationale      string            `json:"rationale"`
}

func sumScores(m map[string]int) int {
	total := 0
	for _, v := range m {
		total += v
	}
	return total
}

// Unblind resolves a JudgeScore against its BlindAssignment.
func Unblind(assign BlindAssignment, score JudgeScore, baseMech, coreMech MechanicalMetrics, invariantCount int) (UnblindedPair, error) {
	if assign.PairID != score.PairID {
		return UnblindedPair{}, fmt.Errorf("PAIR_ID_MISMATCH: assignment %q != score %q", assign.PairID, score.PairID)
	}
	var baseScores, coreScores map[string]int
	var baseSlop, coreSlop []string
	var baseFacts, coreFacts bool
	winnerArm := "tie"

	if assign.ArmA == ArmBaseline {
		baseScores, coreScores = score.ArmAScores, score.ArmBScores
		baseSlop, coreSlop = score.ArmASlopDefects, score.ArmBSlopDefects
		baseFacts, coreFacts = score.ArmAFactsOK, score.ArmBFactsOK
		switch score.Winner {
		case "A":
			winnerArm = "baseline"
		case "B":
			winnerArm = "core"
		}
	} else {
		coreScores, baseScores = score.ArmAScores, score.ArmBScores
		coreSlop, baseSlop = score.ArmASlopDefects, score.ArmBSlopDefects
		coreFacts, baseFacts = score.ArmAFactsOK, score.ArmBFactsOK
		switch score.Winner {
		case "A":
			winnerArm = "core"
		case "B":
			winnerArm = "baseline"
		}
	}
	bTot := sumScores(baseScores)
	cTot := sumScores(coreScores)
	return UnblindedPair{
		PairID:         assign.PairID,
		TaskID:         assign.TaskID,
		Harness:        assign.Harness,
		Model:          assign.Model,
		Effort:         assign.Effort,
		JudgeHarness:   score.JudgeHarness,
		JudgeModel:     score.JudgeModel,
		BaselineTotal:  bTot,
		CoreTotal:      cTot,
		MaxTotal:       invariantCount * 2,
		Delta:          cTot - bTot,
		BaselineSlop:   len(baseSlop),
		CoreSlop:       len(coreSlop),
		BaselineFacts:  baseFacts,
		CoreFacts:      coreFacts,
		WinnerArm:      winnerArm,
		BaselineMech:   baseMech,
		CoreMech:       coreMech,
		BaselineScores: baseScores,
		CoreScores:     coreScores,
		Rationale:      score.Rationale,
	}, nil
}

// RenderMarkdownReport produces a candid Markdown summary of unblinded A/B pairs.
func RenderMarkdownReport(title string, pairs []UnblindedPair) string {
	sort.Slice(pairs, func(i, j int) bool {
		if pairs[i].PairID != pairs[j].PairID {
			return pairs[i].PairID < pairs[j].PairID
		}
		if pairs[i].JudgeHarness != pairs[j].JudgeHarness {
			return pairs[i].JudgeHarness < pairs[j].JudgeHarness
		}
		return pairs[i].JudgeModel < pairs[j].JudgeModel
	})
	var b strings.Builder
	fmt.Fprintf(&b, "# %s\n\n", title)
	b.WriteString("| Pair | Task | Writer (Harness / Model) | Judge | Baseline | Core | Delta | Slop (Base->Core) | Facts (B/C) | RU Foreign Viol (B->C) | Winner |\n")
	b.WriteString("| --- | --- | --- | --- | ---: | ---: | ---: | --- | --- | --- | --- |\n")
	coreWins, baseWins, ties := 0, 0, 0
	for _, p := range pairs {
		switch p.WinnerArm {
		case "core":
			coreWins++
		case "baseline":
			baseWins++
		default:
			ties++
		}
		wc := "n/a"
		if p.BaselineMech.WordChoiceChecked || p.CoreMech.WordChoiceChecked {
			wc = fmt.Sprintf("%d -> %d", p.BaselineMech.WordChoiceViolations, p.CoreMech.WordChoiceViolations)
		}
		judge := "n/a"
		if p.JudgeHarness != "" || p.JudgeModel != "" {
			judge = fmt.Sprintf("`%s` / `%s`", p.JudgeHarness, p.JudgeModel)
		}
		fmt.Fprintf(&b, "| `%s` | `%s` | `%s` / `%s` (%s) | %s | %d/%d | %d/%d | %+d | %d -> %d | %t/%t | %s | **%s** |\n",
			p.PairID, p.TaskID, p.Harness, p.Model, p.Effort, judge,
			p.BaselineTotal, p.MaxTotal, p.CoreTotal, p.MaxTotal, p.Delta,
			p.BaselineSlop, p.CoreSlop, p.BaselineFacts, p.CoreFacts, wc, p.WinnerArm)
	}
	fmt.Fprintf(&b, "\n**Totals:** core wins=%d, baseline wins=%d, ties=%d (pairs=%d).\n", coreWins, baseWins, ties, len(pairs))
	return b.String()
}

// WriteJSON0600 writes pretty JSON with mode 0600.
func WriteJSON0600(path string, v any) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o700); err != nil {
		return err
	}
	data, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		return err
	}
	data = append(data, '\n')
	return os.WriteFile(path, data, 0o600)
}
