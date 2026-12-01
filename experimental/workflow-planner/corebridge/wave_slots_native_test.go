package corebridge

import (
	"context"
	"testing"
)

func TestWaveSlotsRecordNative(t *testing.T) {
	fields := []Field{{"x", "int"}}
	tasks := []RecordProgram{
		recordTask("a", "emit 6;", fields, nil),
		recordTask("b", "emit 7;", fields, nil),
		recordTask("c", "emit input_x * input_y;", fields, []string{"a", "b"}, FieldBinding{"input_x", "a", "x"}, FieldBinding{"input_y", "b", "x"}),
	}
	result, err := ExecuteRecords(context.Background(), tasks, dataPolicy())
	if err != nil || result.Records["c"]["x"].Int == nil || *result.Records["c"]["x"].Int != "42" {
		t.Fatal(result, err)
	}
	tasks[1].Code = "emit 7; assert false;"
	result, err = ExecuteRecords(context.Background(), tasks, dataPolicy())
	if err == nil || result.Records != nil || result.Results != nil {
		t.Fatal(result, err)
	}
}
