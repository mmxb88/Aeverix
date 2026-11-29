package main

import (
	"bytes"
	"encoding/json"
	"github.com/mmxb88/Aeverix/reconstruction/core"
	"testing"
)

func TestBatchTool(t *testing.T) {
	s := &session{policy: core.Permissions{AllowEmit: true}, ready: true}
	defer s.close()
	r := s.handle([]byte(`{"jsonrpc":"2.0","id":1,"method":"tools/list"}`))
	if len(r.Result.(map[string]any)["tools"].([]any)) != 3 {
		t.Fatal(r)
	}
	r = s.handle([]byte(`{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"aevrix_batch","arguments":{"jobs":[{"code":"emit 42;"},{"code":"emit 1/0;"},{"code":"emit \"\\xff\";"}]}}}`))
	if r.Error != nil || r.Result.(map[string]any)["isError"] != false {
		t.Fatal(r)
	}
	var rows []struct {
		Output   []byte `json:"output_base64"`
		Error    string `json:"error"`
		Index    int    `json:"index"`
		Sequence uint64 `json:"sequence"`
	}
	if e := json.Unmarshal([]byte(r.Result.(map[string]any)["content"].([]any)[0].(map[string]any)["text"].(string)), &rows); e != nil {
		t.Fatal(e)
	}
	if len(rows) != 3 || string(rows[0].Output) != "42\n" || rows[1].Error == "" || len(rows[1].Output) != 0 || !bytes.Equal(rows[2].Output, []byte{255, 10}) {
		t.Fatal(rows)
	}
	for i, r := range rows {
		if r.Index != i || r.Sequence != uint64(i+1) {
			t.Fatal(r)
		}
	}
}
func TestBatchSchema(t *testing.T) {
	s := &session{policy: core.Permissions{AllowEmit: true}, ready: true}
	defer s.close()
	for _, a := range []string{`null`, `{}`, `{"jobs":[]}`, `{"jobs":[null]}`, `{"jobs":[{"code":null}]}`, `{"jobs":[{"code":"emit 1;","budget":null}]}`, `{"jobs":[{"code":"emit 1;","budget":1.5}]}`, `{"jobs":[{"code":"emit 1;","engine":"bytecode"}]}`, `{"jobs":[{"code":"emit 1;"}],"extra":true}`} {
		r := s.handle([]byte(`{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"aevrix_batch","arguments":` + a + `}}`))
		if r.Error == nil || r.Error.Code != -32602 {
			t.Fatal(a, r)
		}
	}
	if s.scheduler != nil {
		t.Fatal("invalid jobs admitted")
	}
}
