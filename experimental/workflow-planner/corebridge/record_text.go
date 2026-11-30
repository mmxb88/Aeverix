package corebridge

import (
	"strings"
	"unicode/utf8"

	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

// recordText preserves typedText's exact output but avoids allocating a
// temporary string for each field. Values come from the trusted collector.
func recordText(values []core.Value, fields []Field, limit int) (string, bool) {
	if len(values) != len(fields) || limit < 0 {
		return "", false
	}
	if len(values) == 1 {
		if values[0].Type != fields[0].Type {
			return "", false
		}
		s, ok := typedText(values[0])
		if !ok || len(s) > limit {
			return "", false
		}
		return s, true
	}
	left := limit
	for i, v := range values {
		if v.Type != fields[i].Type || !consumeTypedText(v, &left) {
			return "", false
		}
	}
	var text strings.Builder
	text.Grow(limit - left)
	for _, v := range values {
		switch v.Type {
		case "int":
			text.WriteString(*v.Int)
		case "bool":
			if *v.Bool {
				text.WriteString("true")
			} else {
				text.WriteString("false")
			}
		case "string":
			text.WriteString(*v.String)
		case "ints":
			text.WriteByte('[')
			for i, s := range *v.Ints {
				if i > 0 {
					text.WriteString(", ")
				}
				text.WriteString(s)
			}
			text.WriteByte(']')
		}
		text.WriteByte('\n')
	}
	return text.String(), true
}

func consumeTypedText(v core.Value, left *int) bool {
	consume := func(n int) bool {
		if n > *left {
			return false
		}
		*left -= n
		return true
	}
	if !consume(1) { // trailing newline
		return false
	}
	switch v.Type {
	case "int":
		return v.Int != nil && consume(len(*v.Int))
	case "bool":
		return v.Bool != nil && (*v.Bool && consume(4) || !*v.Bool && consume(5))
	case "string":
		return v.String != nil && consume(len(*v.String)) && utf8.ValidString(*v.String)
	case "ints":
		if v.Ints == nil || !consume(2) { // brackets
			return false
		}
		for i, s := range *v.Ints {
			if i > 0 && !consume(2) || !consume(len(s)) {
				return false
			}
		}
		return true
	}
	return false
}
