package runtimeplane

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestGateCoreLiveRepoPasses(t *testing.T) {
	corePath := filepath.Join("..", "..", "cores", "developer-writer", "CORE.md")
	viols, size, err := GateCore(corePath, DefaultCoreMaxBytes)
	if err != nil {
		t.Fatalf("GateCore failed: %v", err)
	}
	if len(viols) != 0 {
		t.Fatalf("expected 0 violations, got %v", viols)
	}
	if size == 0 || size > DefaultCoreMaxBytes {
		t.Fatalf("unexpected CORE.md size %d (max %d)", size, DefaultCoreMaxBytes)
	}
}

func TestGateSkillLiveRepoPasses(t *testing.T) {
	skillDir := filepath.Join("..", "..", "agents", "skills", "semantic-core-developer-writer")
	viols, size, err := GateSkill(skillDir, DefaultSkillMaxBytes)
	if err != nil {
		t.Fatalf("GateSkill failed: %v", err)
	}
	if len(viols) != 0 {
		t.Fatalf("expected 0 skill violations, got %v", viols)
	}
	if size == 0 || size > DefaultSkillMaxBytes {
		t.Fatalf("unexpected SKILL.md size %d (max %d)", size, DefaultSkillMaxBytes)
	}
}

func TestGateCoreRejectsLeaksAndBudget(t *testing.T) {
	tmp := t.TempDir()

	// Contract ID leak
	p1 := filepath.Join(tmp, "id.md")
	_ = os.WriteFile(p1, []byte("# Core\n\n1. Follow DEV-WRITER-01 strictly.\n"), 0o600)
	viols, _, err := GateCore(p1, DefaultCoreMaxBytes)
	if err != nil || len(viols) != 1 || viols[0].Code != "CONTRACT_ID_LEAK" {
		t.Fatalf("expected CONTRACT_ID_LEAK, got err=%v viols=%v", err, viols)
	}

	// Eval metadata leak
	p2 := filepath.Join(tmp, "meta.md")
	_ = os.WriteFile(p2, []byte("# Core\n\n1. Check taxonomy.json and build-judge-prompt.\n"), 0o600)
	viols, _, err = GateCore(p2, DefaultCoreMaxBytes)
	if err != nil || len(viols) < 2 || viols[0].Code != "EVAL_METADATA_LEAK" {
		t.Fatalf("expected EVAL_METADATA_LEAK, got err=%v viols=%v", err, viols)
	}

	// Over 4 KiB budget
	p3 := filepath.Join(tmp, "big.md")
	_ = os.WriteFile(p3, []byte("# Core\n\n1. "+strings.Repeat("word ", 900)+"\n"), 0o600)
	viols, _, err = GateCore(p3, DefaultCoreMaxBytes)
	if err != nil || len(viols) == 0 || viols[0].Code != "RUNTIME_BUDGET_EXCEEDED" {
		t.Fatalf("expected RUNTIME_BUDGET_EXCEEDED, got err=%v viols=%v", err, viols)
	}
}

func TestGateSkillRejectsEvalRoutingAndEvalFiles(t *testing.T) {
	tmp := t.TempDir()
	skillDir := filepath.Join(tmp, "semantic-core-demo")
	_ = os.MkdirAll(filepath.Join(skillDir, "references"), 0o700)
	_ = os.WriteFile(filepath.Join(skillDir, "SKILL.md"), []byte("---\nname: semantic-core-demo\ndescription: demo\n---\nUse evaluation routing and run_judge_slices.\n"), 0o600)
	_ = os.WriteFile(filepath.Join(skillDir, "references", "evaluation-protocol.md"), []byte("protocol\n"), 0o600)

	viols, _, err := GateSkill(skillDir, DefaultSkillMaxBytes)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	codes := map[string]bool{}
	for _, v := range viols {
		codes[v.Code] = true
	}
	if !codes["EVAL_METADATA_LEAK"] || !codes["SKILL_EVAL_FILE_LEAK"] {
		t.Fatalf("expected EVAL_METADATA_LEAK and SKILL_EVAL_FILE_LEAK, got %v", viols)
	}
}

// SC-WRIT-020: Judge schema tokens belong exclusively to the eval plane.
func TestWriterJudgeSchemaLeaks(t *testing.T) {
	for _, token := range []string{"lead.clear", "facts_preserved", "must_carry_facts", "LEAD.CLEAR", "FACTS_PRESERVED"} {
		t.Run(token, func(t *testing.T) {
			path := filepath.Join(t.TempDir(), "CORE.md")
			if err := os.WriteFile(path, []byte("1. Require "+token+".\n"), 0o600); err != nil {
				t.Fatal(err)
			}
			v, _, err := GateCore(path, DefaultCoreMaxBytes)
			if err != nil || len(v) != 1 || v[0].Code != "EVAL_METADATA_LEAK" {
				t.Fatalf("err=%v violations=%v", err, v)
			}
		})
	}
	if v := ScanText("CORE.md", "1. Preserve facts and keep the lead clear.\n"); len(v) != 0 {
		t.Fatal(v)
	}
}
