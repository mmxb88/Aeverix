package core

import "fmt"

// Count is evaluated once; zero is valid. Negative and excessive counts fail.
func repeatCount(v any) (int, error) {
	n, ok := v.(int64)
	if !ok {
		return 0, fmt.Errorf("repeat needs integer")
	}
	if n < 0 || n > MaxRepeat {
		return 0, fmt.Errorf("repeat count limit")
	}
	return int(n), nil
}
