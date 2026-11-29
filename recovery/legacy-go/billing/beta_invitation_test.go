package billing

import (
 "context"
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "errors"
 "testing"
 "time"
)

func TestProvisionBetaInvitation(t *testing.T){
 p:=Policy{PriceID:"price_test"}
 now:=time.Now().Add(-time.Second)
 s:=PaidSubscription{CustomerID:"cus_test",SubscriptionID:"sub_test",InvoiceID:"in_test",PriceID:p.PriceID,Status:"active",InvoicePaid:true,PaidFrom:now.Add(-time.Hour),PaidThrough:now.Add(time.Hour),ObservedAt:now}
 i:=InvoiceEvidence{CustomerID:s.CustomerID,SubscriptionID:s.SubscriptionID,InvoiceID:s.InvoiceID,PriceID:s.PriceID,Paid:true,PaymentStateComplete:true,PaidFrom:s.PaidFrom,PaidThrough:s.PaidThrough,ObservedAt:now}
 lookup:=func(context.Context,string,string)(PaidSubscription,InvoiceEvidence,error){return s,i,nil}
 t.Run("valid binding",func(t *testing.T){
  token,binding,err:=ProvisionBetaInvitation(context.Background(),p,s.CustomerID,s.SubscriptionID,lookup)
  if err!=nil||len(token)!=43{t.Fatal("provisioning failed")}
  var rows []map[string]string
  digest:=sha256.Sum256([]byte(token))
  if json.Unmarshal(binding,&rows)!=nil||len(rows)!=1||len(rows[0])!=3||rows[0]["token_sha256"]!=hex.EncodeToString(digest[:])||rows[0]["customer_id"]!=s.CustomerID||rows[0]["subscription_id"]!=s.SubscriptionID{t.Fatal("binding mismatch")}
  b,err:=NewBetaBackend([]BetaBinding{{digest,s.CustomerID,s.SubscriptionID}},lookup);if err!=nil{t.Fatal(err)}
  if c,e:=b.Authenticate(context.Background(),token);e!=nil||c!=s.CustomerID{t.Fatal("invitation rejected")}
  second,_,err:=ProvisionBetaInvitation(context.Background(),p,s.CustomerID,s.SubscriptionID,lookup);if err!=nil||second==token{t.Fatal("token reused")}
 })
 for _,tc:=range []struct{name string;change func(*Policy,*PaidSubscription,*InvoiceEvidence);customer,subscription string;failure bool}{
  {"refund",func(_ *Policy,_ *PaidSubscription,i *InvoiceEvidence){i.Refunded=true},"cus_test","sub_test",false},
  {"dispute",func(_ *Policy,_ *PaidSubscription,i *InvoiceEvidence){i.Disputed=true},"cus_test","sub_test",false},
  {"unpaid",func(_ *Policy,_ *PaidSubscription,i *InvoiceEvidence){i.Paid=false},"cus_test","sub_test",false},
  {"incomplete",func(_ *Policy,_ *PaidSubscription,i *InvoiceEvidence){i.PaymentStateComplete=false},"cus_test","sub_test",false},
  {"canceled",func(_ *Policy,s *PaidSubscription,_ *InvoiceEvidence){s.Status="canceled"},"cus_test","sub_test",false},
  {"stale",func(_ *Policy,_ *PaidSubscription,i *InvoiceEvidence){i.ObservedAt=now.Add(-time.Hour)},"cus_test","sub_test",false},
  {"wrong price",func(p *Policy,_ *PaidSubscription,_ *InvoiceEvidence){p.PriceID="price_other"},"cus_test","sub_test",false},
  {"live",func(p *Policy,_ *PaidSubscription,_ *InvoiceEvidence){p.LiveMode=true},"cus_test","sub_test",false},
  {"wrong subscription",nil,"cus_test","sub_other",false},
  {"wrong customer",nil,"cus_other","sub_test",false},
  {"transport failure",nil,"cus_test","sub_test",true},
 }{t.Run(tc.name,func(t *testing.T){
  pp,ss,ii:=p,s,i;if tc.change!=nil{tc.change(&pp,&ss,&ii)}
  l:=func(context.Context,string,string)(PaidSubscription,InvoiceEvidence,error){if tc.failure{return ss,ii,errors.New("transport")};return ss,ii,nil}
  token,binding,err:=ProvisionBetaInvitation(context.Background(),pp,tc.customer,tc.subscription,l)
  if err==nil||token!=""||binding!=nil{t.Fatal("invalid provisioning accepted")}
 })}
 t.Run("canceled context",func(t *testing.T){ctx,cancel:=context.WithCancel(context.Background());cancel();token,binding,err:=ProvisionBetaInvitation(ctx,p,s.CustomerID,s.SubscriptionID,lookup);if err==nil||token!=""||binding!=nil{t.Fatal("canceled context accepted")}})
}
