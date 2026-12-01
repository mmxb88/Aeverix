// Minimal stdio MCP adapter for the reconstructed interpreter. No network or host tools.
package main

import (
	"bufio"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"github.com/mmxb88/Aeverix/reconstruction/core"
	"github.com/mmxb88/Aeverix/reconstruction/core/isolation"
	"io"
	"os"
)

const maxMessage = 6*core.MaxBytes + 4096
const protocol = "2025-11-25"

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
	policy             core.Permissions
	initialized, ready bool
	cache              core.Cache
	scheduler          *core.Scheduler
}

func (s *session) handle(line []byte) *response {
	var q request
	null := json.RawMessage("null")
	fail := func(id json.RawMessage, code int, msg string) *response {
		if len(id) == 0 {
			id = null
		}
		return &response{JSONRPC: "2.0", ID: id, Error: &rpcError{code, msg}}
	}
	if len(line) > maxMessage || !json.Valid(line) || !validUnicode(line) {
		return fail(null, -32700, "Parse error")
	}
	if !strictJSON(line) {
		return fail(null, -32600, "Invalid Request")
	}
	if _, valid := object(line, "jsonrpc", "id", "method", "params"); !valid || json.Unmarshal(line, &q) != nil {
		return fail(null, -32600, "Invalid Request")
	}
	if q.JSONRPC != "2.0" || q.Method == "" {
		return fail(null, -32600, "Invalid Request")
	}
	if !validID(q.ID) {
		return fail(null, -32600, "Invalid ID")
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
		if json.Unmarshal(q.Params, &p) != nil || p.ProtocolVersion == "" || s.initialized {
			return fail(q.ID, -32602, "Invalid initialize")
		}
		v := p.ProtocolVersion
		if v != "2025-06-18" && v != protocol {
			v = protocol
		}
		s.initialized = true
		return ok(map[string]any{"protocolVersion": v, "capabilities": map[string]any{"tools": map[string]any{}}, "serverInfo": map[string]any{"name": "aevrix-reconstruction", "version": "0.0.29"}})
	case "ping":
		return ok(map[string]any{})
	}
	if !s.ready {
		return fail(q.ID, -32002, "Server not initialized")
	}
	switch q.Method {
	case "tools/list":
		return ok(map[string]any{"tools": []any{map[string]any{"name": "aevrix_run", "description": "Execute bounded reconstructed AEVRIX subset; no host access", "inputSchema": map[string]any{"type": "object", "properties": map[string]any{"code": map[string]any{"type": "string", "maxLength": core.MaxBytes}, "budget": map[string]any{"type": "integer", "minimum": 1, "maximum": core.MaxSteps}, "output_bytes": map[string]any{"type": "integer", "minimum": 0, "maximum": core.MaxBytes}, "list_elements": map[string]any{"type": "integer", "minimum": 0, "maximum": core.MaxListElements}, "timeout_ms": map[string]any{"type": "integer", "minimum": 1, "maximum": core.MaxMCPTimeoutMS}, "engine": map[string]any{"type": "string", "enum": []string{"reference", "bytecode", "auto", "isolated-reference", "isolated-bytecode"}}, "format": map[string]any{"type": "string", "enum": []string{"text", "structured"}, "default": "text", "description": "Structured output is available for direct engines only"}}, "required": []string{"code"}, "additionalProperties": false}}, batchTool(), checkTool()}})
	case "tools/call":
		var name struct {
			Name string `json:"name"`
		}
		if json.Unmarshal(q.Params, &name) == nil && name.Name == "aevrix_check" {
			result, e := staticCheck(q.Params)
			if e != nil {
				return fail(q.ID, -32602, "Invalid check arguments")
			}
			return ok(result)
		}
		if json.Unmarshal(q.Params, &name) == nil && name.Name == "aevrix_batch" {
			result, e := s.batch(q.Params)
			if e != nil {
				return fail(q.ID, -32602, "Invalid batch arguments")
			}
			return ok(result)
		}
		var p struct {
			Name      string `json:"name"`
			Arguments struct {
				Code         *string `json:"code"`
				Budget       *int    `json:"budget"`
				OutputBytes  *int    `json:"output_bytes"`
				ListElements *int    `json:"list_elements"`
				TimeoutMS    *int    `json:"timeout_ms"`
				Engine       string  `json:"engine"`
				Format       string  `json:"format"`
			} `json:"arguments"`
		}
		if !validCall(q.Params) || json.Unmarshal(q.Params, &p) != nil || p.Name != "aevrix_run" || p.Arguments.Code == nil {
			return fail(q.ID, -32602, "Invalid tool arguments")
		}
		budget := core.MaxSteps
		if p.Arguments.Budget != nil {
			budget = *p.Arguments.Budget
		}
		limits := core.DefaultLimits(budget)
		if p.Arguments.OutputBytes != nil {
			limits.OutputBytes = *p.Arguments.OutputBytes
		}
		if p.Arguments.ListElements != nil {
			limits.ListElements = *p.Arguments.ListElements
		}
		timeout := core.MaxMCPTimeoutMS
		if p.Arguments.TimeoutMS != nil {
			timeout = *p.Arguments.TimeoutMS
		}
		ctx, cancel := core.ExecutionContext(context.Background(), timeout)
		defer cancel()
		if p.Arguments.Format == "structured" {
			engine := p.Arguments.Engine
			if engine == "" {
				engine = "reference"
			}
			if engine != "reference" && engine != "bytecode" && engine != "auto" {
				return fail(q.ID, -32602, "Structured format requires a direct engine")
			}
			report, err := core.RunStructuredContext(ctx, *p.Arguments.Code, limits, s.policy, engine)
			b, marshalErr := json.Marshal(report)
			if marshalErr != nil {
				return fail(q.ID, -32603, "Internal error")
			}
			return ok(map[string]any{"content": []any{map[string]any{"type": "text", "text": string(b)}}, "structuredContent": report, "isError": err != nil})
		}
		var r core.Result
		var e error
		if p.Arguments.Engine == "auto" {
			r, e = core.RunAutoContext(ctx, *p.Arguments.Code, limits, s.policy, &s.cache)
		} else if e = core.Authorize(*p.Arguments.Code, s.policy); e == nil {
			switch p.Arguments.Engine {
			case "", "reference":
				r, e = core.RunContext(ctx, *p.Arguments.Code, limits)
			case "bytecode":
				r, e = s.cache.RunContext(ctx, *p.Arguments.Code, limits)
			case "isolated-reference":
				r, e = isolation.RunAuthorizedWithLimits(ctx, *p.Arguments.Code, limits, "reference", s.policy)
			case "isolated-bytecode":
				r, e = isolation.RunAuthorizedWithLimits(ctx, *p.Arguments.Code, limits, "bytecode", s.policy)
			default:
				return fail(q.ID, -32602, "Invalid engine")
			}
		}
		out := r.Output
		if e != nil {
			out = e.Error()
			if len(out) > 1024 {
				out = out[:1024]
			}
		}
		return ok(map[string]any{"content": []any{map[string]any{"type": "text", "text": out}}, "isError": e != nil})
	default:
		return fail(q.ID, -32601, "Method not found")
	}
}

// Match the advertised schema before evaluating any program. JSON null is not
// a value for the optional integer or string, and unknown argument keys fail.
func validCall(raw json.RawMessage) bool {
	var p map[string]json.RawMessage
	if json.Unmarshal(raw, &p) != nil || p == nil {
		return false
	}
	var args map[string]json.RawMessage
	if json.Unmarshal(p["arguments"], &args) != nil || args == nil {
		return false
	}
	for k, v := range args {
		switch k {
		case "code":
			var x *string
			if json.Unmarshal(v, &x) != nil || x == nil || len(*x) > core.MaxBytes {
				return false
			}
		case "timeout_ms":
			if !validTimeout(v) {
				return false
			}
		case "budget":
			var x *int
			if json.Unmarshal(v, &x) != nil || x == nil || *x < 1 || *x > core.MaxSteps {
				return false
			}
		case "output_bytes", "list_elements":
			var x *int
			cap := core.MaxBytes
			if k == "list_elements" {
				cap = core.MaxListElements
			}
			if json.Unmarshal(v, &x) != nil || x == nil || *x < 0 || *x > cap {
				return false
			}
		case "format":
			var x *string
			if json.Unmarshal(v, &x) != nil || x == nil || (*x != "text" && *x != "structured") {
				return false
			}
		case "engine":
			var x *string
			if json.Unmarshal(v, &x) != nil || x == nil {
				return false
			}
			switch *x {
			case "reference", "bytecode", "auto", "isolated-reference", "isolated-bytecode":
			default:
				return false
			}
		default:
			return false
		}
	}
	_, ok := args["code"]
	return ok
}

func serve(in io.Reader, out io.Writer) error {
	return serveWithPolicy(in, out, core.Permissions{})
}
func serveWithPolicy(in io.Reader, out io.Writer, policy core.Permissions) error {
	s := &session{policy: policy}
	defer s.close()
	scan := bufio.NewScanner(in)
	scan.Buffer(make([]byte, 4096), maxMessage)
	for scan.Scan() {
		if r := s.handle(scan.Bytes()); r != nil {
			b, e := json.Marshal(r)
			if e != nil {
				return e
			}
			if len(b)+1 > maxResponseBytes {
				b, e = json.Marshal(&response{JSONRPC: "2.0", ID: r.ID, Error: &rpcError{-32603, "Response limit"}})
				if e != nil {
					return e
				}
			}
			b = append(b, '\n')
			n, e := out.Write(b)
			if e != nil {
				return e
			}
			if n != len(b) {
				return io.ErrShortWrite
			}
		}
	}
	return scan.Err()
}
func main() {
	if len(os.Args) == 2 && os.Args[1] == isolation.WorkerArg {
		if isolation.Serve(os.Stdin, os.Stdout) != nil {
			os.Exit(1)
		}
		return
	}
	allowEmit := flag.Bool("allow-emit", false, "host authorization for language output")
	flag.Parse()
	if flag.NArg() != 0 {
		fmt.Fprintln(os.Stderr, "unexpected arguments")
		os.Exit(1)
	}
	if e := serveWithPolicy(os.Stdin, os.Stdout, core.Permissions{AllowEmit: *allowEmit}); e != nil {
		fmt.Fprintln(os.Stderr, "MCP transport failed")
		os.Exit(1)
	}
}
