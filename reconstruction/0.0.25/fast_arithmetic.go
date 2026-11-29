package core

import (
	"fmt"
	"go/token"
	"math"
)

// Keep the big.Int reference path independent for differential tests.
func fastBinary(op token.Token, a, b any) (any, error) {
	if isList(a) || isList(b) {
		return nil, fmt.Errorf("unsupported expression or type")
	}
	if op == token.EQL {
		return a == b, nil
	}
	if op == token.NEQ {
		return a != b, nil
	}
	x, ok := a.(int64)
	y, ok2 := b.(int64)
	if !ok || !ok2 {
		return nil, fmt.Errorf("unsupported expression or type")
	}
	overflow := func() (any, error) { return nil, fmt.Errorf("integer overflow") }
	switch op {
	case token.LSS:
		return x < y, nil
	case token.LEQ:
		return x <= y, nil
	case token.GTR:
		return x > y, nil
	case token.GEQ:
		return x >= y, nil
	case token.ADD:
		z := x + y
		if (x^z)&(y^z) < 0 {
			return overflow()
		}
		return z, nil
	case token.SUB:
		z := x - y
		if (x^y)&(x^z) < 0 {
			return overflow()
		}
		return z, nil
	case token.MUL:
		if x == 0 || y == 0 {
			return int64(0), nil
		}
		if (x == math.MinInt64 && y == -1) || (y == math.MinInt64 && x == -1) {
			return overflow()
		}
		z := x * y
		if z/y != x {
			return overflow()
		}
		return z, nil
	case token.QUO, token.REM:
		if y == 0 {
			return nil, fmt.Errorf("division by zero")
		}
		if op == token.REM {
			return x % y, nil
		}
		if x == math.MinInt64 && y == -1 {
			return overflow()
		}
		return x / y, nil
	default:
		return nil, fmt.Errorf("unsupported expression or type")
	}
}
