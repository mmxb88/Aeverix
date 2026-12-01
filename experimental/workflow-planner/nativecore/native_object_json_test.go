package core

import (
	"context"
	"encoding/json"
	"errors"
	"math"
	"strings"
	"strconv"
	"sync"
	"testing"
	"time"
	"unicode/utf8"
)

func TestNativeObjectJSONCanonical(t *testing.T) {
	child := objectMust(t, nativeObjectField{"n", int64(math.MaxInt64)}, nativeObjectField{"text", "é\n\"<"})
	sChild := schemaMust(t, nativeObjectSchemaField{"n", "int", nil}, nativeObjectSchemaField{"text", "string", nil})
	s := schemaMust(t, nativeObjectSchemaField{"z", "object", sChild}, nativeObjectSchemaField{"ok", "bool", nil})
	want := `{"type":"object","fields":{"ok":{"type":"bool","bool":true},"z":{"type":"object","fields":{"n":{"type":"int","int":"9223372036854775807"},"text":{"type":"string","string":"é\n\"\u003c"}}}}}`
	for _, o := range []*nativeObject{
		objectMust(t, nativeObjectField{"z", child}, nativeObjectField{"ok", true}),
		objectMust(t, nativeObjectField{"ok", true}, nativeObjectField{"z", child}),
	} {
		got, err := encodeNativeObjectJSON(context.Background(), o, s, len(want))
		if err != nil || got != want || !json.Valid([]byte(got)) {
			t.Fatal(got, err)
		}
		if got, err := encodeNativeObjectJSON(context.Background(), o, s, len(want)-1); err == nil || got != "" {
			t.Fatal("partial or over-budget output", got, err)
		}
	}
	empty, err := encodeNativeObjectJSON(context.Background(), objectMust(t), schemaMust(t), MaxHostOutputBytes)
	if err != nil || empty != `{"type":"object","fields":{}}` {
		t.Fatal(empty, err)
	}
}

func TestNativeObjectJSONLimits(t *testing.T) {
	ctx := context.Background()
	o := objectMust(t, nativeObjectField{"x", int64(math.MinInt64)})
	s := schemaMust(t, nativeObjectSchemaField{"x", "int", nil})
	for _, limit := range []int{-1, 0, 1, MaxHostOutputBytes+1} {
		got, err := encodeNativeObjectJSON(ctx, o, s, limit)
		if got != "" || err == nil {
			t.Fatal(limit, got, err)
		}
	}
	for _, other := range []*nativeObjectSchema{nil, {}, schemaMust(t), schemaMust(t, nativeObjectSchemaField{"x", "string", nil}), schemaMust(t, nativeObjectSchemaField{"y", "int", nil})} {
		got, err := encodeNativeObjectJSON(ctx, o, other, MaxHostOutputBytes)
		if got != "" || err == nil {
			t.Fatal("wrong schema accepted", got, err)
		}
	}
	if got, err := encodeNativeObjectJSON(ctx, nil, s, MaxHostOutputBytes); got != "" || err == nil {
		t.Fatal(got, err)
	}
	got, err := encodeNativeObjectJSON(ctx, o, s, MaxHostOutputBytes)
	if err != nil || !strings.Contains(got, `"-9223372036854775808"`) {
		t.Fatal(got, err)
	}
	// Escaping can expand a valid logical object beyond the wire ceiling.
	large := objectMust(t, nativeObjectField{"x", strings.Repeat("<", maxObjectBytes-1)})
	strSchema := schemaMust(t, nativeObjectSchemaField{"x", "string", nil})
	if got, err := encodeNativeObjectJSON(ctx, large, strSchema, MaxHostOutputBytes); got != "" || err == nil {
		t.Fatal("escaped output exceeded limit", err)
	}
}

func TestNativeObjectJSONCancellation(t *testing.T) {
	child := objectMust(t, nativeObjectField{"n", int64(42)})
	sChild := schemaMust(t, nativeObjectSchemaField{"n", "int", nil})
	o := objectMust(t, nativeObjectField{"a", child}, nativeObjectField{"b", child})
	s := schemaMust(t, nativeObjectSchemaField{"a", "object", sChild}, nativeObjectSchemaField{"b", "object", sChild})
	for _, n := range []int64{1, 2, 3, 4, 5, 6, 7, 8, 9} {
		ctx := newPollingContext(n)
		got, err := encodeNativeObjectJSON(ctx, o, s, MaxHostOutputBytes)
		ctx.cancel()
		if got != "" || !errors.Is(err, context.Canceled) {
			t.Fatal(n, got, err)
		}
	}
	ctx, cancel := context.WithDeadline(context.Background(), time.Now().Add(-time.Second))
	defer cancel()
	if got, err := encodeNativeObjectJSON(ctx, o, s, MaxHostOutputBytes); got != "" || !errors.Is(err, context.DeadlineExceeded) {
		t.Fatal(got, err)
	}
	if got, err := encodeNativeObjectJSON(nil, o, s, MaxHostOutputBytes); got != "" || err == nil {
		t.Fatal(got, err)
	}
}

func TestNativeObjectJSONConcurrent(t *testing.T) {
	o := objectMust(t, nativeObjectField{"a", int64(42)})
	s := schemaMust(t, nativeObjectSchemaField{"a", "int", nil})
	want, err := encodeNativeObjectJSON(context.Background(), o, s, MaxHostOutputBytes)
	if err != nil {
		t.Fatal(err)
	}
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 20; j++ {
				got, err := encodeNativeObjectJSON(context.Background(), o, s, len(want))
				if err != nil || got != want {
					t.Error(got, err)
				}
				got, err = encodeNativeObjectJSON(context.Background(), o, s, len(want)-1)
				if got != "" || err == nil {
					t.Error("failed export leaked result", got, err)
				}
			}
		}()
	}
	wg.Wait()
}

func FuzzNativeObjectJSON(f *testing.F) {
	f.Add(int64(42), "é\n", true)
	f.Add(int64(math.MinInt64), "\x00<", false)
	f.Add(int64(math.MaxInt64), "", true)
	f.Fuzz(func(t *testing.T, n int64, str string, flag bool) {
		if !utf8.ValidString(str) || len(str) > 4096 {
			return
		}
		o := objectMust(t, nativeObjectField{"n", n}, nativeObjectField{"text", str}, nativeObjectField{"ok", flag})
		s := schemaMust(t, nativeObjectSchemaField{"n", "int", nil}, nativeObjectSchemaField{"text", "string", nil}, nativeObjectSchemaField{"ok", "bool", nil})
		got, err := encodeNativeObjectJSON(context.Background(), o, s, MaxHostOutputBytes)
		if err != nil || !json.Valid([]byte(got)) {
			t.Fatal(err)
		}
		var decoded struct {
			Type string
			Fields map[string]Value
		}
		if err := json.Unmarshal([]byte(got), &decoded); err != nil || decoded.Type != "object" || len(decoded.Fields) != 3 {
			t.Fatal(decoded, err)
		}
		num, ok, txt := decoded.Fields["n"], decoded.Fields["ok"], decoded.Fields["text"]
		if num.Type != "int" || num.Int == nil || *num.Int != strconv.FormatInt(n, 10) ||
			ok.Type != "bool" || ok.Bool == nil || *ok.Bool != flag ||
			txt.Type != "string" || txt.String == nil || *txt.String != str {
			t.Fatal("typed scalar mismatch", decoded)
		}
		if exact, err := encodeNativeObjectJSON(context.Background(), o, s, len(got)); err != nil || exact != got {
			t.Fatal("noncanonical", err)
		}
		if partial, err := encodeNativeObjectJSON(context.Background(), o, s, len(got)-1); err == nil || partial != "" {
			t.Fatal("partial output", err)
		}
	})
}
