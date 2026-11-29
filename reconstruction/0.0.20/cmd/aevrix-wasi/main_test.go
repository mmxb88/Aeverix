package main

import (
	"bytes"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
	"strings"
	"testing"
)

func TestStdio(t *testing.T) {
	for _, engine := range []string{"reference", "bytecode"} {
		t.Run(engine, func(t *testing.T) {
			for _, c := range []struct {
				name, src, out string
				budget         string
				fail           bool
			}{
				{"factorial", `fn f(n:int)->int { if n<=1 {return 1;} return n*f(n-1); } emit f(6);`, "720\n", "1000", false},
				{"binary", `emit "\xff";`, "\xff\n", "100", false},
				{"atomic", `emit 1; emit 1/0;`, "", "100", true},
				{"budget", `emit 1+2;`, "", "2", true},
				{"oversize", strings.Repeat(" ", core.MaxBytes+1), "", "100", true},
			} {
				t.Run(c.name, func(t *testing.T) {
					var out bytes.Buffer
					err := run([]string{"-allow-emit", "-engine", engine, "-budget", c.budget}, strings.NewReader(c.src), &out)
					if (err != nil) != c.fail || out.String() != c.out {
						t.Fatalf("got %q, %v", out.String(), err)
					}
				})
			}
		})
	}
}
func TestInvalidFlags(t *testing.T) {
	for _, args := range [][]string{{"-engine", "isolated-bytecode"}, {"-budget", "0"}, {"-budget", "10001"}, {"-unknown"}, {"file.aev"}} {
		var out bytes.Buffer
		if err := run(args, strings.NewReader("emit 1;"), &out); err == nil || out.Len() != 0 {
			t.Fatalf("accepted %v", args)
		}
	}
}
