package main

import (
	"encoding/json"
	"fmt"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func checkTool() map[string]any {
	return map[string]any{"name": "aevrix_check", "description": "Statically validate source and inspect required permissions without executing it", "inputSchema": map[string]any{"type": "object", "properties": map[string]any{"code": map[string]any{"type": "string", "maxLength": core.MaxBytes}}, "required": []string{"code"}, "additionalProperties": false}}
}
func staticCheck(raw json.RawMessage) (map[string]any, error) {
	var p map[string]json.RawMessage
	if json.Unmarshal(raw, &p) != nil || p == nil {
		return nil, fmt.Errorf("invalid check")
	}
	var args map[string]json.RawMessage
	if json.Unmarshal(p["arguments"], &args) != nil || len(args) != 1 {
		return nil, fmt.Errorf("invalid check")
	}
	var code *string
	if json.Unmarshal(args["code"], &code) != nil || code == nil || len(*code) > core.MaxBytes {
		return nil, fmt.Errorf("invalid check")
	}
	info, err := core.Check(*code)
	var out string
	if err != nil {
		out = err.Error()
		if len(out) > 1024 {
			out = out[:1024]
		}
	} else {
		b, e := json.Marshal(struct {
			core.Analysis
			Limits core.Limits `json:"limits"`
		}{info, core.DefaultLimits(core.MaxSteps)})
		if e != nil {
			return nil, e
		}
		out = string(b)
	}
	return map[string]any{"content": []any{map[string]any{"type": "text", "text": out}}, "isError": err != nil}, nil
}
