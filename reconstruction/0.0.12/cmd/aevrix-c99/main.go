package main

import (
	"fmt"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
	"io"
	"os"
)

func run() error {
	if len(os.Args) != 2 {
		return fmt.Errorf("usage: aevrix-c99 source.aev (writes C99 to stdout)")
	}
	f, e := os.Open(os.Args[1])
	if e != nil {
		return e
	}
	defer f.Close()
	b, e := io.ReadAll(io.LimitReader(f, core.MaxBytes+1))
	if e != nil {
		return e
	}
	c, e := core.GenerateC99(string(b))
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
