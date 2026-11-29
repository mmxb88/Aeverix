package billing

import (
 "crypto/ed25519"
 "crypto/sha256"
 "net/http/httptest"
 "strings"
 "testing"
 "time"
)

func TestBetaDownload(t *testing.T){
 pub,key,e:=ed25519.GenerateKey(nil);if e!=nil{t.Fatal(e)}
 p:=Policy{PriceID:"price_beta"};now:=time.Now().Add(-time.Second)
 s:=PaidSubscription{CustomerID:"cus_a",SubscriptionID:"sub_a",InvoiceID:"in_a",PriceID:p.PriceID,Status:"active",InvoicePaid:true,PaidFrom:now.Add(-time.Hour),PaidThrough:now.Add(time.Hour),ObservedAt:now}
 i:=InvoiceEvidence{CustomerID:s.CustomerID,SubscriptionID:s.SubscriptionID,InvoiceID:s.InvoiceID,PriceID:s.PriceID,Paid:true,PaymentStateComplete:true,PaidFrom:s.PaidFrom,PaidThrough:s.PaidThrough,ObservedAt:now}
 license,e:=IssueLicense(key,p,s,i,s.CustomerID,now);if e!=nil{t.Fatal(e)}
 data:=[]byte("private synthetic archive");digest:=sha256.Sum256(data)
 for _,tc:=range []struct{name,method,path,auth,lic string;status int;mutate func(*testLicenseBackend)}{
 {"paid","GET","/v1/download","Bearer valid",license,200,nil},
 {"no invitation","GET","/v1/download","",license,401,nil},
 {"wrong invitation","GET","/v1/download","Bearer wrong",license,401,nil},
 {"no license","GET","/v1/download","Bearer valid","",401,nil},
 {"forged","GET","/v1/download","Bearer valid",license+"x",403,nil},
 {"refund","GET","/v1/download","Bearer valid",license,403,func(b *testLicenseBackend){b.i.Refunded=true}},
 {"dispute","GET","/v1/download","Bearer valid",license,403,func(b *testLicenseBackend){b.i.Disputed=true}},
 {"canceled","GET","/v1/download","Bearer valid",license,403,func(b *testLicenseBackend){b.s.Status="canceled"}},
 {"other subscription","GET","/v1/download","Bearer valid",license,403,func(b *testLicenseBackend){b.s.SubscriptionID="sub_b";b.i.SubscriptionID="sub_b"}},
 {"other customer","GET","/v1/download","Bearer valid",license,403,func(b *testLicenseBackend){b.customer="cus_b"}},
 {"stale","GET","/v1/download","Bearer valid",license,403,func(b *testLicenseBackend){b.i.ObservedAt=now.Add(-time.Hour)}},
 {"query","GET","/v1/download?file=other","Bearer valid",license,404,nil},
 {"method","POST","/v1/download","Bearer valid",license,405,nil},
 }{t.Run(tc.name,func(t *testing.T){
 b:=&testLicenseBackend{s:s,i:i,customer:s.CustomerID};if tc.mutate!=nil{tc.mutate(b)}
 h,e:=NewBetaDownloadHandler(pub,p,b,data,digest);if e!=nil{t.Fatal(e)}
 r:=httptest.NewRequest(tc.method,tc.path,nil);if tc.auth!=""{r.Header.Set("Authorization",tc.auth)};if tc.lic!=""{r.Header.Set("X-Aevrix-License",tc.lic)}
 w:=httptest.NewRecorder();h.ServeHTTP(w,r)
 if w.Code!=tc.status||w.Header().Get("Cache-Control")!="no-store"{t.Fatal(w.Code)}
 if tc.status==200{if w.Body.String()!=string(data)||w.Header().Get("Content-Type")!="application/zip"{t.Fatal("bad response")}}else if strings.Contains(w.Body.String(),string(data))||w.Header().Get("X-Archive-SHA256")!=""{t.Fatal("archive leaked")}
 })}
 t.Run("digest mismatch",func(t *testing.T){if _,e:=NewBetaDownloadHandler(pub,p,&testLicenseBackend{},data,[32]byte{});e==nil{t.Fatal("accepted wrong digest")}})
 t.Run("live denied",func(t *testing.T){if _,e:=NewBetaDownloadHandler(pub,Policy{PriceID:p.PriceID,LiveMode:true},&testLicenseBackend{},data,digest);e==nil{t.Fatal("accepted live")}})
 t.Run("immutable copy",func(t *testing.T){a:=append([]byte(nil),data...);h,e:=NewBetaDownloadHandler(pub,p,&testLicenseBackend{s:s,i:i,customer:s.CustomerID},a,digest);if e!=nil{t.Fatal(e)};a[0]='X';r:=httptest.NewRequest("GET","/v1/download",nil);r.Header.Set("Authorization","Bearer valid");r.Header.Set("X-Aevrix-License",license);w:=httptest.NewRecorder();h.ServeHTTP(w,r);if w.Code!=200||w.Body.String()!=string(data){t.Fatal("mutated archive")}})
}
