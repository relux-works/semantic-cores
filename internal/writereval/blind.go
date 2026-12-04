package writereval

import (
	"crypto/rand"
	"encoding/hex"
	"fmt"
	"math/big"
	"os"
	"path/filepath"
	"strings"
)

// canonicalPath resolves every existing ancestor, including symlinks before a new leaf.
func canonicalPath(path string) (string, error) {
	p, e := filepath.Abs(path)
	if e != nil {
		return "", e
	}
	var tail []string
	for {
		_, e = os.Lstat(p)
		if e == nil {
			break
		}
		if !os.IsNotExist(e) {
			return "", e
		}
		parent := filepath.Dir(p)
		if parent == p {
			return "", e
		}
		tail = append(tail, filepath.Base(p))
		p = parent
	}
	p, e = filepath.EvalSymlinks(p)
	if e != nil {
		return "", e
	}
	for i := len(tail) - 1; i >= 0; i-- {
		p = filepath.Join(p, tail[i])
	}
	return p, nil
}
func hasGitAncestor(path string) bool {
	for {
		if _, e := os.Lstat(filepath.Join(path, ".git")); e == nil {
			return true
		}
		parent := filepath.Dir(path)
		if parent == path {
			return false
		}
		path = parent
	}
}
func outsideRepo(path, code string) error {
	abs, e := filepath.Abs(path)
	if e != nil {
		return e
	}
	resolved, e := canonicalPath(path)
	if e != nil {
		return e
	}
	if hasGitAncestor(abs) || hasGitAncestor(resolved) {
		return fmt.Errorf("%s: destination is inside a Git repository", code)
	}
	return nil
}
func shuffle[T any](s []T) error {
	for i := len(s) - 1; i > 0; i-- {
		n, e := rand.Int(rand.Reader, big.NewInt(int64(i+1)))
		if e != nil {
			return e
		}
		j := int(n.Int64())
		s[i], s[j] = s[j], s[i]
	}
	return nil
}
func opaqueID() (string, error) {
	b := make([]byte, 12)
	_, e := rand.Read(b)
	return hex.EncodeToString(b), e
}

type BlindExportOptions struct {
	RunDir, OutDir, KeyOut, Model string
	Tasks                         []string
}
type BlindEntry struct {
	Packet string `json:"packet"`
	TaskID string `json:"task_id"`
	Label  string `json:"label"`
	CellID string `json:"cell_id"`
	Arm    string `json:"arm"`
	Model  string `json:"model"`
	Effort string `json:"effort"`
}
type BlindKey struct {
	Entries             []BlindEntry `json:"entries"`
	ColdReadBeforeBrief bool         `json:"cold_read_before_brief_required"`
}

// BlindExport conceals provenance structurally: only opaque labels and article text enter packets.
func BlindExport(o BlindExportOptions) (*BlindKey, error) {
	if o.RunDir == "" || o.OutDir == "" || o.KeyOut == "" || len(o.Tasks) == 0 {
		return nil, fmt.Errorf("BLIND_ARGS_INVALID")
	}
	if e := outsideRepo(o.KeyOut, "KEY_INSIDE_REPO"); e != nil {
		return nil, e
	}
	if e := outsideRepo(o.OutDir, "OUTPUT_INSIDE_REPO"); e != nil {
		return nil, e
	}
	out, e := canonicalPath(o.OutDir)
	if e != nil {
		return nil, e
	}
	key, e := canonicalPath(o.KeyOut)
	if e != nil {
		return nil, e
	}
	rel, e := filepath.Rel(out, key)
	if e != nil {
		return nil, e
	}
	if rel == "." || (rel != ".." && !strings.HasPrefix(rel, ".."+string(os.PathSeparator))) {
		return nil, fmt.Errorf("KEY_IN_PACKET_DIR: key must be separate from human packets")
	}
	// Never replace an existing sealed mapping or leave an old packet set alongside a new key.
	if _, e = os.Lstat(o.KeyOut); e == nil {
		return nil, fmt.Errorf("KEY_EXISTS")
	}
	if !os.IsNotExist(e) {
		return nil, e
	}
	if entries, e := os.ReadDir(o.OutDir); e == nil && len(entries) > 0 {
		return nil, fmt.Errorf("PACKETS_EXIST")
	}
	var m Manifest
	if e = readJSON(filepath.Join(o.RunDir, "manifest.json"), &m); e != nil {
		return nil, e
	}
	selected := map[string][]Cell{}
	for _, id := range o.Tasks {
		if _, ok := selected[id]; ok {
			return nil, fmt.Errorf("DUPLICATE_TASK")
		}
		selected[id] = nil
	}
	for _, c := range m.Cells {
		if _, ok := selected[c.Task.ID]; !ok {
			continue
		}
		slug := string(c.Spec.Harness) + ":" + c.Spec.Model + ":" + c.Spec.Effort
		if o.Model != "" && o.Model != c.Spec.Model && o.Model != slug {
			continue
		}
		if c.Status != "SUCCESS" && c.Status != "DRY_RUN" {
			return nil, fmt.Errorf("INCOMPLETE_ARTICLE: %s", c.ID)
		}
		selected[c.Task.ID] = append(selected[c.Task.ID], c)
	}
	// Validate all requested tasks before writing anything.
	for id, cells := range selected {
		if len(cells) < 2 {
			return nil, fmt.Errorf("BLIND_TASK_INCOMPLETE: %s requires all sibling articles", id)
		}
	}
	k := &BlindKey{ColdReadBeforeBrief: true}
	type packet struct{ name, text string }
	var packets []packet
	order := append([]string(nil), o.Tasks...)
	if e = shuffle(order); e != nil {
		return nil, e
	}
	for _, id := range order {
		cells := selected[id]
		if e = shuffle(cells); e != nil {
			return nil, e
		}
		token, e := opaqueID()
		if e != nil {
			return nil, e
		}
		name := "packet-" + token + ".md"
		var b strings.Builder
		b.WriteString("# Cold reading packet\n\nRead every article in this packet before seeing any source brief. Record and freeze comprehension and voice scores for each label first. Reveal the brief only afterward, then record paired preference (A, B, or tie) with a one-sentence rationale and factual review.\n\n")
		if !m.Live {
			b.WriteString("Offline layout preview. These placeholders are not human-gate evidence.\n\n")
		}
		for i, c := range cells {
			label := fmt.Sprintf("Article %d", i+1)
			fmt.Fprintf(&b, "## %s\n\n%s\n\n", label, c.Article)
			k.Entries = append(k.Entries, BlindEntry{name, id, label, c.ID, c.Arm, c.Spec.Model, c.Spec.Effort})
		}
		packets = append(packets, packet{name, b.String()})
	}
	// Reserve the key exclusively with 0600; packet writes cannot disclose its contents.
	if e = os.MkdirAll(filepath.Dir(o.KeyOut), 0o700); e != nil {
		return nil, e
	}
	f, e := os.OpenFile(o.KeyOut, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if e != nil {
		return nil, e
	}
	if e = f.Close(); e != nil {
		return nil, e
	}
	if e = writeJSON(o.KeyOut, k); e != nil {
		os.Remove(o.KeyOut)
		return nil, e
	}
	for _, p := range packets {
		if e = writeFile(filepath.Join(o.OutDir, p.name), []byte(p.text)); e != nil {
			return nil, e
		}
	}
	return k, nil
}
