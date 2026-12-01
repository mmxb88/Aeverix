package core

import (
	"context"
	"encoding/json"
	"fmt"
	"strconv"
	"strings"
)

// encodeNativeObjectJSON is an internal research codec, not a public wire
// format. Both arguments must originate from the bounded constructors.
// It preserves integer precision, canonical field order and exact schema
// compatibility. No partial payload escapes on error or cancellation.
func encodeNativeObjectJSON(ctx context.Context, o *nativeObject, s *nativeObjectSchema, limit int) (string, error) {
	if err := executionErr(ctx); err != nil {
		return "", err
	}
	if limit < 0 || limit > MaxHostOutputBytes {
		return "", fmt.Errorf("invalid object JSON output budget")
	}
	if !s.matches(o) {
		return "", fmt.Errorf("object JSON schema mismatch")
	}
	e := nativeObjectJSONEncoder{ctx: ctx, limit: limit}
	if err := e.object(o); err != nil {
		return "", err
	}
	if err := executionErr(ctx); err != nil {
		return "", err
	}
	return e.out.String(), nil
}

type nativeObjectJSONEncoder struct {
	ctx context.Context
	limit int
	out strings.Builder
}

func (e *nativeObjectJSONEncoder) write(s string) error {
	if len(s) > e.limit-e.out.Len() {
		return fmt.Errorf("object JSON output limit")
	}
	e.out.WriteString(s)
	return nil
}

func (e *nativeObjectJSONEncoder) quoted(s string) error {
	// JSON escaping can expand strings; check encoded bytes, not just input
	// bytes. Temporary escaping is bounded by the validated object byte limit.
	b, err := json.Marshal(s)
	if err != nil {
		return err
	}
	if len(b) > e.limit-e.out.Len() {
		return fmt.Errorf("object JSON output limit")
	}
	e.out.Write(b)
	return nil
}

func (e *nativeObjectJSONEncoder) object(o *nativeObject) error {
	if err := executionErr(e.ctx); err != nil {
		return err
	}
	if err := e.write(`{"type":"object","fields":{`); err != nil {
		return err
	}
	// Constructors store fields sorted; no map iteration or reordering.
	for i, f := range o.fields {
		if err := executionErr(e.ctx); err != nil {
			return err
		}
		if i > 0 {
			if err := e.write(","); err != nil {
				return err
			}
		}
		if err := e.quoted(f.name); err != nil {
			return err
		}
		if err := e.write(":"); err != nil {
			return err
		}
		if err := e.value(f.value); err != nil {
			return err
		}
	}
	return e.write("}}")
}

func (e *nativeObjectJSONEncoder) value(v any) error {
	switch x := v.(type) {
	case *nativeObject:
		return e.object(x)
	case int64:
		return e.write(`{"type":"int","int":"` + strconv.FormatInt(x, 10) + `"}`)
	case bool:
		return e.write(`{"type":"bool","bool":` + strconv.FormatBool(x) + "}")
	case string:
		if err := e.write(`{"type":"string","string":`); err != nil {
			return err
		}
		if err := e.quoted(x); err != nil {
			return err
		}
		return e.write("}")
	default:
		return fmt.Errorf("unsupported object JSON value")
	}
}
