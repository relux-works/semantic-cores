// Package profiles validates the two standalone writer context packages and
// enforces exact byte-copy parity with cores/developer-writer/CORE.md.
package profiles

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

// Error is a named package defect with location.
type Error struct {
	Code   string
	Path   string
	Detail string
}

func (e *Error) Error() string {
	return fmt.Sprintf("%s: %s: %s", e.Code, e.Path, e.Detail)
}

type profileSpec struct {
	name    string
	modules []string
}

var expectedProfiles = []profileSpec{
	{name: "semantic-cores-devwriter", modules: []string{"PROFILE.md", "CORE.md"}},
	{name: "semantic-cores-writer-baseline", modules: []string{"PROFILE.md"}},
}

func readRegular(p string) ([]byte, error) {
	info, err := os.Lstat(p)
	if err != nil {
		return nil, &Error{Code: "READ_ERROR", Path: p, Detail: err.Error()}
	}
	if info.Mode()&os.ModeSymlink != 0 {
		return nil, &Error{Code: "PACKAGE_SHAPE", Path: p, Detail: "symlinks are not allowed"}
	}
	data, err := os.ReadFile(p)
	if err != nil {
		return nil, &Error{Code: "READ_ERROR", Path: p, Detail: err.Error()}
	}
	return data, nil
}

func checkInventory(dir string, expected []string) error {
	info, err := os.Lstat(dir)
	if err != nil {
		return &Error{Code: "READ_ERROR", Path: dir, Detail: err.Error()}
	}
	if info.Mode()&os.ModeSymlink != 0 {
		return &Error{Code: "PACKAGE_SHAPE", Path: dir, Detail: "symlinks are not allowed"}
	}
	entries, err := os.ReadDir(dir)
	if err != nil {
		return &Error{Code: "READ_ERROR", Path: dir, Detail: err.Error()}
	}
	actual := make(map[string]bool, len(entries))
	for _, e := range entries {
		actual[e.Name()] = true
	}
	expSet := make(map[string]bool, len(expected))
	for _, e := range expected {
		expSet[e] = true
	}
	var missing, extra []string
	for k := range expSet {
		if !actual[k] {
			missing = append(missing, k)
		}
	}
	for k := range actual {
		if !expSet[k] {
			extra = append(extra, k)
		}
	}
	if len(missing) > 0 || len(extra) > 0 {
		sort.Strings(missing)
		sort.Strings(extra)
		return &Error{
			Code:   "PACKAGE_SHAPE",
			Path:   dir,
			Detail: fmt.Sprintf("missing=%v, extra=%v", missing, extra),
		}
	}
	return nil
}

// decodeStrictJSON rejects duplicate keys at every object nesting level and preserves json.Number.
func decodeStrictJSON(data []byte) (any, error) {
	dec := json.NewDecoder(bytes.NewReader(data))
	dec.UseNumber()
	val, err := parseStrictValue(dec)
	if err != nil {
		return nil, err
	}
	if tok, err := dec.Token(); err != io.EOF {
		return nil, fmt.Errorf("unexpected trailing token %v", tok)
	}
	return val, nil
}

func parseStrictValue(dec *json.Decoder) (any, error) {
	tok, err := dec.Token()
	if err != nil {
		return nil, err
	}
	switch d := tok.(type) {
	case json.Delim:
		switch d {
		case '{':
			obj := make(map[string]any)
			for dec.More() {
				kTok, err := dec.Token()
				if err != nil {
					return nil, err
				}
				key, ok := kTok.(string)
				if !ok {
					return nil, fmt.Errorf("non-string key %v", kTok)
				}
				if _, dup := obj[key]; dup {
					return nil, fmt.Errorf("duplicate key %q", key)
				}
				v, err := parseStrictValue(dec)
				if err != nil {
					return nil, err
				}
				obj[key] = v
			}
			if _, err := dec.Token(); err != nil { // consume '}'
				return nil, err
			}
			return obj, nil
		case '[':
			var arr []any
			for dec.More() {
				v, err := parseStrictValue(dec)
				if err != nil {
					return nil, err
				}
				arr = append(arr, v)
			}
			if _, err := dec.Token(); err != nil { // consume ']'
				return nil, err
			}
			return arr, nil
		}
	}
	return tok, nil
}

func compareStrict(actual, expected any, loc string) error {
	switch exp := expected.(type) {
	case int64:
		num, ok := actual.(json.Number)
		if !ok || strings.ContainsAny(num.String(), ".eE") {
			return &Error{Code: "MANIFEST_SHAPE", Path: loc, Detail: fmt.Sprintf("expected %d, got %v", exp, actual)}
		}
		got, err := num.Int64()
		if err != nil || got != exp {
			return &Error{Code: "MANIFEST_SHAPE", Path: loc, Detail: fmt.Sprintf("expected %d, got %v", exp, actual)}
		}
	case string:
		got, ok := actual.(string)
		if !ok || got != exp {
			return &Error{Code: "MANIFEST_SHAPE", Path: loc, Detail: fmt.Sprintf("expected %q, got %v", exp, actual)}
		}
	case map[string]any:
		got, ok := actual.(map[string]any)
		if !ok {
			return &Error{Code: "MANIFEST_SHAPE", Path: loc, Detail: "expected object"}
		}
		var missing, extra []string
		for k := range exp {
			if _, ok := got[k]; !ok {
				missing = append(missing, k)
			}
		}
		for k := range got {
			if _, ok := exp[k]; !ok {
				extra = append(extra, k)
			}
		}
		if len(missing) > 0 || len(extra) > 0 {
			sort.Strings(missing)
			sort.Strings(extra)
			return &Error{Code: "MANIFEST_SHAPE", Path: loc, Detail: fmt.Sprintf("missing=%v, extra=%v", missing, extra)}
		}
		keys := make([]string, 0, len(exp))
		for k := range exp {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		for _, k := range keys {
			if err := compareStrict(got[k], exp[k], loc+"."+k); err != nil {
				return err
			}
		}
	case []any:
		got, ok := actual.([]any)
		if !ok || len(got) != len(exp) {
			return &Error{Code: "MANIFEST_SHAPE", Path: loc, Detail: fmt.Sprintf("expected array of length %d", len(exp))}
		}
		for i := range exp {
			if err := compareStrict(got[i], exp[i], fmt.Sprintf("%s[%d]", loc, i)); err != nil {
				return err
			}
		}
	}
	return nil
}

// Gate validates both writer context packages and exact CORE.md byte parity.
func Gate(projectRoot string) error {
	runtimePath := filepath.Join(projectRoot, "cores", "developer-writer", "CORE.md")
	runtimeCore, err := readRegular(runtimePath)
	if err != nil {
		return err
	}
	for _, spec := range expectedProfiles {
		pkgDir := filepath.Join(projectRoot, "agents", "profiles", spec.name)
		if err := checkInventory(pkgDir, []string{"agent-context.json", "context"}); err != nil {
			return err
		}
		if err := checkInventory(filepath.Join(pkgDir, "context"), spec.modules); err != nil {
			return err
		}
		manifestPath := filepath.Join(pkgDir, "agent-context.json")
		rawManifest, err := readRegular(manifestPath)
		if err != nil {
			return err
		}
		manifest, err := decodeStrictJSON(rawManifest)
		if err != nil {
			return &Error{Code: "MANIFEST_INVALID", Path: manifestPath, Detail: err.Error()}
		}
		mods := make([]any, 0, len(spec.modules))
		for _, m := range spec.modules {
			mods = append(mods, map[string]any{
				"path":         m,
				"class":        "root",
				"environments": []any{"codex_cli"},
			})
		}
		expected := map[string]any{
			"schema_version": int64(1),
			"name":           spec.name,
			"version":        "1.0.0",
			"context": map[string]any{
				"modules": mods,
			},
		}
		if err := compareStrict(manifest, expected, manifestPath); err != nil {
			return err
		}
		identityPath := filepath.Join(pkgDir, "context", "PROFILE.md")
		idBytes, err := readRegular(identityPath)
		if err != nil {
			return err
		}
		if string(idBytes) != fmt.Sprintf("Profile: %s\n", spec.name) {
			return &Error{Code: "IDENTITY_DRIFT", Path: identityPath, Detail: "expected one line: Profile: " + spec.name}
		}
		for _, m := range spec.modules {
			if m == "CORE.md" {
				corePath := filepath.Join(pkgDir, "context", "CORE.md")
				pkgCore, err := readRegular(corePath)
				if err != nil {
					return err
				}
				if !bytes.Equal(pkgCore, runtimeCore) {
					return &Error{Code: "CORE_DRIFT", Path: corePath, Detail: "bytes differ from " + runtimePath}
				}
			}
		}
	}
	return nil
}
