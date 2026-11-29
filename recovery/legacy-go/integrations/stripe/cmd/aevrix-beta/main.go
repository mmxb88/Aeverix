// Command aevrix-beta runs an explicitly enabled loopback sandbox server.
// It does not implement public signup, checkout, webhook processing or delivery.
package main

import (
 "context"
 "errors"
 "log"
 "net/http"
 "os"
 "os/signal"
 "syscall"
 "time"

 "github.com/mmxb8/Aevrix/billing"
 adapter "github.com/mmxb8/Aevrix/integrations/stripe"
)

func main(){
 if os.Getenv("AEVRIX_BETA_ENABLE")!="sandbox-loopback"{log.Fatal("sandbox opt-in required")}
 lookup,err:=adapter.NewTestLookup(os.Getenv("AEVRIX_STRIPE_TEST_KEY"));if err!=nil{log.Fatal("invalid sandbox lookup configuration")}
 price:=os.Getenv("AEVRIX_BETA_PRICE")
 policy:=billing.Policy{PriceID:price,LiveMode:false}
 server,err:=billing.NewBetaServer(os.Getenv("AEVRIX_BETA_SEED_HEX"),price,os.Getenv("AEVRIX_BETA_BINDINGS_JSON"),func(ctx context.Context,customer,sub string)(billing.PaidSubscription,billing.InvoiceEvidence,error){return lookup.Lookup(ctx,policy,customer,sub)})
 if err!=nil{log.Fatal("invalid beta server configuration")}
 ctx,stop:=signal.NotifyContext(context.Background(),os.Interrupt,syscall.SIGTERM);defer stop()
 done:=make(chan error,1)
 go func(){done<-server.ListenAndServe()}()
 select{
 case err:=<-done:if err!=nil&&!errors.Is(err,http.ErrServerClosed){log.Fatal("beta listener failed")}
 case <-ctx.Done():
  deadline,cancel:=context.WithTimeout(context.Background(),10*time.Second);defer cancel()
  if server.Shutdown(deadline)!=nil{_ =server.Close();log.Fatal("beta shutdown failed")}
  if err:=<-done;err!=nil&&!errors.Is(err,http.ErrServerClosed){log.Fatal("beta listener failed")}
 }
}
