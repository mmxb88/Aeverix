package core

import (
	"bytes"
	"testing"
)

func TestDirectWASMCompile(t *testing.T) {
	src := "let x=3; repeat x { emit x*2; }"
	a, e := GenerateDirectWASM(src, DefaultLimits(MaxSteps), Permissions{AllowEmit: true})
	if e != nil {
		t.Fatal(e)
	}
	b, e := GenerateDirectWASM(src, DefaultLimits(MaxSteps), Permissions{AllowEmit: true})
	if e != nil || !bytes.Equal(a, b) {
		t.Fatal("nondeterministic", e)
	}
	if !bytes.HasPrefix(a, []byte{0, 97, 115, 109, 1, 0, 0, 0}) || len(a) > MaxDirectWASMBytes {
		t.Fatal("invalid envelope")
	}
	for _, src := range []string{"emit 1;", "if false {emit 1;}"} {
		if a, e := GenerateDirectWASM(src, DefaultLimits(MaxSteps), Permissions{}); e == nil || a != nil {
			t.Fatal("permission refusal", src)
		}
	}
	for _, src := range []string{"emit \"x\";", "emit ints(1);", "fn f(x:int):int=x; emit f(1);", "emit 1+true;", "emit 1"} {
		if a, e := GenerateDirectWASM(src, DefaultLimits(MaxSteps), Permissions{AllowEmit: true}); e == nil || a != nil {
			t.Fatal("unsupported input", src)
		}
	}
}
