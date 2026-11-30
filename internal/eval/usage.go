package eval

import (
	"bufio"
	"bytes"
	"encoding/json"
	"strings"
)

// TokenUsage captures normalized provider token telemetry for one isolated call.
// InputTokens excludes cached reads/writes; TotalInputTokens sums all three.
type TokenUsage struct {
	InputTokens         int     `json:"input_tokens"`
	CacheReadTokens     int     `json:"cache_read_tokens"`
	CacheCreationTokens int     `json:"cache_creation_tokens"`
	OutputTokens        int     `json:"output_tokens"`
	ReasoningTokens     int     `json:"reasoning_tokens"`
	ReasoningChars      int     `json:"reasoning_chars,omitempty"`
	CostUSD             float64 `json:"cost_usd,omitempty"`
	Parsed              bool    `json:"parsed"`
}

// TotalInputTokens returns uncached + cache-read + cache-creation input tokens.
func (u TokenUsage) TotalInputTokens() int {
	return u.InputTokens + u.CacheReadTokens + u.CacheCreationTokens
}

type claudeUsagePayload struct {
	TotalCostUSD float64 `json:"total_cost_usd"`
	Usage        struct {
		InputTokens              int `json:"input_tokens"`
		OutputTokens             int `json:"output_tokens"`
		CacheReadInputTokens     int `json:"cache_read_input_tokens"`
		CacheCreationInputTokens int `json:"cache_creation_input_tokens"`
		OutputTokensDetails      struct {
			ThinkingTokens int `json:"thinking_tokens"`
		} `json:"output_tokens_details"`
	} `json:"usage"`
}

// ParseClaudeUsage extracts token and cost telemetry from `claude --output-format json`.
func ParseClaudeUsage(raw string) TokenUsage {
	data := bytes.TrimSpace([]byte(raw))
	if len(data) == 0 {
		return TokenUsage{}
	}
	var p claudeUsagePayload
	if data[0] == '{' {
		if err := json.Unmarshal(data, &p); err != nil {
			return TokenUsage{}
		}
	} else if data[0] == '[' {
		var items []claudeUsagePayload
		if err := json.Unmarshal(data, &items); err != nil || len(items) == 0 {
			return TokenUsage{}
		}
		p = items[len(items)-1]
	} else {
		return TokenUsage{}
	}
	u := TokenUsage{
		InputTokens:         p.Usage.InputTokens,
		CacheReadTokens:     p.Usage.CacheReadInputTokens,
		CacheCreationTokens: p.Usage.CacheCreationInputTokens,
		OutputTokens:        p.Usage.OutputTokens,
		ReasoningTokens:     p.Usage.OutputTokensDetails.ThinkingTokens,
		CostUSD:             p.TotalCostUSD,
	}
	if u.InputTokens > 0 || u.CacheReadTokens > 0 || u.CacheCreationTokens > 0 || u.OutputTokens > 0 {
		u.Parsed = true
	}
	return u
}

type codexJSONLEvent struct {
	Type string `json:"type"`
	Item *struct {
		Type string `json:"type"`
		Text string `json:"text"`
	} `json:"item"`
	Usage *struct {
		InputTokens           int `json:"input_tokens"`
		CachedInputTokens     int `json:"cached_input_tokens"`
		CacheWriteInputTokens int `json:"cache_write_input_tokens"`
		OutputTokens          int `json:"output_tokens"`
		ReasoningOutputTokens int `json:"reasoning_output_tokens"`
	} `json:"usage"`
}

// ParseCodexUsage sums usage events from `codex exec --json` JSONL stdout.
// Codex includes cached_input_tokens inside input_tokens; InputTokens is normalized
// to uncached input tokens.
func ParseCodexUsage(raw string) TokenUsage {
	if strings.TrimSpace(raw) == "" {
		return TokenUsage{}
	}
	var u TokenUsage
	var rawIn, cached, cacheWrite int
	sc := bufio.NewScanner(strings.NewReader(raw))
	sc.Buffer(make([]byte, 0, 64*1024), 16*1024*1024)
	for sc.Scan() {
		line := bytes.TrimSpace(sc.Bytes())
		if len(line) == 0 || line[0] != '{' {
			continue
		}
		var ev codexJSONLEvent
		if json.Unmarshal(line, &ev) != nil {
			continue
		}
		if ev.Type == "item.completed" && ev.Item != nil && ev.Item.Type == "reasoning" {
			u.ReasoningChars += len(ev.Item.Text)
		}
		if ev.Type == "turn.completed" && ev.Usage != nil {
			rawIn += ev.Usage.InputTokens
			cached += ev.Usage.CachedInputTokens
			cacheWrite += ev.Usage.CacheWriteInputTokens
			u.OutputTokens += ev.Usage.OutputTokens
			u.ReasoningTokens += ev.Usage.ReasoningOutputTokens
			u.Parsed = true
		}
	}
	uncached := rawIn - cached - cacheWrite
	if uncached < 0 {
		uncached = 0
	}
	u.InputTokens = uncached
	u.CacheReadTokens = cached
	u.CacheCreationTokens = cacheWrite
	return u
}

// ParseUsage extracts normalized TokenUsage for the given harness from raw stdout.
func ParseUsage(harness Harness, rawStdout string) TokenUsage {
	switch harness {
	case HarnessClaude:
		return ParseClaudeUsage(rawStdout)
	case HarnessCodex:
		return ParseCodexUsage(rawStdout)
	default:
		return TokenUsage{}
	}
}
