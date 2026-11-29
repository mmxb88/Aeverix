package billing

import (
 "context"
 "crypto/ed25519"
 "encoding/json"
 "errors"
 "net/http"
 "net/http/httptest"
 "strings"
 "testing"
 "time"
)

type testLicenseBackend struct { s PaidSubscription; i InvoiceEvidence; authErr,lookupErr error; customer string; calls int }
func(b *testLicenseBackend)Authenticate(_ context.Context, token string)(string,error){if token!="valid"{return "",errors.New("bad token")};return b.customer,b.authErr}
func(b *testLicenseBackend)Lookup(_ context.Context, customer string)(PaidSubscription,InvoiceEvidence,error){b.calls++;return b.s,b.i,b.lookupErr}

func TestLicenseHTTP(t *testing.T){
 pub,key,err:=ed25519.GenerateKey(nil);if err!=nil{t.Fatal(err)}
 p:=Policy{PriceID:"price_pro",LiveMode:false}
 now:=time.Now().Add(-time.Second)
 s:=PaidSubscription{CustomerID:"cus_owner",SubscriptionID:"sub_owner",InvoiceID:"in_paid",PriceID:p.PriceID,Status:"active",InvoicePaid:true,PaidFrom:now.Add(-time.Hour),PaidThrough:now.Add(time.Hour),ObservedAt:now}
 i:=InvoiceEvidence{CustomerID:s.CustomerID,SubscriptionID:s.SubscriptionID,InvoiceID:s.InvoiceID,PriceID:s.PriceID,Paid:true,PaymentStateComplete:true,PaidFrom:s.PaidFrom,PaidThrough:s.PaidThrough,ObservedAt:now}
 for _,tc:=range []struct{name,method,path,auth,body string;status,calls int; mutate func(*testLicenseBackend,*http.Request)}{
  {"valid","POST","/v1/license","Bearer valid","",200,1,nil},
  {"missing auth","POST","/v1/license","","",401,0,nil},
  {"bad token","POST","/v1/license","Bearer wrong","",401,0,nil},
  {"wrong scheme","POST","/v1/license","Basic valid","",401,0,nil},
  {"multiple auth","POST","/v1/license","Bearer valid","",401,0,func(_ *testLicenseBackend,r *http.Request){r.Header.Add("Authorization","Bearer valid")}},
  {"oversize token","POST","/v1/license","Bearer "+strings.Repeat("x",2049),"",401,0,nil},
  {"client evidence","POST","/v1/license","Bearer valid","{}",400,0,nil},
  {"chunked","POST","/v1/license","Bearer valid","",400,0,func(_ *testLicenseBackend,r *http.Request){r.TransferEncoding=[]string{"chunked"}}},
  {"query","POST","/v1/license?customer=cus_other","Bearer valid","",404,0,nil},
  {"wrong route","POST","/other","Bearer valid","",404,0,nil},
  {"wrong method","GET","/v1/license","Bearer valid","",405,0,nil},
  {"auth backend error","POST","/v1/license","Bearer valid","",401,0,func(b *testLicenseBackend,_ *http.Request){b.authErr=errors.New("private auth error")}},
  {"lookup error","POST","/v1/license","Bearer valid","",503,1,func(b *testLicenseBackend,_ *http.Request){b.lookupErr=errors.New("private payment error")}},
  {"other customer","POST","/v1/license","Bearer valid","",403,1,func(b *testLicenseBackend,_ *http.Request){b.customer="cus_other"}},
  {"refund","POST","/v1/license","Bearer valid","",403,1,func(b *testLicenseBackend,_ *http.Request){b.i.Refunded=true}},
  {"canceled context","POST","/v1/license","Bearer valid","",401,0,func(_ *testLicenseBackend,r *http.Request){ctx,cancel:=context.WithCancel(r.Context());cancel();*r=*r.WithContext(ctx)}},
 }{t.Run(tc.name,func(t *testing.T){b:=&testLicenseBackend{s:s,i:i,customer:s.CustomerID};r:=httptest.NewRequest(tc.method,tc.path,strings.NewReader(tc.body));if tc.auth!=""{r.Header.Set("Authorization",tc.auth)};if tc.mutate!=nil{tc.mutate(b,r)};h,err:=NewLicenseHandler(key,p,b);if err!=nil{t.Fatal(err)};w:=httptest.NewRecorder();h.ServeHTTP(w,r);if w.Code!=tc.status || b.calls!=tc.calls || w.Header().Get("Cache-Control")!="no-store"{t.Fatal(w.Code,b.calls,w.Body.String())};if tc.status==200{var v struct{License string `json:"license"`};if err:=json.Unmarshal(w.Body.Bytes(),&v);err!=nil{t.Fatal(err)};if _,err:=VerifyLicense(pub,p,s.CustomerID,v.License,time.Now());err!=nil{t.Fatal(err)}}else if strings.Contains(w.Body.String(),"private") || strings.Contains(w.Body.String(),"license\""){t.Fatal("leaked sensitive detail")}})}
 t.Run("invalid key",func(t *testing.T){if h,err:=NewLicenseHandler(nil,p,&testLicenseBackend{});h!=nil||err!=ErrInvalidLicense{t.Fatal(h,err)}})
}
