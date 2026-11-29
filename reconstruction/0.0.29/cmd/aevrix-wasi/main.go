// Command aevrix-wasi ports the reconstructed Go engines to WASI Preview 1.
// It is not a compiler from AEVRIX source to standalone WebAssembly modules.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"

	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func run(args []string, in io.Reader, out io.Writer) error {
	flags := flag.NewFlagSet("aevrix-wasi", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	engine := flags.String("engine", "reference", "reference, bytecode, or auto")
	allowEmit := flags.Bool("allow-emit", false, "authorize language output")
	limitFlags := core.BindLimits(flags)
	version := flags.Bool("version", false, "show version")
	structured := flags.Bool("json", false, "emit typed JSON results")
	trace := flags.Bool("trace", false, "emit bounded JSON execution trace")
	timeout := flags.Int("timeout-ms", 0, "execution deadline in milliseconds (0 disables)")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if *timeout < 0 || *timeout > core.MaxTimeoutMS {
		return fmt.Errorf("invalid timeout")
	}
	if flags.NArg() != 0 {
		return fmt.Errorf("source must be supplied on stdin")
	}
	if *structured && (*trace || *version) {
		return fmt.Errorf("-json requires execution and is exclusive of -trace")
	}
	if *trace && *version {
		return fmt.Errorf("-trace requires execution")
	}
	if *version {
		_, err := fmt.Fprintln(out, "AEVRIX reconstruction 0.0.29 (WASI Preview 1)")
		return err
	}
	if *engine != "reference" && *engine != "bytecode" && *engine != "auto" {
		return fmt.Errorf("unknown WASI engine")
	}
	limits, err := limitFlags.Resolve()
	if err != nil {
		return err
	}
	src, err := io.ReadAll(io.LimitReader(in, core.MaxBytes+1))
	if err != nil {
		return fmt.Errorf("source read failed: %w", err)
	}
	ctx, cancel := core.ExecutionContext(context.Background(), *timeout)
	defer cancel()
	if *structured {
		report, err := core.RunStructuredContext(ctx, string(src), limits, core.Permissions{AllowEmit: *allowEmit}, *engine)
		if e := json.NewEncoder(out).Encode(report); e != nil {
			return e
		}
		if err != nil {
			return fmt.Errorf("structured: %s", report.Error)
		}
		return nil
	}
	if *trace {
		report, err := core.RunTraceContext(ctx, string(src), limits, core.Permissions{AllowEmit: *allowEmit}, *engine)
		if e := json.NewEncoder(out).Encode(report); e != nil {
			return e
		}
		if err != nil {
			return fmt.Errorf("trace: %s", report.Error)
		}
		return nil
	}
	policy := core.Permissions{AllowEmit: *allowEmit}
	if *engine != "auto" {
		if err = core.Authorize(string(src), policy); err != nil {
			return err
		}
	}
	var result core.Result
	if *engine == "auto" {
		result, err = core.RunAutoContext(ctx, string(src), limits, policy, nil)
	} else if *engine == "reference" {
		result, err = core.RunContext(ctx, string(src), limits)
	} else {
		result, err = core.RunBytecodeContext(ctx, string(src), limits)
	}
	if err != nil {
		return err
	}
	if e := ctx.Err(); e != nil {
		return e
	}
	_, err = io.WriteString(out, result.Output)
	return err
}

func main() {
	if err := run(os.Args[1:], os.Stdin, os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
