// Command aevrix-invite provisions a sandbox invitation for an operator-verified
// customer and subscription. It never prints the invitation or writes to Stripe.
package main

import (
 "context"
 "log"
 "os"
 "path/filepath"
 "time"

 "github.com/mmxb8/Aevrix/billing"
 adapter "github.com/mmxb8/Aevrix/integrations/stripe"
)

func main(){if !run(){os.Exit(1)}}

func run()bool{
 if os.Getenv("AEVRIX_INVITE_ENABLE")!="sandbox-admin"{log.Fatal("sandbox administrator opt-in required")}
 lookup,err:=adapter.NewTestLookup(os.Getenv("AEVRIX_STRIPE_TEST_KEY"));if err!=nil{log.Fatal("invalid sandbox lookup configuration")}
 p:=billing.Policy{PriceID:os.Getenv("AEVRIX_BETA_PRICE")}
 ctx,cancel:=context.WithTimeout(context.Background(),10*time.Second);defer cancel()
 token,binding,err:=billing.ProvisionBetaInvitation(ctx,p,os.Getenv("AEVRIX_BETA_CUSTOMER"),os.Getenv("AEVRIX_BETA_SUBSCRIPTION"),func(ctx context.Context,c,s string)(billing.PaidSubscription,billing.InvoiceEvidence,error){return lookup.Lookup(ctx,p,c,s)})
 if err!=nil{log.Fatal("invitation not provisioned")}
 path:=os.Getenv("AEVRIX_INVITE_OUTPUT_DIR")
 if path==""||!filepath.IsAbs(path){log.Fatal("absolute private output directory required")}
 // Require a new directory under an operator-controlled private parent.
 // No overwriting, no public token output, no automatic customer delivery.
 if err=os.Mkdir(path,0700);err!=nil{log.Fatal("private output directory unavailable")}
 ok:=false
 defer func(){if !ok{_ =os.Remove(filepath.Join(path,"invitation.txt"));_ =os.Remove(filepath.Join(path,"binding.json"));_ =os.Remove(path)}}()
 if writePrivate(filepath.Join(path,"invitation.txt"),[]byte(token+"\n"))!=nil||writePrivate(filepath.Join(path,"binding.json"),binding)!=nil{
  // log.Fatal would bypass deferred cleanup.
  log.Print("private output failed; incomplete files will be removed");return false
 }
 ok=true
 log.Print("sandbox invitation provisioned; deliver only through a verified private channel")
 return true
}

func writePrivate(path string,data []byte)error{
 f,err:=os.OpenFile(path,os.O_WRONLY|os.O_CREATE|os.O_EXCL,0600);if err!=nil{return err}
 if _,err=f.Write(data);err!=nil{_ =f.Close();return err}
 if err=f.Sync();err!=nil{_ =f.Close();return err}
 return f.Close()
}
