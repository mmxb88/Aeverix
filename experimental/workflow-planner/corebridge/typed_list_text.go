package corebridge

import "strings"

// The trusted native collector bounds lists to 256 decimal int64 strings.
// Compute the final size once and write directly, without an intermediate Join.
func typedIntsText(xs []string) string {
	switch len(xs) {
	case 0:
		return "[]\n"
	case 1:
		return "[" + xs[0] + "]\n"
	}
	n := 3 + 2*(len(xs)-1)
	for _, s := range xs {
		n += len(s)
	}
	var text strings.Builder
	text.Grow(n)
	text.WriteByte('[')
	for i, s := range xs {
		if i != 0 {
			text.WriteString(", ")
		}
		text.WriteString(s)
	}
	text.WriteString("]\n")
	return text.String()
}
