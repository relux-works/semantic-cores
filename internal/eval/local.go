package eval

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"sync"
	"time"
)

// DefaultLocalURL is the default OpenAI-compatible local inference endpoint
// (e.g., llama-server running a local GGUF model).
const DefaultLocalURL = "http://127.0.0.1:8099/v1/chat/completions"

// localExecMu serializes all requests to local OpenAI-compatible servers that
// commonly run with --parallel 1 (such as llama-server).
var localExecMu sync.Mutex

type openAIChatMessage struct {
	Role             string `json:"role"`
	Content          string `json:"content"`
	ReasoningContent string `json:"reasoning_content,omitempty"`
}

type openAIChatRequest struct {
	Model              string              `json:"model"`
	Messages           []openAIChatMessage `json:"messages"`
	MaxTokens          int                 `json:"max_tokens,omitempty"`
	Temperature        *float64            `json:"temperature,omitempty"`
	ChatTemplateKwargs map[string]any      `json:"chat_template_kwargs,omitempty"`
}

type openAIChatResponse struct {
	ID      string `json:"id"`
	Model   string `json:"model"`
	Choices []struct {
		Index        int               `json:"index"`
		FinishReason string            `json:"finish_reason"`
		Message      openAIChatMessage `json:"message"`
	} `json:"choices"`
	Usage *struct {
		PromptTokens        int `json:"prompt_tokens"`
		CompletionTokens    int `json:"completion_tokens"`
		TotalTokens         int `json:"total_tokens"`
		PromptTokensDetails *struct {
			CachedTokens int `json:"cached_tokens"`
		} `json:"prompt_tokens_details,omitempty"`
		CompletionTokensDetails *struct {
			ReasoningTokens int `json:"reasoning_tokens"`
		} `json:"completion_tokens_details,omitempty"`
	} `json:"usage,omitempty"`
	Error *struct {
		Message string `json:"message"`
	} `json:"error,omitempty"`
}

func stripThinkBlocks(s string) (clean string, thinkChars int) {
	out := s
	for {
		start := strings.Index(out, "<think>")
		if start < 0 {
			break
		}
		end := strings.Index(out[start:], "</think>")
		if end < 0 {
			thinkChars += len(out) - start
			out = out[:start]
			break
		}
		endIdx := start + end + len("</think>")
		thinkChars += endIdx - start
		out = out[:start] + out[endIdx:]
	}
	return strings.TrimSpace(out), thinkChars
}

// ParseOpenAICompatResponse extracts clean text and normalized TokenUsage from
// an OpenAI-compatible /v1/chat/completions JSON body.
func ParseOpenAICompatResponse(raw string) (string, TokenUsage, string, error) {
	var resp openAIChatResponse
	if err := json.Unmarshal([]byte(strings.TrimSpace(raw)), &resp); err != nil {
		return "", TokenUsage{}, "", fmt.Errorf("MALFORMED_LOCAL_JSON: %w", err)
	}
	if resp.Error != nil && resp.Error.Message != "" {
		return "", TokenUsage{}, "", fmt.Errorf("LOCAL_API_ERROR: %s", resp.Error.Message)
	}
	if len(resp.Choices) == 0 {
		return "", TokenUsage{}, "", fmt.Errorf("LOCAL_EMPTY_CHOICES")
	}
	ch := resp.Choices[0]
	text, inlineThinkChars := stripThinkBlocks(ch.Message.Content)
	if text == "" {
		return "", TokenUsage{}, ch.FinishReason, fmt.Errorf("LOCAL_EMPTY_CONTENT (finish_reason=%q)", ch.FinishReason)
	}

	var u TokenUsage
	u.ReasoningChars = len(ch.Message.ReasoningContent) + inlineThinkChars
	if resp.Usage != nil {
		cached := 0
		if resp.Usage.PromptTokensDetails != nil {
			cached = resp.Usage.PromptTokensDetails.CachedTokens
		}
		uncached := resp.Usage.PromptTokens - cached
		if uncached < 0 {
			uncached = 0
		}
		u.InputTokens = uncached
		u.CacheReadTokens = cached
		u.OutputTokens = resp.Usage.CompletionTokens
		if resp.Usage.CompletionTokensDetails != nil {
			u.ReasoningTokens = resp.Usage.CompletionTokensDetails.ReasoningTokens
		}
		u.Parsed = true
	}
	return text, u, ch.FinishReason, nil
}

// ExecuteLocal sends one serialized chat-completion request to a local
// OpenAI-compatible HTTP endpoint using Go stdlib net/http.
func ExecuteLocal(ctx context.Context, endpoint, model, systemPrompt, userPrompt string, disableThinking bool, timeout time.Duration) (ExecResult, TokenUsage, error) {
	if strings.TrimSpace(endpoint) == "" {
		endpoint = DefaultLocalURL
	}
	if timeout <= 0 {
		timeout = 10 * time.Minute
	}

	localExecMu.Lock()
	defer localExecMu.Unlock()

	reqBody := openAIChatRequest{
		Model: model,
		Messages: []openAIChatMessage{
			{Role: "system", Content: systemPrompt},
			{Role: "user", Content: userPrompt},
		},
		MaxTokens: 8192,
	}
	if disableThinking {
		reqBody.ChatTemplateKwargs = map[string]any{"enable_thinking": false}
	}
	payload, err := json.Marshal(reqBody)
	if err != nil {
		return ExecResult{}, TokenUsage{}, err
	}

	runCtx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	httpReq, err := http.NewRequestWithContext(runCtx, http.MethodPost, endpoint, bytes.NewReader(payload))
	if err != nil {
		return ExecResult{}, TokenUsage{}, err
	}
	httpReq.Header.Set("Content-Type", "application/json")

	client := &http.Client{}
	start := time.Now()
	httpResp, err := client.Do(httpReq)
	if err != nil {
		elapsed := time.Since(start).Milliseconds()
		return ExecResult{ExitCode: -1, DurationMs: elapsed}, TokenUsage{}, fmt.Errorf("LOCAL_HTTP_FAILED: %w", err)
	}
	defer httpResp.Body.Close()

	bodyBytes, readErr := io.ReadAll(io.LimitReader(httpResp.Body, 16*1024*1024))
	elapsed := time.Since(start).Milliseconds()
	if readErr != nil {
		return ExecResult{ExitCode: -1, DurationMs: elapsed}, TokenUsage{}, fmt.Errorf("LOCAL_READ_FAILED: %w", readErr)
	}

	res := ExecResult{
		ExitCode:   0,
		DurationMs: elapsed,
		Stdout:     string(bodyBytes),
	}
	if httpResp.StatusCode < 200 || httpResp.StatusCode >= 300 {
		res.ExitCode = httpResp.StatusCode
		return res, TokenUsage{}, fmt.Errorf("LOCAL_HTTP_STATUS_%d: %s", httpResp.StatusCode, strings.TrimSpace(string(bodyBytes)))
	}

	text, usage, finishReason, err := ParseOpenAICompatResponse(res.Stdout)
	if err != nil {
		res.ExitCode = 1
		return res, usage, err
	}
	res.OutputText = text
	if finishReason == "length" {
		res.Stderr = "WARN: finish_reason=length (output may be truncated)"
	}
	return res, usage, nil
}
