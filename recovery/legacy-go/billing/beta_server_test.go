package billing

import (
 "context"
 "net/http/httptest"
 "strings"
 "testing"
)
func TestBetaServerConfig(t *testing.T){
 seed:=strings.Repeat("01",32)
 cfg:=`[{"token_sha256":"`+strings.Repeat("ab",32)+`","customer_id":"cus_test","subscription_id":"sub_test"}]`
 lookup:=func(context.Context,string,string)(PaidSubscription,InvoiceEvidence,error){return PaidSubscription{},InvoiceEvidence{},ErrNotEntitled}
 for _,tc:=range []struct{name,seed,price,cfg string}{
 {"bad seed","bad","price_test",cfg}, {"bad price",seed,"invalid",cfg},{"bad JSON",seed,"price_test","["},{"empty bindings",seed,"price_test","[]"},{"trailing JSON",seed,"price_test",cfg+" {}"},{"unknown field",seed,"price_test",strings.Replace(cfg,`"customer_id"`,`"unknown"`,1)},{"bad digest",seed,"price_test",strings.Replace(cfg,strings.Repeat("ab",32),"bad",1)},
 }{t.Run(tc.name,func(t *testing.T){if s,e:=NewBetaServer(tc.seed,tc.price,tc.cfg,lookup);e==nil||s!=nil{t.Fatal("invalid config accepted")}})}
 t.Run("valid loopback",func(t *testing.T){s,e:=NewBetaServer(seed,"price_test",cfg,lookup);if e!=nil||s.Addr!="127.0.0.1:8787"||s.ReadHeaderTimeout==0||s.WriteTimeout==0{t.Fatal(s,e)};for _,c:=range []struct{method,path string;code int}{{"GET","/healthz",204},{"POST","/healthz",400},{"POST","/v1/license",401},{"GET","/unknown",404}}{w:=httptest.NewRecorder();s.Handler.ServeHTTP(w,httptest.NewRequest(c.method,c.path,nil));if w.Code!=c.code{t.Fatal(c,w.Code)}}})
}
