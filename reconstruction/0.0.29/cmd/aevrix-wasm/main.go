package main

import (
	"flag"
	"fmt"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
	"io"
	"os"
)

func run() error {
	allow := flag.Bool("allow-emit", false, "authorize output in generated module")
	limitsFlags := core.BindLimits(flag.CommandLine)
	flag.Parse()
	limits, e := limitsFlags.Resolve()
	if e != nil {
		return e
	}
	if flag.NArg() != 1 {
		return fmt.Errorf("usage: aevrix-wasm [-allow-emit] source.aev (writes WASM to stdout)")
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
	m, e := core.GenerateDirectWASM(string(b), limits, core.Permissions{AllowEmit: *allow})
	if e != nil {
		return e
	}
	_, e = os.Stdout.Write(m)
	return e
}
func main() {
	if e := run(); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
