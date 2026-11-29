package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"github.com/mmxb88/Aeverix/reconstruction/core"
	"github.com/mmxb88/Aeverix/reconstruction/core/isolation"
	"io"
	"os"
	"os/signal"
)

func run() error {
	stdin := flag.Bool("stdin", false, "read one source program from standard input")
	check := flag.Bool("check", false, "statically validate and report JSON without execution")
	diagnose := flag.Bool("diagnose", false, "static JSON diagnostics and verified suggested edit")
	structured := flag.Bool("json", false, "emit typed JSON results (direct engines only)")
	plan := flag.Bool("plan", false, "report the automatic engine choice as JSON without execution")
	trace := flag.Bool("trace", false, "emit bounded JSON execution trace (direct engines only)")
	allowEmit := flag.Bool("allow-emit", false, "authorize language output")
	strict := flag.Bool("strict", false, "statically validate before running")
	version := flag.Bool("version", false, "version")
	limitFlags := core.BindLimits(flag.CommandLine)
	backend := flag.String("engine", "reference", "reference, bytecode, auto, isolated-reference, or isolated-bytecode")
	timeout := flag.Int("timeout-ms", 0, "execution deadline in milliseconds (0 disables)")
	flag.Parse()
	if *plan && (*backend != "auto" || *check || *diagnose || *structured || *trace || *version || *strict) {
		return fmt.Errorf("-plan requires -engine auto and no other mode")
	}
	if *structured && (*check || *diagnose || *trace || *version || (*backend != "reference" && *backend != "bytecode" && *backend != "auto")) {
		return fmt.Errorf("-json requires direct execution and is exclusive of other output modes")
	}
	if *diagnose && (*check || *trace || *strict || *version) {
		return fmt.Errorf("-diagnose is a separate static mode")
	}
	if *trace && (*check || *version || (*backend != "reference" && *backend != "bytecode" && *backend != "auto")) {
		return fmt.Errorf("-trace requires direct execution")
	}
	if *timeout < 0 || *timeout > core.MaxTimeoutMS {
		return fmt.Errorf("invalid timeout")
	}
	limits, err := limitFlags.Resolve()
	if err != nil {
		return err
	}
	if *version {
		fmt.Println("AEVRIX reconstruction 0.0.28 (not original)")
		return nil
	}
	var input io.Reader = os.Stdin
	if *stdin {
		if flag.NArg() != 0 {
			return fmt.Errorf("-stdin accepts no file")
		}
	} else {
		if flag.NArg() != 1 {
			return fmt.Errorf("one .aev file required")
		}
		f, err := os.Open(flag.Arg(0))
		if err != nil {
			return err
		}
		defer f.Close()
		input = f
	}
	b, e := io.ReadAll(io.LimitReader(input, core.MaxBytes+1))
	if e != nil {
		return e
	}
	base, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()
	ctx, cancel := core.ExecutionContext(base, *timeout)
	defer cancel()
	if *diagnose {
		report := core.Diagnose(string(b))
		if e := ctx.Err(); e != nil {
			return e
		}
		if e := json.NewEncoder(os.Stdout).Encode(report); e != nil {
			return e
		}
		if report.Status != "ok" {
			return fmt.Errorf("static diagnostic: %s", report.Diagnostics[0].Code)
		}
		return nil
	}
	if *check || *strict {
		analysis, err := core.Check(string(b))
		if err != nil {
			return err
		}
		if *check {
			if e := ctx.Err(); e != nil {
				return e
			}
			return json.NewEncoder(os.Stdout).Encode(struct {
				core.Analysis
				Limits core.Limits `json:"limits"`
			}{analysis, limits})
		}
	}
	policy := core.Permissions{AllowEmit: *allowEmit}
	if *plan {
		p, err := core.PlanEngine(ctx, string(b), limits, policy)
		if err != nil {
			return err
		}
		return json.NewEncoder(os.Stdout).Encode(p)
	}
	if *structured {
		report, err := core.RunStructuredContext(ctx, string(b), limits, policy, *backend)
		if e := json.NewEncoder(os.Stdout).Encode(report); e != nil {
			return e
		}
		if err != nil {
			return fmt.Errorf("structured: %s", report.Error)
		}
		return nil
	}
	if *trace {
		report, err := core.RunTraceContext(ctx, string(b), limits, policy, *backend)
		if e := json.NewEncoder(os.Stdout).Encode(report); e != nil {
			return e
		}
		if err != nil {
			return fmt.Errorf("trace: %s", report.Error)
		}
		return nil
	}
	if *backend != "auto" {
		if e = core.Authorize(string(b), policy); e != nil {
			return e
		}
	}
	var r core.Result
	switch *backend {
	case "auto":
		r, e = core.RunAutoContext(ctx, string(b), limits, policy, nil)
	case "reference":
		r, e = core.RunContext(ctx, string(b), limits)
	case "bytecode":
		r, e = core.RunBytecodeContext(ctx, string(b), limits)
	case "isolated-reference":
		r, e = isolation.RunAuthorizedWithLimits(ctx, string(b), limits, "reference", policy)
	case "isolated-bytecode":
		r, e = isolation.RunAuthorizedWithLimits(ctx, string(b), limits, "bytecode", policy)
	default:
		return fmt.Errorf("unknown engine")
	}
	if e != nil {
		return e
	}
	if e := ctx.Err(); e != nil {
		return e
	}
	fmt.Print(r.Output)
	return nil
}
func main() {
	if len(os.Args) == 2 && os.Args[1] == isolation.WorkerArg {
		if isolation.Serve(os.Stdin, os.Stdout) != nil {
			os.Exit(1)
		}
		return
	}
	if e := run(); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
