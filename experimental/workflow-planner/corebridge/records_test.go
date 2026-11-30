package corebridge

import (
	"context"
	"errors"
	"reflect"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
)

func recordTask(id, code string, fields []Field, deps []string, bindings ...FieldBinding) RecordProgram {
	return RecordProgram{Program: task(id, code, deps...), Fields: fields, Bindings: bindings}
}

func recordExample() []RecordProgram {
	return []RecordProgram{
		recordTask("invoice", `emit 6; emit 7; emit "é; emit 999;"; emit ints(6,7,9007199254740993);`, []Field{{"units", "int"}, {"price", "int"}, {"note", "string"}, {"items", "ints"}}, nil),
		recordTask("total", `emit input_units * input_price; emit input_note; emit at(input_items,2);`, []Field{{"amount", "int"}, {"note", "string"}, {"exact", "int"}}, []string{"invoice"}, FieldBinding{"input_units", "invoice", "units"}, FieldBinding{"input_price", "invoice", "price"}, FieldBinding{"input_note", "invoice", "note"}, FieldBinding{"input_items", "invoice", "items"}),
		recordTask("verify", `emit input_amount == 42;`, []Field{{"approved", "bool"}}, []string{"total"}, FieldBinding{"input_amount", "total", "amount"}),
	}
}

func TestRecordsRealInvoice(t *testing.T) {
	p := dataPolicy()
	p.OutputBytes = 1024
	ps := recordExample()
	x, err := ExecuteRecords(context.Background(), ps, p)
	if err != nil || len(x.Records) != 3 || !reflect.DeepEqual(x.Plan.Waves, [][]string{{"invoice"}, {"total"}, {"verify"}}) {
		t.Fatal(x, err)
	}
	if *x.Records["total"]["amount"].Int != "42" || *x.Records["total"]["exact"].Int != "9007199254740993" || *x.Records["total"]["note"].String != "é; emit 999;" || !*x.Records["verify"]["approved"].Bool {
		t.Fatal(x)
	}
}

func TestRecordsInvalidSchema(t *testing.T) {
	for _, fields := range [][]Field{nil, {{"x", "int"}, {"x", "bool"}}, {{"x;emit 9;", "int"}}, {{"x", "object"}}, make([]Field, MaxRecordFields+1)} {
		ps := recordExample()
		ps[0].Fields = fields
		if x, err := ExecuteRecords(context.Background(), ps, dataPolicy()); !errors.Is(err, workflow.ErrInvalid) || x.Records != nil {
			t.Fatal(x, err)
		}
	}
}

func TestRecordsInvalidFieldBindings(t *testing.T) {
	for _, bindings := range [][]FieldBinding{{{"input_x", "invoice", "unknown"}}, {{"input_x", "verify", "approved"}}, {{"input_x", "invoice", "units"}, {"input_x", "invoice", "price"}}, {{"x", "invoice", "units"}}} {
		ps := recordExample()
		ps[1].Bindings = bindings
		if x, err := ExecuteRecords(context.Background(), ps, dataPolicy()); !errors.Is(err, workflow.ErrInvalid) || x.Records != nil {
			t.Fatal(x, err)
		}
	}
}

func TestRecordsTypeCountAndFailure(t *testing.T) {
	for _, code := range []string{`emit 6;`, `emit "6"; emit 7; emit "note"; emit ints(1);`, `emit 6; emit 7; emit "\xff"; emit ints(1);`, `emit 6; emit 7; emit "note"; emit ints(1); emit 0;`, `emit 6; assert false;`} {
		ps := recordExample()
		ps[0].Code = code
		if x, err := ExecuteRecords(context.Background(), ps, dataPolicy()); !errors.Is(err, workflow.ErrExecution) || x.Records != nil || x.Results != nil {
			t.Fatal(code, x, err)
		}
	}
	ps := recordExample()
	ps[1].Code = `emit input_note * 2;`
	if x, err := ExecuteRecords(context.Background(), ps, dataPolicy()); !errors.Is(err, workflow.ErrPreflight) || x.Records != nil {
		t.Fatal(x, err)
	}
}

func TestRecordsLimitsAndCancellation(t *testing.T) {
	for _, p := range []workflow.Policy{{Workers: 2, Fuel: 299, OutputBytes: 1024, AllowEmit: true}, {Workers: 2, Fuel: 500, OutputBytes: 2, AllowEmit: true}, {Workers: 2, Fuel: 500, OutputBytes: 1024}} {
		if x, err := ExecuteRecords(context.Background(), recordExample(), p); err == nil || x.Records != nil {
			t.Fatal(x, err)
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if x, err := ExecuteRecords(ctx, recordExample(), dataPolicy()); !errors.Is(err, context.Canceled) || x.Records != nil {
		t.Fatal(x, err)
	}
}
