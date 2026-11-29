// Command aevrix-wasi ports the reconstructed Go engines to WASI Preview 1.
// It is not a compiler from AEVRIX source to standalone WebAssembly modules.
package main

import (
	"flag"
	"fmt"
	"io"
	"os"

	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func run(args []string, in io.Reader, out io.Writer) error {
	flags := flag.NewFlagSet("aevrix-wasi", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	engine := flags.String("engine", "reference", "reference or bytecode")
	allowEmit := flags.Bool("allow-emit", false, "authorize language output")
	budget := flags.Int("budget", core.MaxSteps, "logical instruction budget")
	version := flags.Bool("version", false, "show version")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if flags.NArg() != 0 {
		return fmt.Errorf("source must be supplied on stdin")
	}
	if *version {
		_, err := fmt.Fprintln(out, "AEVRIX reconstruction 0.0.15 (WASI Preview 1)")
		return err
	}
	if *engine != "reference" && *engine != "bytecode" {
		return fmt.Errorf("unknown WASI engine")
	}
	if *budget < 1 || *budget > core.MaxSteps {
		return fmt.Errorf("invalid budget")
	}
	src, err := io.ReadAll(io.LimitReader(in, core.MaxBytes+1))
	if err != nil {
		return fmt.Errorf("source read failed: %w", err)
	}
	if err = core.Authorize(string(src), core.Permissions{AllowEmit: *allowEmit}); err != nil {
		return err
	}
	var result core.Result
	if *engine == "reference" {
		result, err = core.Run(string(src), *budget)
	} else {
		result, err = core.RunBytecode(string(src), *budget)
	}
	if err != nil {
		return err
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
