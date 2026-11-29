package main

import (
	"flag"
	"fmt"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
	"io"
	"os"
)

func run() error {
	allowEmit := flag.Bool("allow-emit", false, "authorize output in generated executable")
	direct := flag.Bool("direct", false, "direct C99 integer/boolean subset (no interpreter)")
	limitFlags := core.BindLimits(flag.CommandLine)
	flag.Parse()
	limits, err := limitFlags.Resolve()
	if err != nil {
		return err
	}
	if flag.NArg() != 1 {
		return fmt.Errorf("usage: aevrix-c99 source.aev (writes C99 to stdout)")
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
	if e = core.Authorize(string(b), core.Permissions{AllowEmit: *allowEmit}); e != nil {
		return e
	}
	var c string
	if *direct {
		c, e = core.GenerateDirectC99(string(b), limits, core.Permissions{AllowEmit: *allowEmit})
	} else {
		c, e = core.GenerateC99WithLimits(string(b), limits)
	}
	if e != nil {
		return e
	}
	_, e = io.WriteString(os.Stdout, c)
	return e
}
func main() {
	if e := run(); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
