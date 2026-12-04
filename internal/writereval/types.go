// Package writereval implements the reference-free writer evaluation protocol.
// Evaluation rubrics and results never enter a writer's runtime context.
package writereval

import (
	"github.com/relux-works/semantic-cores/internal/eval"
	"time"
)

const BaseWriterInstruction = "Write the requested article faithfully from the provided brief in the target language. Output only the Markdown article starting with a single `# Title` line, with no preamble or meta-commentary."
const DefaultAudience = "intelligent outsider who knows common domain terms in the piece's topic but nothing about this project, its authors, or prior articles"
const DefaultModels = "claude:claude-sonnet-5-5:high,codex:gpt-6.1-terra:high,agy:gemini-4-hydrogen-high:high"
const DefaultJudges = "claude:claude-opus-5-5:high,codex:gpt-6-astra:high"

type PilotSuite struct {
	Name  string      `json:"name"`
	Tasks []PilotTask `json:"tasks"`
}
type PilotTask struct {
	ID                     string   `json:"id"`
	Language               string   `json:"language"`
	Genre                  string   `json:"genre"`
	GenreExplicit          bool     `json:"genre_explicit"`
	Domain                 string   `json:"domain"`
	Audience               string   `json:"audience"`
	IsSeries               bool     `json:"is_series"`
	Brief                  string   `json:"brief"`
	MustCarryFacts         []string `json:"must_carry_facts"`
	ReaderOutcomeAssertion string   `json:"reader_outcome_assertion"`
}
type ColdLeadResult struct {
	Title struct {
		Clear        bool     `json:"clear"`
		InsiderTerms []string `json:"insider_terms"`
		Clickbait    bool     `json:"clickbait"`
	} `json:"title"`
	Lead struct {
		What       string `json:"what"`
		WhyMatters string `json:"why_matters"`
		Clear      bool   `json:"clear"`
	} `json:"lead"`
}
type Unexplained struct {
	Term      string `json:"term"`
	Paragraph int    `json:"paragraph"`
	Blocking  bool   `json:"blocking"`
	Reason    string `json:"reason"`
}
type ColdBodyResult struct {
	Unexplained []Unexplained `json:"unexplained"`
	DropOff     struct {
		Paragraph *int   `json:"paragraph"`
		Reason    string `json:"reason"`
	} `json:"drop_off"`
	Voice struct {
		Defects  []string `json:"defects"`
		Evidence string   `json:"evidence"`
	} `json:"voice"`
	Genre struct {
		Inferred string `json:"inferred"`
		Fit      int    `json:"fit"`
		Reason   string `json:"reason"`
	} `json:"genre"`
	PacingFatigue struct {
		Pacing   string `json:"pacing"`
		Hedging  string `json:"hedging"`
		Evidence string `json:"evidence"`
	} `json:"pacing_fatigue"`
}
type ColdReadMerged struct {
	Call1a     ColdLeadResult `json:"call_1a"`
	Call1b     ColdBodyResult `json:"call_1b"`
	Passed     bool           `json:"passed"`
	InfraError string         `json:"infra_error,omitempty"`
	Retries    int            `json:"retries"`
}
type FactDefect struct {
	Type           string `json:"type"`
	ArticleExcerpt string `json:"article_excerpt"`
	BriefEvidence  string `json:"brief_evidence"`
	Explanation    string `json:"explanation"`
}
type FactCheckResult struct {
	FactsPreserved bool         `json:"facts_preserved"`
	Defects        []FactDefect `json:"defects"`
	InfraError     string       `json:"infra_error,omitempty"`
	Retries        int          `json:"retries,omitempty"`
}
type CalibrationPairs struct {
	Name        string       `json:"name"`
	Judge1Cases []Judge1Case `json:"judge1_cases"`
	Judge2Cases []Judge2Case `json:"judge2_cases"`
}
type Judge1Case struct {
	ID             string `json:"id"`
	PairID         string `json:"pair_id"`
	Label          string `json:"label"`
	ExpectedPass   bool   `json:"expected_pass"`
	ExpectedSignal string `json:"expected_signal"`
	Language       string `json:"language"`
	Audience       string `json:"audience"`
	Article        string `json:"article"`
}
type Judge2Case struct {
	ID                 string   `json:"id"`
	PairID             string   `json:"pair_id"`
	Label              string   `json:"label"`
	ExpectedPass       bool     `json:"expected_pass"`
	ExpectedDefectType string   `json:"expected_defect_type"`
	Language           string   `json:"language"`
	Brief              string   `json:"brief"`
	MustCarryFacts     []string `json:"must_carry_facts"`
	Article            string   `json:"article"`
}
type Options struct {
	Project, OutDir, RunDir string
	Models, Judges          []eval.Spec
	Arms, Tasks             []string
	Live, Resume            bool
	Concurrency, Samples    int
	Timeout                 time.Duration
	// TmpBase and RealHome are forwarded to the shared isolation contract.
	TmpBase, RealHome string
}
type Cell struct {
	ID           string          `json:"id"`
	Task         PilotTask       `json:"task"`
	Spec         eval.Spec       `json:"spec"`
	Arm          string          `json:"arm"`
	Sample       int             `json:"sample"`
	Live         bool            `json:"live"`
	Status       string          `json:"status"`
	Error        string          `json:"error,omitempty"`
	Article      string          `json:"article"`
	PromptSHA256 string          `json:"prompt_sha256"`
	CoreSHA256   string          `json:"core_sha256,omitempty"`
	Usage        eval.TokenUsage `json:"usage"`
	DurationMS   int64           `json:"duration_ms"`
	Telemetry    Stage3Telemetry `json:"telemetry"`
}
type Manifest struct {
	CreatedUTC string     `json:"created_utc"`
	Suite      PilotSuite `json:"suite"`
	Live       bool       `json:"live"`
	Samples    int        `json:"samples"`
	Cells      []Cell     `json:"cells"`
}
type CallRecord struct {
	Status       string          `json:"status"`
	InfraError   string          `json:"infra_error,omitempty"`
	Retries      int             `json:"retries"`
	Response     string          `json:"response"`
	PromptSHA256 string          `json:"prompt_sha256"`
	Usage        eval.TokenUsage `json:"usage"`
	DurationMS   int64           `json:"duration_ms"`
}
type Judgment struct {
	CellID                 string          `json:"cell_id"`
	InputSHA256            string          `json:"input_sha256"`
	Status                 string          `json:"status"`
	Judge                  eval.Spec       `json:"judge"`
	Live                   bool            `json:"live"`
	Cold                   ColdReadMerged  `json:"cold"`
	Facts                  FactCheckResult `json:"facts"`
	Calls                  []CallRecord    `json:"calls"`
	ExplicitGenreCompliant bool            `json:"explicit_genre_compliant"`
}
type CalibrationBallot struct {
	CaseID string       `json:"case_id"`
	Judge  eval.Spec    `json:"judge"`
	Passed bool         `json:"passed"`
	Calls  []CallRecord `json:"calls"`
}
type CalibrationReport struct {
	Name          string              `json:"name"`
	Live          bool                `json:"live"`
	FixtureSHA256 string              `json:"fixture_sha256"`
	CaseIDs       []string            `json:"case_ids"`
	Judges        []eval.Spec         `json:"judges"`
	Ballots       []CalibrationBallot `json:"ballots"`
	Passed        bool                `json:"passed"`
}
