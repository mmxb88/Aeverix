package core

import (
	"context"
	"errors"
	"strings"
	"sync"
	"testing"
)

func replacementFixture(t testing.TB) (*nativeObject, *nativeObjectSchema) {
	t.Helper()
	child, err := newNativeObject([]nativeObjectField{{"n", int64(1)}})
	if err != nil { t.Fatal(err) }
	root, err := newNativeObject([]nativeObjectField{{"a", child}, {"b", child}})
	if err != nil { t.Fatal(err) }
	leaf, err := newNativeObjectSchema([]nativeObjectSchemaField{{"n", "int", nil}})
	if err != nil { t.Fatal(err) }
	s, err := newNativeObjectSchema([]nativeObjectSchemaField{{"a", "object", leaf}, {"b", "object", leaf}})
	if err != nil { t.Fatal(err) }
	return root, s
}

func TestNativeObjectReplaceExact(t *testing.T) {
	root, s := replacementFixture(t)
	// Rebuild child: 2 nodes/9 bytes; root: 5 nodes/20 bytes.
	b, _ := newNativeObjectBudget(7, 29)
	got, err := replaceNativeObjectPath(context.Background(), root, s, []string{"a", "n"}, int64(42), b)
	if err != nil || !s.matches(got) || *b != (nativeObjectBudget{}) { t.Fatal(got, b, err) }
	a, _ := got.lookup("a", "n")
	other, _ := got.lookup("b", "n")
	original, _ := root.lookup("a", "n")
	shared, _ := root.lookup("b")
	unchanged, _ := got.lookup("b")
	if a != int64(42) || other != int64(1) || original != int64(1) || shared != unchanged { t.Fatal(a, other, original) }
	// Replacing an existing child with a same-schema object charges the root
	// once, not the already-created child again as a separate construction.
	b, _ = newNativeObjectBudget(5, 20)
	got, err = replaceNativeObjectPath(context.Background(), root, s, []string{"a"}, unchanged, b)
	if err != nil || !s.matches(got) || *b != (nativeObjectBudget{}) { t.Fatal(got, b, err) }
}

func TestNativeObjectReplaceRejectsAtomically(t *testing.T) {
	root, s := replacementFixture(t)
	for _, tc := range []struct{ path []string; value any; nodes, bytes int }{
		{[]string{"a", "n"}, int64(42), 6, 29},
		{[]string{"a", "n"}, int64(42), 7, 28},
		{[]string{"a", "n"}, true, 7, 29},
		{[]string{"a", "missing"}, int64(42), 7, 29},
		{[]string{"a.n"}, int64(42), 7, 29},
		{nil, int64(42), 7, 29},
		{[]string{"a"}, (*nativeObject)(nil), 7, 29},
	} {
		b, _ := newNativeObjectBudget(tc.nodes, tc.bytes)
		before := *b
		got, err := replaceNativeObjectPath(context.Background(), root, s, tc.path, tc.value, b)
		if got != nil || err == nil || *b != before { t.Fatal(tc, got, b, err) }
	}
	root, err := newNativeObject([]nativeObjectField{{"x", ""}})
	if err != nil { t.Fatal(err) }
	s, err = newNativeObjectSchema([]nativeObjectSchemaField{{"x", "string", nil}})
	if err != nil { t.Fatal(err) }
	for _, value := range []string{strings.Repeat("a", maxObjectBytes), "\xff"} {
		b, _ := newNativeObjectBudget(2, maxObjectBytes)
		before := *b
		if got, err := replaceNativeObjectPath(context.Background(), root, s, []string{"x"}, value, b); got != nil || err == nil || *b != before { t.Fatal(got, b, err) }
	}
}

type replacementPollContext struct { context.Context; remaining int }
func (p *replacementPollContext) Err() error { p.remaining--; if p.remaining <= 0 { return context.Canceled }; return nil }

func TestNativeObjectReplaceCancellation(t *testing.T) {
	root, s := replacementFixture(t)
	for n := 1; n <= 4; n++ {
		b, _ := newNativeObjectBudget(7, 29)
		before := *b
		ctx := &replacementPollContext{Context: context.Background(), remaining:n}
		got, err := replaceNativeObjectPath(ctx, root, s, []string{"a", "n"}, int64(42), b)
		if got != nil || !errors.Is(err, context.Canceled) || *b != before { t.Fatal(n, got, b, err) }
	}
}

func TestNativeObjectReplaceConcurrent(t *testing.T) {
	root, s := replacementFixture(t)
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 20; j++ {
				b, _ := newNativeObjectBudget(7, 29)
				got, err := replaceNativeObjectPath(context.Background(), root, s, []string{"a", "n"}, int64(j), b)
				if err != nil || !s.matches(got) { t.Error(got, err); return }
				v, _ := got.lookup("a", "n")
				old, _ := root.lookup("a", "n")
				if v != int64(j) || old != int64(1) || *b != (nativeObjectBudget{}) { t.Error(v, old, b) }
			}
		}()
	}
	wg.Wait()
}
