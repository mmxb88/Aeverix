package main

import (
	"bytes"
	"encoding/json"
	"io"
	"strconv"
	"unicode/utf8"
)

const maxJSONDepth = 32
const maxJSONTokens = 32768
const maxIDBytes = 1024
const maxResponseBytes = 4 << 20

// Reject invalid Unicode before encoding/json can silently replace it. JSON
// syntax is checked separately; here escape boundaries and surrogate pairs
// are checked on the original bytes, never on decoded source code.
func validUnicode(b []byte) bool {
	if !utf8.Valid(b) {
		return false
	}
	quoted := false
	for i := 0; i < len(b); i++ {
		switch b[i] {
		case '"':
			quoted = !quoted
		case '\\':
			if !quoted {
				continue
			}
			i++
			if i >= len(b) {
				return false
			}
			if b[i] != 'u' {
				continue
			}
			if i+4 >= len(b) {
				return false
			}
			n, e := strconv.ParseUint(string(b[i+1:i+5]), 16, 16)
			if e != nil {
				return false
			}
			i += 4
			if n >= 0xdc00 && n <= 0xdfff {
				return false
			}
			if n >= 0xd800 && n <= 0xdbff {
				if i+6 >= len(b) || b[i+1] != '\\' || b[i+2] != 'u' {
					return false
				}
				low, e := strconv.ParseUint(string(b[i+3:i+7]), 16, 16)
				if e != nil || low < 0xdc00 || low > 0xdfff {
					return false
				}
				i += 6
			}
		}
	}
	return true
}

// Walk the token stream before unmarshalling. Duplicate names are rejected
// at every object depth, including equivalent escaped spellings.
func strictJSON(b []byte) bool {
	d := json.NewDecoder(bytes.NewReader(b))
	d.UseNumber()
	tokens := 0
	next := func() (json.Token, error) {
		tokens++
		if tokens > maxJSONTokens {
			return nil, io.ErrUnexpectedEOF
		}
		return d.Token()
	}
	var value func(int) bool
	value = func(depth int) bool {
		t, e := next()
		if e != nil {
			return false
		}
		delim, ok := t.(json.Delim)
		if !ok {
			return true
		}
		if depth >= maxJSONDepth {
			return false
		}
		switch delim {
		case '{':
			seen := map[string]bool{}
			for d.More() {
				k, e := next()
				if e != nil {
					return false
				}
				s, ok := k.(string)
				if !ok || seen[s] {
					return false
				}
				seen[s] = true
				if !value(depth + 1) {
					return false
				}
			}
		case '[':
			for d.More() {
				if !value(depth + 1) {
					return false
				}
			}
		default:
			return false
		}
		end, e := next()
		return e == nil && ((delim == '{' && end == json.Delim('}')) || (delim == '[' && end == json.Delim(']')))
	}
	if !value(0) {
		return false
	}
	_, e := d.Token()
	return e == io.EOF
}

func object(raw json.RawMessage, allowed ...string) (map[string]json.RawMessage, bool) {
	var m map[string]json.RawMessage
	if json.Unmarshal(raw, &m) != nil || m == nil {
		return nil, false
	}
	for k := range m {
		found := false
		for _, a := range allowed {
			if k == a {
				found = true
				break
			}
		}
		if !found {
			return nil, false
		}
	}
	if v, ok := m["_meta"]; ok && !isObject(v) {
		return nil, false
	}
	return m, true
}
func isObject(raw json.RawMessage) bool {
	var m map[string]json.RawMessage
	return json.Unmarshal(raw, &m) == nil && m != nil
}
func validID(raw json.RawMessage) bool {
	if len(raw) == 0 {
		return true
	}
	if raw[0] == '"' {
		var s string
		return json.Unmarshal(raw, &s) == nil && len(s) <= maxIDBytes
	}
	_, e := strconv.ParseInt(string(raw), 10, 64)
	return e == nil
}
func validParams(method string, raw json.RawMessage) bool {
	if len(raw) == 0 {
		return method != "initialize" && method != "tools/call"
	}
	switch method {
	case "initialize":
		m, ok := object(raw, "protocolVersion", "capabilities", "clientInfo", "_meta")
		if !ok {
			return false
		}
		var v string
		if json.Unmarshal(m["protocolVersion"], &v) != nil || v == "" {
			return false
		}
		for _, k := range []string{"capabilities", "clientInfo"} {
			if x, ok := m[k]; ok && !isObject(x) {
				return false
			}
		}
		return true
	case "tools/call":
		m, ok := object(raw, "name", "arguments", "_meta")
		if !ok {
			return false
		}
		var name string
		return json.Unmarshal(m["name"], &name) == nil && name != "" && isObject(m["arguments"])
	case "tools/list", "ping", "notifications/initialized":
		_, ok := object(raw, "_meta")
		return ok
	default:
		return isObject(raw)
	}
}
