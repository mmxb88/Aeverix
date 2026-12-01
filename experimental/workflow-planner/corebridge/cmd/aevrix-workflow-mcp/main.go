// Experimental local MCP endpoint. Never grants host permissions from tool arguments.
package main

import (
	"bufio"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"time"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	"github.com/mmxb88/Aeverix/experimental/workflow-planner/corebridge"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

const maxMessage = 6*workflow.MaxWorkflowBytes + 65536
const protocol = "2025-11-25"
const toolName = "aevrix_workflow"

type request struct {
	JSONRPC string          `json:"jsonrpc"`
	ID      json.RawMessage `json:"id"`
	Method  string          `json:"method"`
	Params  json.RawMessage `json:"params"`
}
type response struct {
	JSONRPC string          `json:"jsonrpc"`
	ID      json.RawMessage `json:"id"`
	Result  any             `json:"result,omitempty"`
	Error   *rpcError       `json:"error,omitempty"`
}
type rpcError struct {
	Code    int    `json:"code"`
	Message string `json:"message"`
}
type session struct {
	policy             workflow.Policy
	resourceSample     func() core.ResourceSample
	adaptiveDispatch   bool
	boundCache         *core.BoundCache
	cachePressure      *cachePressure
	cacheSample        func() core.ResourceSample
	resourceWindow     *resourceWindow
	cacheSeen          uint64
	initialized, ready bool
}

func schema() map[string]any {
	strID := map[string]any{"type": "string", "minLength": 1, "maxLength": 64, "pattern": "^[A-Za-z][A-Za-z0-9_-]*$"}
	return map[string]any{"name": toolName, "description": "Experimental bounded AEVRIX workflow; dependencies order independent programs, not data transfer. Host controls permissions and aggregate limits.", "inputSchema": map[string]any{
		"type": "object", "additionalProperties": false, "required": []string{"tasks"},
		"properties": map[string]any{"tasks": map[string]any{"type": "array", "minItems": 1, "maxItems": workflow.MaxTasks, "items": map[string]any{
			"type": "object", "additionalProperties": false, "required": []string{"id", "code", "fuel", "depends_on"},
			"properties": map[string]any{"id": strID, "code": map[string]any{"type": "string", "minLength": 1, "maxLength": workflow.MaxProgramBytes}, "fuel": map[string]any{"type": "integer", "minimum": 1, "maximum": workflow.CoreMaxFuel}, "depends_on": map[string]any{"type": "array", "maxItems": workflow.MaxDependencies, "uniqueItems": true, "items": strID}},
		}}},
	}}
}

func decodePrograms(raw json.RawMessage) ([]workflow.Program, bool) {
	p, ok := object(raw, "name", "arguments", "_meta")
	var name string
	if !ok || json.Unmarshal(p["name"], &name) != nil || name != toolName {
		return nil, false
	}
	a, ok := object(p["arguments"], "tasks")
	var rows []json.RawMessage
	if !ok || json.Unmarshal(a["tasks"], &rows) != nil || len(rows) == 0 || len(rows) > workflow.MaxTasks {
		return nil, false
	}
	programs := make([]workflow.Program, len(rows))
	for i, raw := range rows {
		m, ok := object(raw, "id", "code", "fuel", "depends_on")
		var id, code *string
		var fuel *int
		var deps []*string
		if !ok || len(m) != 4 || json.Unmarshal(m["id"], &id) != nil || id == nil || len(*id) == 0 || len(*id) > 64 || json.Unmarshal(m["code"], &code) != nil || code == nil || len(*code) == 0 || len(*code) > workflow.MaxProgramBytes || json.Unmarshal(m["fuel"], &fuel) != nil || fuel == nil || *fuel < 1 || *fuel > workflow.CoreMaxFuel || json.Unmarshal(m["depends_on"], &deps) != nil || deps == nil || len(deps) > workflow.MaxDependencies {
			return nil, false
		}
		p := workflow.Program{Task: workflow.Task{ID: *id, Fuel: *fuel}, Code: *code}
		for _, d := range deps {
			if d == nil || len(*d) == 0 || len(*d) > 64 {
				return nil, false
			}
			p.DependsOn = append(p.DependsOn, *d)
		}
		programs[i] = p
	}
	return programs, true
}

func (s *session) handle(line []byte) *response {
	var q request
	fail := func(id json.RawMessage, code int, message string) *response {
		if len(id) == 0 {
			id = json.RawMessage("null")
		}
		return &response{JSONRPC: "2.0", ID: id, Error: &rpcError{code, message}}
	}
	if len(line) > maxMessage || !json.Valid(line) || !validUnicode(line) {
		return fail(nil, -32700, "Parse error")
	}
	if !strictJSON(line) {
		return fail(nil, -32600, "Invalid Request")
	}
	if _, ok := object(line, "jsonrpc", "id", "method", "params"); !ok || json.Unmarshal(line, &q) != nil || q.JSONRPC != "2.0" || q.Method == "" || !validID(q.ID) {
		return fail(nil, -32600, "Invalid Request")
	}
	if len(q.ID) == 0 {
		if q.Method == "notifications/initialized" && s.initialized && validParams(q.Method, q.Params) {
			s.ready = true
		}
		return nil
	}
	if !validParams(q.Method, q.Params) {
		return fail(q.ID, -32602, "Invalid params")
	}
	ok := func(v any) *response { return &response{JSONRPC: "2.0", ID: q.ID, Result: v} }
	switch q.Method {
	case "initialize":
		var p struct {
			ProtocolVersion string `json:"protocolVersion"`
		}
		if s.initialized || json.Unmarshal(q.Params, &p) != nil || p.ProtocolVersion == "" {
			return fail(q.ID, -32602, "Invalid initialize")
		}
		v := p.ProtocolVersion
		if v != "2025-06-18" && v != protocol {
			v = protocol
		}
		s.initialized = true
		return ok(map[string]any{"protocolVersion": v, "capabilities": map[string]any{"tools": map[string]any{}}, "serverInfo": map[string]any{"name": "aevrix-workflow-experimental", "version": "0.0.1"}})
	case "ping":
		return ok(map[string]any{})
	}
	if !s.ready {
		return fail(q.ID, -32002, "Server not initialized")
	}
	switch q.Method {
	case "tools/list":
		return ok(map[string]any{"tools": []any{schema(), dataSchema(), typedSchema(), recordSchema()}})
	case "tools/call":
		var target struct {
			Name string `json:"name"`
		}
		if json.Unmarshal(q.Params, &target) == nil {
			switch target.Name {
			case dataTool:
				return s.callData(q)
			case typedTool:
				return s.callTyped(q)
			case recordTool:
				return s.callRecords(q)
			}
		}
		ps, valid := decodePrograms(q.Params)
		if !valid {
			return fail(q.ID, -32602, "Invalid workflow arguments")
		}
		ctx, cancel := context.WithTimeout(context.Background(), time.Second)
		defer cancel()
		x, err := workflow.Execute(s.dispatchContext(ctx), ps, s.policyForCall(), corebridge.Backend{})
		if err != nil {
			return ok(map[string]any{"content": []any{map[string]any{"type": "text", "text": "Workflow rejected or execution failed"}}, "isError": true})
		}
		type item struct {
			ID     string `json:"id"`
			Output string `json:"output"`
			Steps  int    `json:"steps"`
		}
		results := make([]item, 0, len(ps))
		for _, wave := range x.Plan.Waves {
			for _, id := range wave {
				r := x.Results[id]
				results = append(results, item{id, r.Output, r.Steps})
			}
		}
		data := map[string]any{"waves": x.Plan.Waves, "declared_fuel": x.Plan.TotalFuel, "results": results}
		b, err := json.Marshal(data)
		if err != nil {
			return fail(q.ID, -32603, "Internal error")
		}
		return ok(map[string]any{"content": []any{map[string]any{"type": "text", "text": string(b)}}, "structuredContent": data, "isError": false})
	default:
		return fail(q.ID, -32601, "Method not found")
	}
}

func serve(in io.Reader, out io.Writer, policy workflow.Policy) error {
	return serveWithResources(in, out, policy, nil)
}

func serveWithResources(in io.Reader, out io.Writer, policy workflow.Policy, sample func() core.ResourceSample) error {
	return serveWithDispatch(in, out, policy, sample, false)
}

func serveWithDispatch(in io.Reader, out io.Writer, policy workflow.Policy, sample func() core.ResourceSample, adaptiveDispatch bool) error {
	return serveWithOptions(in, out, policy, sample, adaptiveDispatch, false)
}

func serveWithOptions(in io.Reader, out io.Writer, policy workflow.Policy, sample func() core.ResourceSample, adaptiveDispatch, boundCache bool) error {
	return serveWithCacheCapacity(in, out, policy, sample, adaptiveDispatch, boundCache, core.MaxCacheEntries)
}

func serveWithCacheCapacity(in io.Reader, out io.Writer, policy workflow.Policy, sample func() core.ResourceSample, adaptiveDispatch, boundCache bool, entries int) error {
	return serveWithCachePressure(in, out, policy, sample, adaptiveDispatch, boundCache, entries, nil)
}

func serveWithCachePressure(in io.Reader, out io.Writer, policy workflow.Policy, sample func() core.ResourceSample, adaptiveDispatch, boundCache bool, entries int, cacheSample func() core.ResourceSample) error {
	return serveWithResourceWindow(in, out, policy, sample, adaptiveDispatch, boundCache, entries, cacheSample, 0)
}

func serveWithResourceWindow(in io.Reader, out io.Writer, policy workflow.Policy, sample func() core.ResourceSample, adaptiveDispatch, boundCache bool, entries int, cacheSample func() core.ResourceSample, interval time.Duration) error {
	if interval < 0 || interval > maxResourceWindow || (interval > 0 && sample == nil && cacheSample == nil) {
		return fmt.Errorf("invalid resource sample interval")
	}
	if cacheSample != nil && !boundCache {
		return fmt.Errorf("adaptive cache requires bound-cache")
	}
	if entries < 0 || entries > core.MaxCacheEntries {
		return fmt.Errorf("invalid bound cache capacity")
	}
	if policy.Workers < 1 || policy.Workers > workflow.MaxWorkers || policy.Fuel < 1 || policy.Fuel > workflow.MaxTasks*workflow.CoreMaxFuel || policy.OutputBytes < 0 || policy.OutputBytes > workflow.MaxProgramBytes {
		return fmt.Errorf("invalid host policy")
	}
	s := &session{policy: policy, resourceSample: sample, adaptiveDispatch: adaptiveDispatch}
	if interval > 0 {
		sampler := sample
		if sampler == nil {
			sampler = cacheSample
		}
		s.resourceWindow = &resourceWindow{sample: sampler, now: time.Now, interval: interval}
		if sample != nil {
			s.resourceSample = s.resourceWindow.read
		}
		if cacheSample != nil {
			cacheSample = s.resourceWindow.read
		}
	}
	if boundCache {
		s.boundCache = &core.BoundCache{}
		if cacheSample != nil && entries > 0 {
			s.cachePressure = &cachePressure{ceiling: entries}
			s.cacheSample = cacheSample
			entries = 0
		}
		if err := s.boundCache.SetMaxEntries(entries); err != nil {
			return err
		}
	}
	scan := bufio.NewScanner(in)
	scan.Buffer(make([]byte, 4096), maxMessage)
	for scan.Scan() {
		if r := s.handle(scan.Bytes()); r != nil {
			b, err := json.Marshal(r)
			if err != nil {
				return err
			}
			if len(b)+1 > maxResponseBytes {
				return fmt.Errorf("response limit")
			}
			b = append(b, '\n')
			n, err := out.Write(b)
			if err != nil {
				return err
			}
			if n != len(b) {
				return io.ErrShortWrite
			}
		}
	}
	return scan.Err()
}

func main() {
	workers := flag.Int("workers", 1, "trusted host worker ceiling")
	adaptive := flag.Bool("adaptive-workers", false, "sample visible CPU/memory before each workflow; never exceed workers")
	dispatch := flag.Bool("adaptive-dispatch", false, "also resample at dispatch boundaries; experimental overhead")
	cache := flag.Bool("bound-cache", false, "reuse compiled typed/record programs within this trusted local session")
	entries := flag.Int("bound-cache-entries", core.MaxCacheEntries, "host retention ceiling (0-16, requires bound-cache)")
	pressure := flag.Bool("adaptive-cache", false, "adjust bound cache retention before typed/record calls; requires bound-cache")
	interval := flag.Duration("resource-sample-interval", 0, "optional shared resource observation reuse (0-100ms)")
	fuel := flag.Int("fuel", workflow.CoreMaxFuel, "trusted host aggregate logical fuel ceiling")
	output := flag.Int("output-bytes", workflow.MaxProgramBytes, "trusted host aggregate output ceiling")
	emit := flag.Bool("allow-emit", false, "trusted host authorization for output")
	flag.Parse()
	var sample func() core.ResourceSample
	if *adaptive || *dispatch {
		sample = core.SystemResources
	}
	var cacheSample func() core.ResourceSample
	if *pressure {
		cacheSample = core.SystemResources
	}
	if flag.NArg() != 0 || serveWithResourceWindow(os.Stdin, os.Stdout, workflow.Policy{Workers: *workers, Fuel: *fuel, OutputBytes: *output, AllowEmit: *emit}, sample, *dispatch, *cache, *entries, cacheSample, *interval) != nil {
		fmt.Fprintln(os.Stderr, "Workflow MCP transport failed")
		os.Exit(1)
	}
}
