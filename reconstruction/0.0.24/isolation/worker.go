// Package isolation runs the reconstructed language in a bounded Linux child.
// It is not a general-purpose security sandbox: no filesystem/network namespace.
package isolation

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"runtime"
	"strings"
	"time"

	"github.com/mmxb88/Aeverix/reconstruction/core"
)

const (
	WorkerArg       = "--aevrix-internal-worker"
	MaxAddressSpace = 2 * 1024 * 1024 * 1024
	CPUSeconds      = 1
	WallTime        = 2 * time.Second
	maxWire         = 6*core.MaxBytes + 4096
)

var ErrUnavailable = errors.New("isolated execution unavailable")
var ErrLimit = errors.New("isolated worker failed or exceeded a resource limit")
var slots = make(chan struct{}, 1)

type request struct {
	Code   []byte
	Limits core.Limits
	Engine string
	Policy core.Permissions
}
type reply struct {
	Output []byte
	Steps  int
	Error  string
}

type capped struct {
	buf   bytes.Buffer
	limit int
}

func (b *capped) Write(p []byte) (int, error) {
	if len(p) > b.limit-b.buf.Len() {
		return 0, ErrLimit
	}
	return b.buf.Write(p)
}

// Run executes only the known current executable in a new worker. It fails
// closed on unsupported platforms or if prlimit cannot start the worker.
func Run(ctx context.Context, code string, budget int, engine string) (core.Result, error) {
	return RunAuthorized(ctx, code, budget, engine, core.Permissions{AllowEmit: true})
}

// RunAuthorized transports host permission to the worker, which rechecks it.
func RunAuthorized(ctx context.Context, code string, budget int, engine string, policy core.Permissions) (core.Result, error) {
	return RunAuthorizedWithLimits(ctx, code, core.DefaultLimits(budget), engine, policy)
}
func RunAuthorizedWithLimits(ctx context.Context, code string, limits core.Limits, engine string, policy core.Permissions) (core.Result, error) {
	if ctx == nil {
		return core.Result{}, errors.New("nil context")
	}
	if e := ctx.Err(); e != nil {
		return core.Result{}, e
	}
	if len(code) > core.MaxBytes || limits.Validate() != nil || (engine != "reference" && engine != "bytecode") {
		return core.Result{}, errors.New("invalid isolated request")
	}
	if e := core.Authorize(code, policy); e != nil {
		return core.Result{}, e
	}
	if runtime.GOOS != "linux" || runtime.GOARCH != "amd64" {
		return core.Result{}, ErrUnavailable
	}
	select {
	case slots <- struct{}{}:
		defer func() { <-slots }()
	default:
		return core.Result{}, errors.New("isolated worker busy")
	}
	exe, e := os.Executable()
	if e != nil {
		return core.Result{}, ErrUnavailable
	}
	wire, e := json.Marshal(request{[]byte(code), limits, engine, policy})
	if e != nil {
		return core.Result{}, ErrLimit
	}
	out, e := runBounded(ctx, exe, []string{WorkerArg}, wire)
	if err := ctx.Err(); err != nil {
		return core.Result{}, err
	}
	if e != nil {
		return core.Result{}, e
	}
	var r reply
	dec := json.NewDecoder(bytes.NewReader(out))
	dec.DisallowUnknownFields()
	if dec.Decode(&r) != nil || dec.Decode(new(any)) != io.EOF || len(r.Output) > limits.OutputBytes || r.Steps < 0 || r.Steps > limits.Fuel || len(r.Error) > 1024 {
		return core.Result{}, ErrLimit
	}
	if r.Error != "" {
		return core.Result{}, errors.New(r.Error)
	}
	if err := ctx.Err(); err != nil {
		return core.Result{}, err
	}
	return core.Result{Output: string(r.Output), Steps: r.Steps}, nil
}

// runBounded is private; production callers always supply the current executable
// and fixed internal worker argument. Tests may use independent OS probes.
func runBounded(ctx context.Context, exe string, args []string, wire []byte) ([]byte, error) {
	ctx, cancel := context.WithTimeout(ctx, WallTime)
	defer cancel()
	argv := []string{fmt.Sprintf("--as=%d:%d", MaxAddressSpace, MaxAddressSpace), "--cpu=1:1", "--core=0:0", "--nofile=64:64", "--", exe}
	argv = append(argv, args...)
	cmd := exec.CommandContext(ctx, "/usr/bin/prlimit", argv...)
	cmd.Env = []string{"GOMAXPROCS=1", "GOMEMLIMIT=64MiB", "GOTRACEBACK=none"}
	cmd.Stdin = bytes.NewReader(wire)
	out := &capped{limit: maxWire}
	cmd.Stdout = out
	cmd.Stderr = io.Discard
	cmd.WaitDelay = 100 * time.Millisecond
	if e := cmd.Run(); e != nil || ctx.Err() != nil {
		return nil, ErrLimit
	}
	return out.buf.Bytes(), nil
}

// Serve is the fixed child protocol, not a general command runner.
func Serve(in io.Reader, out io.Writer) error {
	// Check inherited kernel limits before accepting any user code.
	if !limitsInstalled() {
		return ErrUnavailable
	}
	data, e := io.ReadAll(io.LimitReader(in, maxWire+1))
	if e != nil || len(data) > maxWire {
		return ErrLimit
	}
	var q request
	dec := json.NewDecoder(bytes.NewReader(data))
	dec.DisallowUnknownFields()
	if dec.Decode(&q) != nil || dec.Decode(new(any)) != io.EOF || len(q.Code) > core.MaxBytes || q.Limits.Validate() != nil {
		return ErrLimit
	}
	var r core.Result
	if e = core.Authorize(string(q.Code), q.Policy); e == nil {
		switch q.Engine {
		case "reference":
			r, e = core.RunWithLimits(string(q.Code), q.Limits)
		case "bytecode":
			r, e = core.RunBytecodeWithLimits(string(q.Code), q.Limits)
		default:
			return ErrLimit
		}
	}
	ans := reply{Output: []byte(r.Output), Steps: r.Steps}
	if e != nil {
		ans.Output = nil
		ans.Steps = 0
		ans.Error = e.Error()
		if len(ans.Error) > 1024 {
			ans.Error = strings.ToValidUTF8(ans.Error[:1020], "?")
		}
	}
	return json.NewEncoder(out).Encode(ans)
}
