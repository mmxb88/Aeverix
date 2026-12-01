package core

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"testing"
)

func TestNativeObjectEditRoundTrip(t *testing.T) {
	root, schema := replacementFixture(t)
	ctx := context.Background()
	field := nativeObjectSchemaField{"x", "bool", nil}
	// Added child: 3 nodes/11 bytes; new root: 6 nodes/22 bytes.
	// Restored child: 2 nodes/9 bytes; restored root: 5 nodes/20 bytes.
	b, _ := newNativeObjectBudget(16, 62)
	o, s, err := editNativeObjectPath(ctx, root, schema, []string{"a", "x"}, true, field, true, b)
	if err != nil || !s.matches(o) || s.canonical != "{a:{n:int;x:bool;};b:{n:int;};}" || *b != (nativeObjectBudget{7, 29}) {
		t.Fatal(o, s, b, err)
	}
	v, ok := o.lookup("a", "x")
	if !ok || v != true { t.Fatal(v, ok) }
	if _, ok := root.lookup("a", "x"); ok { t.Fatal("original changed") }
	old, _ := root.lookup("b")
	shared, _ := o.lookup("b")
	if old != shared { t.Fatal("unchanged child copied") }
	o, s, err = editNativeObjectPath(ctx, o, s, []string{"a", "x"}, false, nativeObjectSchemaField{}, nil, b)
	if err != nil || !schema.matches(o) || s.canonical != schema.canonical || *b != (nativeObjectBudget{}) { t.Fatal(o, s, b, err) }
}

func TestNativeObjectEditRemoveLast(t *testing.T) {
	o, _ := newNativeObject([]nativeObjectField{{"x", int64(7)}})
	s, _ := newNativeObjectSchema([]nativeObjectSchemaField{{"x", "int", nil}})
	b, _ := newNativeObjectBudget(1, 0)
	n, ns, err := editNativeObjectPath(context.Background(), o, s, []string{"x"}, false, nativeObjectSchemaField{}, nil, b)
	if err != nil || !ns.matches(n) || ns.canonical != "{}" || *b != (nativeObjectBudget{}) { t.Fatal(n, ns, b, err) }
	if _, ok := o.lookup("x"); !ok { t.Fatal("original changed") }
}

func TestNativeObjectEditRejections(t *testing.T) {
	root, s := replacementFixture(t)
	field := nativeObjectSchemaField{"x", "bool", nil}
	for _, tc := range []struct{path []string; add bool; field nativeObjectSchemaField; value any; nodes, bytes int}{
		{[]string{"a", "x"}, true, field, true, 8, 33},
		{[]string{"a", "x"}, true, field, true, 9, 32},
		{[]string{"a", "x"}, true, field, int64(1), 100, 100},
		{[]string{"a", "n"}, true, nativeObjectSchemaField{"n", "int", nil}, int64(1), 100, 100},
		{[]string{"missing", "x"}, true, field, true, 100, 100},
		{[]string{"a", "n", "x"}, true, field, true, 100, 100},
		{[]string{"a", "x"}, false, nativeObjectSchemaField{}, nil, 100, 100},
		{[]string{"a"}, false, field, nil, 100, 100},
		{nil, true, field, true, 100, 100},
		{[]string{"a.x"}, true, field, true, 100, 100},
		{[]string{"a", "y"}, true, field, true, 100, 100},
	} {
		b, _ := newNativeObjectBudget(tc.nodes, tc.bytes)
		before := *b
		o, ns, err := editNativeObjectPath(context.Background(), root, s, tc.path, tc.add, tc.field, tc.value, b)
		if o != nil || ns != nil || err == nil || *b != before { t.Fatal(tc, o, ns, b, err) }
	}
	var values []nativeObjectField
	var types []nativeObjectSchemaField
	for i := 0; i < maxObjectFields; i++ {
		name := fmt.Sprintf("f%d", i)
		values = append(values, nativeObjectField{name, true})
		types = append(types, nativeObjectSchemaField{name, "bool", nil})
	}
	o, _ := newNativeObject(values)
	s, _ = newNativeObjectSchema(types)
	b, _ := newNativeObjectBudget(100, 1000)
	before := *b
	if n, ns, err := editNativeObjectPath(context.Background(), o, s, []string{"x"}, true, field, true, b); n != nil || ns != nil || err == nil || *b != before { t.Fatal(n, ns, err) }
}

func TestNativeObjectEditCancellationAndConcurrency(t *testing.T) {
	root, s := replacementFixture(t)
	field := nativeObjectSchemaField{"x", "bool", nil}
	for n := 1; n <= 4; n++ {
		ctx := &replacementPollContext{Context:context.Background(), remaining:n}
		b, _ := newNativeObjectBudget(9, 33)
		before := *b
		o, ns, err := editNativeObjectPath(ctx, root, s, []string{"a", "x"}, true, field, true, b)
		if o != nil || ns != nil || !errors.Is(err, context.Canceled) || *b != before { t.Fatal(n, o, ns, b, err) }
	}
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func(){
			defer wg.Done()
			for j:=0; j<20; j++ {
				b, _ := newNativeObjectBudget(16,62)
				o, ns, err := editNativeObjectPath(context.Background(), root, s, []string{"a","x"}, true, field, true, b)
				if err != nil || !ns.matches(o) { t.Error(err); return }
				o, ns, err = editNativeObjectPath(context.Background(), o, ns, []string{"a","x"}, false, nativeObjectSchemaField{}, nil, b)
				if err != nil || !s.matches(o) || ns.canonical != s.canonical || *b != (nativeObjectBudget{}) { t.Error(o, ns, b, err); return }
			}
		}()
	}
	wg.Wait()
}
