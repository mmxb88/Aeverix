package main

import (
	"context"
	"flag"
	"fmt"
	"github.com/mmxb88/Aeverix/reconstruction/core"
	"github.com/mmxb88/Aeverix/reconstruction/core/isolation"
	"io"
	"os"
)

func run() error {
	check := flag.Bool("check", false, "check by bounded execution (no output)")
	version := flag.Bool("version", false, "version")
	budget := flag.Int("budget", core.MaxSteps, "instruction budget")
	backend := flag.String("engine", "reference", "reference, bytecode, isolated-reference, or isolated-bytecode")
	flag.Parse()
	if *version {
		fmt.Println("AEVRIX reconstruction 0.0.11 (not original)")
		return nil
	}
	if flag.NArg() != 1 {
		return fmt.Errorf("one .aev file required")
	}
	f, e := os.Open(flag.Arg(0))
	if e != nil {
		return e
	}
	defer f.Close()
	b, e := io.ReadAll(io.LimitReader(f, core.MaxBytes+1))
	if e != nil {
		return e
	}
	var r core.Result
	switch *backend {
	case "reference":
		r, e = core.Run(string(b), *budget)
	case "bytecode":
		r, e = core.RunBytecode(string(b), *budget)
	case "isolated-reference":
		r, e = isolation.Run(context.Background(), string(b), *budget, "reference")
	case "isolated-bytecode":
		r, e = isolation.Run(context.Background(), string(b), *budget, "bytecode")
	default:
		return fmt.Errorf("unknown engine")
	}
	if e != nil {
		return e
	}
	if !*check {
		fmt.Print(r.Output)
	}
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
