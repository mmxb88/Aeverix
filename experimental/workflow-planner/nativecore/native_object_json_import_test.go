package core

import (
	"context"
	"errors"
	"math"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestNativeObjectJSONImportRoundTrip(t *testing.T) {
	child := objectMust(t, nativeObjectField{"n", int64(math.MaxInt64)}, nativeObjectField{"text", "é😀\n"})
	o := objectMust(t, nativeObjectField{"z", child}, nativeObjectField{"ok", true})
	s, err := parseNativeObjectSchema("{ok:bool;z:{n:int;text:string;};}")
	if err != nil {
		t.Fatal(err)
	}
	wire, err := encodeNativeObjectJSON(context.Background(), o, s, MaxHostOutputBytes)
	if err != nil {
		t.Fatal(err)
	}
	for _, input := range []string{
		wire,
		` { "fields": {"z":{"fields":{"text":{"string":"é\uD83D\uDE00\n","type":"string"},"n":{"int":"9223372036854775807","type":"int"}},"type":"object"},"ok":{"bool":true,"type":"bool"}},"type":"object"} `,
	} {
		b, err := newNativeObjectBudget(o.nodes, o.bytes)
		if err != nil {
			t.Fatal(err)
		}
		got, err := decodeNativeObjectJSON(context.Background(), input, s, b)
		if err != nil || !s.matches(got) || b.nodesLeft != 0 || b.bytesLeft != 0 {
			t.Fatal(got, b, err)
		}
		re, err := encodeNativeObjectJSON(context.Background(), got, s, MaxHostOutputBytes)
		if err != nil || re != wire {
			t.Fatal(re, err)
		}
	}
}

func TestNativeObjectJSONImportRejects(t *testing.T) {
	s, err := parseNativeObjectSchema("{x:string;}")
	if err != nil {
		t.Fatal(err)
	}
	valid := `{"type":"object","fields":{"x":{"type":"string","string":"ok"}}}`
	for _, src := range []string{
		"",
		valid + "{}",
		valid + "!",
		`{"type":"object","type":"object"}`,
		`{"type":"object","fields":{},"extra":1}`,
		`{"type":"object","fields":{}}`,
		`{"type":"object","fields":{"y":{"type":"string","string":"ok"}}}`,
		`{"type":"object","fields":{"x":{"type":"string","string":"ok"},"x":{"type":"string","string":"other"}}}`,
		`{"type":"object","fields":{"x":{"type":"string","type":"string"}}}`,
		`{"type":"object","fields":{"x":{"type":"string","string":null}}}`,
		`{"type":"object","fields":{"x":{"type":"string","string":12}}}`,
		`{"type":"object","fields":{"x":{"type":"int","string":"ok"}}}`,
		`{"type":"object","fields":{"x":{"type":"string","string":"\uD800"}}}`,
		`{"type":"object","fields":{"x":{"type":"string","string":"\uDC00"}}}`,
		`{"type":"object","fields":{"x":{"type":"string","string":"\uD800\u0041"}}}`,
		strings.Replace(valid, "ok", string([]byte{0xff}), 1),
		strings.Repeat(" ", MaxHostOutputBytes+1),
	} {
		b, _ := newNativeObjectBudget(100, 1000)
		got, err := decodeNativeObjectJSON(context.Background(), src, s, b)
		if got != nil || err == nil || b.nodesLeft != 100 || b.bytesLeft != 1000 {
			t.Fatal("accepted invalid input or changed budget", got, b, err)
		}
	}
	// Literal backslash-u is data, not a surrogate escape.
	b, _ := newNativeObjectBudget(100, 1000)
	got, err := decodeNativeObjectJSON(context.Background(), strings.Replace(valid, "ok", `\\uD800`, 1), s, b)
	if err != nil {
		t.Fatal(err)
	}
	if v, ok := got.lookup("x"); !ok || v != `\uD800` {
		t.Fatal(v)
	}
}

func TestNativeObjectJSONImportIntegerAndBudget(t *testing.T) {
	s := schemaMust(t, nativeObjectSchemaField{"x", "int", nil})
	prefix := `{"type":"object","fields":{"x":{"type":"int","int":`
	for _, payload := range []string{`"01"`, `"-0"`, `"+1"`, `"9223372036854775808"`, `"-9223372036854775809"`, "42", "null", `"1.0"`} {
		b, _ := newNativeObjectBudget(2, 9)
		if got, err := decodeNativeObjectJSON(context.Background(), prefix+payload+"}}}", s, b); got != nil || err == nil || b.nodesLeft != 2 || b.bytesLeft != 9 {
			t.Fatal(payload, got, b, err)
		}
	}
	wire := prefix + `"-9223372036854775808"}}}`
	b, _ := newNativeObjectBudget(4, 18)
	for i := 0; i < 2; i++ {
		got, err := decodeNativeObjectJSON(context.Background(), wire, s, b)
		if err != nil {
			t.Fatal(err)
		}
		if v, ok := got.lookup("x"); !ok || v != int64(math.MinInt64) {
			t.Fatal(v)
		}
	}
	if b.nodesLeft != 0 || b.bytesLeft != 0 {
		t.Fatal(b)
	}
	for _, pair := range [][2]int{{0, 9}, {1, 9}, {2, 8}, {0, 0}} {
		b, _ := newNativeObjectBudget(pair[0], pair[1])
		if got, err := decodeNativeObjectJSON(context.Background(), wire, s, b); got != nil || err == nil || b.nodesLeft != pair[0] || b.bytesLeft != pair[1] {
			t.Fatal(pair, got, b, err)
		}
	}
	if got, err := decodeNativeObjectJSON(context.Background(), wire, s, nil); got != nil || err == nil {
		t.Fatal(got, err)
	}
}

func TestNativeObjectJSONImportCancellation(t *testing.T) {
	s := schemaMust(t, nativeObjectSchemaField{"x", "int", nil})
	wire := `{"type":"object","fields":{"x":{"type":"int","int":"42"}}}`
	for _, n := range []int64{1, 2, 3, 5, 8, 12, 15} {
		ctx := newPollingContext(n)
		b, _ := newNativeObjectBudget(2, 9)
		got, err := decodeNativeObjectJSON(ctx, wire, s, b)
		ctx.cancel()
		if got != nil || !errors.Is(err, context.Canceled) || b.nodesLeft != 2 || b.bytesLeft != 9 {
			t.Fatal(n, got, b, err)
		}
	}
	ctx, cancel := context.WithDeadline(context.Background(), time.Now().Add(-time.Second))
	defer cancel()
	b, _ := newNativeObjectBudget(2, 9)
	if got, err := decodeNativeObjectJSON(ctx, wire, s, b); got != nil || !errors.Is(err, context.DeadlineExceeded) || b.nodesLeft != 2 || b.bytesLeft != 9 {
		t.Fatal(got, b, err)
	}
}

func TestNativeObjectJSONImportConcurrent(t *testing.T) {
	s := schemaMust(t, nativeObjectSchemaField{"x", "int", nil})
	wire := `{"type":"object","fields":{"x":{"type":"int","int":"42"}}}`
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 20; j++ {
				b, _ := newNativeObjectBudget(2, 9)
				o, err := decodeNativeObjectJSON(context.Background(), wire, s, b)
				if err != nil || !s.matches(o) || b.nodesLeft != 0 || b.bytesLeft != 0 {
					t.Error(o, b, err)
				}
				if o, err := decodeNativeObjectJSON(context.Background(), wire, s, b); o != nil || err == nil {
					t.Error("reused exhausted budget", o, err)
				}
			}
		}()
	}
	wg.Wait()
}

func FuzzNativeObjectJSONImport(f *testing.F) {
	for _, src := range []string{
		`{"type":"object","fields":{"x":{"type":"string","string":"é"}}}`,
		`{"type":"object","fields":{"x":{"type":"string","string":"\uD800"}}}`,
		`{"type":"object","fields":{}}`,
		"null",
	} {
		f.Add(src)
	}
	f.Fuzz(func(t *testing.T, src string) {
		s := schemaMust(t, nativeObjectSchemaField{"x", "string", nil})
		b, _ := newNativeObjectBudget(2, 4096)
		o, err := decodeNativeObjectJSON(context.Background(), src, s, b)
		if err != nil {
			if o != nil || b.nodesLeft != 2 || b.bytesLeft != 4096 {
				t.Fatal("partial import", o, b, err)
			}
			return
		}
		if !s.matches(o) || b.nodesLeft != 0 || b.bytesLeft != 4096-o.bytes {
			t.Fatal("incorrect successful import", o, b)
		}
		wire, err := encodeNativeObjectJSON(context.Background(), o, s, MaxHostOutputBytes)
		if err != nil {
			t.Fatal(err)
		}
		b2, _ := newNativeObjectBudget(2, 4096)
		o2, err := decodeNativeObjectJSON(context.Background(), wire, s, b2)
		if err != nil {
			t.Fatal(err)
		}
		re, err := encodeNativeObjectJSON(context.Background(), o2, s, MaxHostOutputBytes)
		if err != nil || wire != re || *b != *b2 {
			t.Fatal("round trip mismatch", err)
		}
	})
}
