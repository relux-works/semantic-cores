package wordchoice

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestWordChoiceFixtures(t *testing.T) {
	coreDir := filepath.Join("..", "..", "cores", "developer-writer")
	canPath := filepath.Join("testdata", "ru-canonical.md")
	rep, err := GateFile(canPath, "ru", coreDir)
	if err != nil {
		t.Fatalf("ru-canonical failed: %v", err)
	}
	if len(rep.Violations) != 0 {
		t.Fatalf("expected 0 violations on ru-canonical, got %v", rep.Violations)
	}

	gratPath := filepath.Join("testdata", "ru-gratuitous.md")
	rep2, err := GateFile(gratPath, "ru", coreDir)
	if err != nil {
		t.Fatalf("ru-gratuitous error: %v", err)
	}
	if len(rep2.Violations) != 5 {
		t.Fatalf("expected 5 violations on ru-gratuitous, got %d: %v", len(rep2.Violations), rep2.Violations)
	}
}

func TestWordChoiceEdgeCasesAndRefusals(t *testing.T) {
	tmp := t.TempDir()
	polPath := filepath.Join(tmp, "word-choice.json")
	_ = os.WriteFile(polPath, []byte(`{
  "names": ["GitHub", "Visual Studio", "Objective-C"],
  "languages": {
    "ru": { "canonical": ["API", "Wi-Fi", "C#", ".NET", "pull request"] }
  }
}`), 0o600)
	pol, err := LoadPolicy(polPath, "ru")
	if err != nil {
		t.Fatalf("LoadPolicy failed: %v", err)
	}

	// Masked terms + exact names + identifiers + blockquotes pass cleanly.
	clean := "---\ntitle: Заголовок\n---\nВ этой инженерной заметке мы подробно разбираем настройку рабочего окружения и проверяем допустимые термины и имена. Команда использует API, Wi-Fi-роутер, C#, .NET, pull request, GitHub, Visual Studio, Objective-C, `evidence`, n_prompts, SKILL.md и SwiftUI в повседневной разработке сервисов.\n> Quoted English stays verbatim.\n"
	rep, err := ScanText(clean, "ru", pol)
	if err != nil {
		t.Fatalf("clean text error: %v", err)
	}
	if len(rep.Violations) != 0 {
		t.Fatalf("expected 0 violations on clean masked text, got %v", rep.Violations)
	}

	// Punctuation / emphasis / hyphen compound / lowercase name / mixed-script attacks fail closed.
	dirty := "В этом русском абзаце специально оставлены лишние иностранные слова в разных формах, чтобы проверить строгий отказ фильтра на всех вариантах записи: _evidence_, __review__, review/rewrite, runtime-контекст, evidence_логи, evidenceЛоги, github и visual studio.\n"
	rep2, err := ScanText(dirty, "ru", pol)
	if err != nil {
		t.Fatalf("dirty text error: %v", err)
	}
	wantWords := map[string]bool{"evidence": false, "review": false, "rewrite": false, "runtime": false, "github": false, "visual": false, "studio": false}
	for _, v := range rep2.Violations {
		if _, ok := wantWords[v.Word]; ok {
			wantWords[v.Word] = true
		}
	}
	for w, found := range wantWords {
		if !found {
			t.Errorf("expected violation for %q; got %v", w, rep2.Violations)
		}
	}

	// Unclosed code fence must refuse.
	if _, err := ScanText("Текст на русском.\n```\nopen fence", "ru", pol); err == nil || !strings.Contains(err.Error(), "FENCE_UNCLOSED") {
		t.Fatalf("expected FENCE_UNCLOSED, got %v", err)
	}

	// Wrong language dominance must refuse.
	if _, err := ScanText("Mostly English prose written under Russian flag.", "ru", pol); err == nil || !strings.Contains(err.Error(), "TARGET_SCRIPT_NOT_DOMINANT") {
		t.Fatalf("expected TARGET_SCRIPT_NOT_DOMINANT, got %v", err)
	}

	// Empty prose (code only) must refuse.
	if _, err := ScanText("```go\nfunc main() {}\n```\n", "ru", pol); err == nil || !strings.Contains(err.Error(), "PROSE_EMPTY") {
		t.Fatalf("expected PROSE_EMPTY, got %v", err)
	}
}
