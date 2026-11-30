package contracts

import "testing"

func TestContractIDPattern(t *testing.T) {
	if !IsContractID("DEV-WRITER-01") || !IsContractID("CAV-SEM-02") {
		t.Fatal("expected valid contract IDs to match")
	}
	if IsContractID("T-209") || IsContractID("dev-writer-01") || IsContractID("plain") {
		t.Fatal("single-prefix or lowercase tokens must not match contract IDs")
	}
	found := FindIDs("Prefix T-209 ok, but DEV-WRITER-05 and CAV-SEM-02 are eval IDs.")
	if len(found) != 2 || found[0] != "DEV-WRITER-05" || found[1] != "CAV-SEM-02" {
		t.Fatalf("unexpected FindIDs result: %v", found)
	}
}
