package main

import (
	"context"
	"encoding/json"
	"fmt"
	"github.com/mmxb88/Aeverix/reconstruction/core"
)

func batchTool() map[string]any {
	return map[string]any{"name": "aevrix_batch", "description": "Execute up to 16 independent bounded bytecode programs with FIFO dispatch and ordered results; no OS isolation", "inputSchema": map[string]any{"type": "object", "required": []string{"jobs"}, "additionalProperties": false, "properties": map[string]any{"timeout_ms": map[string]any{"type": "integer", "minimum": 1, "maximum": core.MaxMCPTimeoutMS}, "jobs": map[string]any{"type": "array", "minItems": 1, "maxItems": core.MaxBatchJobs, "items": map[string]any{"type": "object", "required": []string{"code"}, "additionalProperties": false, "properties": map[string]any{"code": map[string]any{"type": "string", "maxLength": core.MaxBytes}, "budget": map[string]any{"type": "integer", "minimum": 1, "maximum": core.MaxSteps}, "output_bytes": map[string]any{"type": "integer", "minimum": 0, "maximum": core.MaxBytes}, "list_elements": map[string]any{"type": "integer", "minimum": 0, "maximum": core.MaxListElements}}}}}}}
}
func parseBatch(raw json.RawMessage) ([]core.LimitedJob, error) {
	bad := fmt.Errorf("invalid batch arguments")
	var p map[string]json.RawMessage
	if json.Unmarshal(raw, &p) != nil {
		return nil, bad
	}
	var args map[string]json.RawMessage
	if json.Unmarshal(p["arguments"], &args) != nil || len(args) < 1 || len(args) > 2 {
		return nil, bad
	}
	for k, v := range args {
		if k != "jobs" && (k != "timeout_ms" || !validTimeout(v)) {
			return nil, bad
		}
	}
	var rows []map[string]json.RawMessage
	if json.Unmarshal(args["jobs"], &rows) != nil || len(rows) == 0 || len(rows) > core.MaxBatchJobs {
		return nil, bad
	}
	jobs := make([]core.LimitedJob, len(rows))
	total := 0
	for i, row := range rows {
		var code *string
		if json.Unmarshal(row["code"], &code) != nil || code == nil || len(*code) > core.MaxBytes {
			return nil, bad
		}
		limits := core.DefaultLimits(core.MaxSteps)
		for k, v := range row {
			switch k {
			case "code":
			case "budget":
				var b *int
				if json.Unmarshal(v, &b) != nil || b == nil || *b < 1 || *b > core.MaxSteps {
					return nil, bad
				}
				limits.Fuel = *b
			case "output_bytes", "list_elements":
				var b *int
				cap := core.MaxBytes
				if k == "list_elements" {
					cap = core.MaxListElements
				}
				if json.Unmarshal(v, &b) != nil || b == nil || *b < 0 || *b > cap {
					return nil, bad
				}
				if k == "output_bytes" {
					limits.OutputBytes = *b
				} else {
					limits.ListElements = *b
				}
			default:
				return nil, bad
			}
		}
		total += len(*code)
		jobs[i] = core.LimitedJob{Code: *code, Limits: limits}
	}
	if total > core.MaxBatchSourceBytes {
		return nil, bad
	}
	return jobs, nil
}
func (s *session) batch(raw json.RawMessage) (any, error) {
	jobs, e := parseBatch(raw)
	if e != nil {
		return nil, e
	}
	var p struct {
		Arguments struct {
			TimeoutMS *int `json:"timeout_ms"`
		} `json:"arguments"`
	}
	if json.Unmarshal(raw, &p) != nil {
		return nil, fmt.Errorf("invalid batch timeout")
	}
	timeout := core.MaxMCPTimeoutMS
	if p.Arguments.TimeoutMS != nil {
		timeout = *p.Arguments.TimeoutMS
	}
	ctx, cancel := core.ExecutionContext(context.Background(), timeout)
	defer cancel()
	if !s.policy.AllowEmit {
		for _, j := range jobs {
			if e := core.Authorize(j.Code, s.policy); e != nil {
				return map[string]any{"content": []any{map[string]any{"type": "text", "text": e.Error()}}, "isError": true}, nil
			}
		}
	}
	if s.scheduler == nil {
		s.scheduler, e = core.NewAdaptiveScheduler()
		if e != nil {
			return nil, e
		}
	}
	results, e := s.scheduler.RunBatchWithLimits(ctx, jobs)
	if e != nil {
		return map[string]any{"content": []any{map[string]any{"type": "text", "text": e.Error()}}, "isError": true}, nil
	}
	// Per-job errors are data; isError describes failure of the batch operation itself.
	// JSON text matches the existing MCP text transport; non-UTF8 bytes use base64.
	type row struct {
		Index    int    `json:"index"`
		Output   []byte `json:"output_base64"`
		Steps    int    `json:"steps"`
		Error    string `json:"error,omitempty"`
		Sequence uint64 `json:"sequence"`
	}
	out := make([]row, len(results))
	for i, r := range results {
		out[i] = row{i, []byte(r.Result.Output), r.Result.Steps, "", r.Sequence}
		if r.Err != nil {
			msg := r.Err.Error()
			if len(msg) > 1024 {
				msg = msg[:1024]
			}
			out[i].Error = msg
		}
	}
	b, e := json.Marshal(out)
	if e != nil {
		return nil, e
	}
	return map[string]any{"content": []any{map[string]any{"type": "text", "text": string(b)}}, "isError": false}, nil
}
func (s *session) close() {
	if s.scheduler != nil {
		s.scheduler.Close()
	}
}

func validTimeout(raw json.RawMessage) bool {
	var n *int
	return json.Unmarshal(raw, &n) == nil && n != nil && *n >= 1 && *n <= core.MaxMCPTimeoutMS
}
