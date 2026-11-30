package cases

import (
	"path/filepath"
	"strings"
	"testing"
)

func TestValidateDirLiveCases(t *testing.T) {
	list, err := ValidateDir(filepath.Join("..", "..", "cores", "developer-writer", "cases"))
	if err != nil {
		t.Fatalf("ValidateDir failed: %v", err)
	}
	if len(list) != 36 {
		t.Fatalf("expected 36 cases, got %d", len(list))
	}
}

func TestValidateDocumentRejectsBadLabelAndContractField(t *testing.T) {
	_, err := ValidateDocument(map[string]any{
		"id": "x", "label": "neutral", "taxonomy": []any{"k"}, "prompt": "p",
	}, "mem")
	if err == nil || !strings.Contains(err.Error(), "INVALID_CASE_LABEL") {
		t.Fatalf("expected INVALID_CASE_LABEL, got %v", err)
	}

	_, err = ValidateDocument(map[string]any{
		"id": "x", "label": "positive", "taxonomy": []any{"k"}, "prompt": "p", "contract_ids": []any{"DEV-WRITER-01"},
	}, "mem")
	if err == nil || !strings.Contains(err.Error(), "CONTRACT_ID_IN_CASE") {
		t.Fatalf("expected CONTRACT_ID_IN_CASE, got %v", err)
	}
}
