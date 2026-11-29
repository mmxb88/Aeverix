package core

import (
	"errors"
	"testing"
)

func TestPermissions(t *testing.T) {
	for _, src := range []string{`emit 1;`, `if false {emit 1;}`, `fn f()->int {emit 1; return 2;}`, `if true {if false {emit 1;}}`, `fn f()->int {if false {emit 1;} return 1;} let a=f();`} {
		if e := Authorize(src, Permissions{}); !errors.Is(e, ErrPermission) {
			t.Fatalf("denied %q: %v", src, e)
		}
		if e := Authorize(src, Permissions{AllowEmit: true}); e != nil {
			t.Fatal(e)
		}
	}
	for _, src := range []string{`let a=1;`, `assert false;`, `let x="emit 1;";`, `// emit 1;
let x=1;`, `fn f(a:int):int = a+1; let x=f(1);`} {
		if e := Authorize(src, Permissions{}); e != nil {
			t.Fatal(src, e)
		}
	}
	if e := Authorize(`if false {emit 1;`, Permissions{AllowEmit: true}); e == nil {
		t.Fatal("malformed source accepted")
	}
}
