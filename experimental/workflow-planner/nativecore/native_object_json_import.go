package core

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"strconv"
	"strings"
	"unicode/utf8"
)

// decodeNativeObjectJSON is a private schema-directed decoder. The caller
// supplies a constructor-created schema and exclusively owns its budget.
// Nothing is executed, and no mutable host map or partial object escapes.
// A successful import charges the whole tree once at the boundary; failed
// imports leave both caller counters unchanged.
func decodeNativeObjectJSON(ctx context.Context, src string, s *nativeObjectSchema, budget *nativeObjectBudget) (*nativeObject, error) {
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	if len(src) > MaxHostOutputBytes {
		return nil, fmt.Errorf("object JSON input limit")
	}
	if s == nil || s.canonical == "" || s.nodes < 1 || s.nodes > maxObjectNodes || s.depth < 1 || s.depth > maxObjectDepth {
		return nil, fmt.Errorf("invalid object JSON schema")
	}
	if budget == nil || s.nodes > budget.nodesLeft || budget.bytesLeft < 0 {
		return nil, fmt.Errorf("cumulative object budget exceeded")
	}
	// encoding/json otherwise silently replaces malformed UTF-8 and unpaired
	// UTF-16 surrogate escapes. Reject these rather than coerce the value.
	if !utf8.ValidString(src) || !nativeJSONSurrogatesValid(src) {
		return nil, fmt.Errorf("invalid object JSON Unicode")
	}
	d := nativeObjectJSONDecoder{
		ctx: ctx, dec: json.NewDecoder(strings.NewReader(src)),
		bytesLeft: min(maxObjectBytes, budget.bytesLeft),
	}
	d.dec.UseNumber()
	value, err := d.value("object", s)
	if err != nil {
		return nil, err
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	if _, err := d.dec.Token(); err != io.EOF {
		return nil, fmt.Errorf("trailing object JSON input")
	}
	o, ok := value.(*nativeObject)
	if !ok || !s.matches(o) {
		return nil, fmt.Errorf("object JSON schema mismatch")
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	// Commit the reservation only after the entire document is accepted.
	// This is the success linearization point; cancellation is cooperative.
	if err := budget.importObject(o); err != nil {
		return nil, err
	}
	return o, nil
}

type nativeObjectJSONDecoder struct {
	ctx context.Context
	dec *json.Decoder
	bytesLeft int
}

func (d *nativeObjectJSONDecoder) token() (json.Token, error) {
	if err := executionErr(d.ctx); err != nil {
		return nil, err
	}
	t, err := d.dec.Token()
	if err != nil {
		return nil, fmt.Errorf("invalid object JSON token: %w", err)
	}
	return t, nil
}

func (d *nativeObjectJSONDecoder) delim(want json.Delim) error {
	t, err := d.token()
	if err != nil {
		return err
	}
	if got, ok := t.(json.Delim); !ok || got != want {
		return fmt.Errorf("unexpected object JSON delimiter")
	}
	return nil
}

func (d *nativeObjectJSONDecoder) charge(n int) error {
	if n < 0 || n > d.bytesLeft {
		return fmt.Errorf("object JSON logical byte limit")
	}
	d.bytesLeft -= n
	return nil
}

// Each envelope has exactly two keys. The expected schema, not an untrusted
// type tag, determines how to decode its payload. Both key orders are legal.
func (d *nativeObjectJSONDecoder) value(typ string, s *nativeObjectSchema) (any, error) {
	if err := d.delim('{'); err != nil {
		return nil, err
	}
	payload := typ
	if typ == "object" {
		payload = "fields"
	}
	var result any
	var tagSeen, payloadSeen bool
	for i := 0; i < 2; i++ {
		t, err := d.token()
		if err != nil {
			return nil, err
		}
		key, ok := t.(string)
		if !ok {
			return nil, fmt.Errorf("invalid object JSON key")
		}
		switch {
		case key == "type" && !tagSeen:
			tagSeen = true
			v, err := d.token()
			if err != nil {
				return nil, err
			}
			if tag, ok := v.(string); !ok || tag != typ {
				return nil, fmt.Errorf("object JSON type mismatch")
			}
		case key == payload && !payloadSeen:
			payloadSeen = true
			result, err = d.payload(typ, s)
			if err != nil {
				return nil, err
			}
		default:
			return nil, fmt.Errorf("unknown or duplicate object JSON key")
		}
	}
	if !tagSeen || !payloadSeen {
		return nil, fmt.Errorf("missing object JSON key")
	}
	if err := d.delim('}'); err != nil {
		return nil, err
	}
	return result, nil
}

func (d *nativeObjectJSONDecoder) payload(typ string, s *nativeObjectSchema) (any, error) {
	if typ == "object" {
		return d.object(s)
	}
	t, err := d.token()
	if err != nil {
		return nil, err
	}
	switch typ {
	case "int":
		if str, ok := t.(string); ok {
			if n, valid := boundInt(str); valid {
				if err := d.charge(8); err != nil {
					return nil, err
				}
				return n, nil
			}
		}
	case "bool":
		if b, ok := t.(bool); ok {
			if err := d.charge(1); err != nil {
				return nil, err
			}
			return b, nil
		}
	case "string":
		if str, ok := t.(string); ok && utf8.ValidString(str) {
			if err := d.charge(len(str)); err != nil {
				return nil, err
			}
			return str, nil
		}
	}
	return nil, fmt.Errorf("invalid typed object JSON payload")
}

func (d *nativeObjectJSONDecoder) object(s *nativeObjectSchema) (*nativeObject, error) {
	if s == nil || len(s.fields) > maxObjectFields {
		return nil, fmt.Errorf("invalid child object JSON schema")
	}
	if err := d.delim('{'); err != nil {
		return nil, err
	}
	var fields [maxObjectFields]nativeObjectField
	// Read precisely the schema's field count. Unknown or repeated keys
	// fail before decoding their values, without decoding arbitrary trees.
	for i := range s.fields {
		t, err := d.token()
		if err != nil {
			return nil, err
		}
		name, ok := t.(string)
		if !ok {
			return nil, fmt.Errorf("invalid object JSON field")
		}
		f, ok := s.resolve(name)
		if !ok {
			return nil, fmt.Errorf("unknown object JSON field")
		}
		for _, prev := range fields[:i] {
			if prev.name == name {
				return nil, fmt.Errorf("duplicate object JSON field")
			}
		}
		if err := d.charge(len(name)); err != nil {
			return nil, err
		}
		v, err := d.value(f.typ, f.child)
		if err != nil {
			return nil, err
		}
		fields[i] = nativeObjectField{name: name, value: v}
	}
	if err := d.delim('}'); err != nil {
		return nil, err
	}
	if err := executionErr(d.ctx); err != nil {
		return nil, err
	}
	// Temporary construction is bounded by the prechecked schema nodes,
	// input ceiling and incremental logical byte cap. The caller budget is
	// charged only once for the final imported root, not for its children.
	return newNativeObject(fields[:len(s.fields)])
}

// Inspect only actual JSON string escapes, ignoring escaped backslashes.
// JSON syntax itself is still checked by the token decoder. This preflight
// is bounded by the wire byte cap and never allocates a decoded string.
func nativeJSONSurrogatesValid(src string) bool {
	inString := false
	for i := 0; i < len(src); i++ {
		if !inString {
			if src[i] == '"' {
				inString = true
			}
			continue
		}
		switch src[i] {
		case '"':
			inString = false
		case '\\':
			i++
			if i >= len(src) {
				return false
			}
			if src[i] != 'u' {
				continue
			}
			if i+4 >= len(src) {
				return false
			}
			u, err := strconv.ParseUint(src[i+1:i+5], 16, 16)
			if err != nil {
				return false
			}
			i += 4
			if u >= 0xdc00 && u <= 0xdfff {
				return false
			}
			if u >= 0xd800 && u <= 0xdbff {
				if i+6 >= len(src) || src[i+1:i+3] != "\\u" {
					return false
				}
				lo, err := strconv.ParseUint(src[i+3:i+7], 16, 16)
				if err != nil || lo < 0xdc00 || lo > 0xdfff {
					return false
				}
				i += 6
			}
		}
	}
	return !inString
}
