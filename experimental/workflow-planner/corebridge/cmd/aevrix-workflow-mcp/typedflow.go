package main

import (
	"context"
	"encoding/json"
	"time"

	"github.com/mmxb88/Aeverix/experimental/workflow-planner/corebridge"
)

func (s *session) callTyped(q request) *response {
	r := &response{JSONRPC: "2.0", ID: q.ID}
	ps, valid := decodeFlow(q.Params, typedTool)
	if !valid {
		r.Error = &rpcError{-32602, "Invalid typed workflow arguments"}
		return r
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	x, err := corebridge.ExecuteTyped(s.dispatchContext(ctx), ps, s.policyForBoundCall())
	if err != nil {
		r.Result = map[string]any{"content": []any{map[string]any{"type": "text", "text": "Typed workflow rejected or execution failed"}}, "isError": true}
		return r
	}
	data := map[string]any{"waves": x.Plan.Waves, "declared_fuel": x.Plan.TotalFuel, "values": x.Values}
	b, err := json.Marshal(data)
	if err != nil {
		r.Error = &rpcError{-32603, "Internal error"}
		return r
	}
	r.Result = map[string]any{"content": []any{map[string]any{"type": "text", "text": string(b)}}, "structuredContent": data, "isError": false}
	return r
}
