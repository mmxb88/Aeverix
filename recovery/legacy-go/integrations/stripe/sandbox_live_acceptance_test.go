package stripeadapter

import (
 "context"
 "crypto/ed25519"
 "crypto/rand"
 "crypto/sha256"
 "encoding/base64"
 "encoding/hex"
 "encoding/json"
 "net/http"
 "net/http/httptest"
 "os"
 "testing"
 "time"

 "github.com/mmxb8/Aevrix/billing"
)

// TestSandboxLiveAcceptance is opt-in and makes only GET requests to Stripe.
// Never run it with a production key, and never put secrets in Git or CI logs.
// Unlike a fixture replay, it requires a currently paid sandbox subscription.
func TestSandboxLiveAcceptance(t *testing.T) {
 if os.Getenv("AEVRIX_SANDBOX_ACCEPTANCE")!="1" {t.Skip("explicit sandbox acceptance opt-in required")}
 key:=os.Getenv("AEVRIX_STRIPE_TEST_KEY")
 customer:=os.Getenv("AEVRIX_BETA_CUSTOMER")
 subscription:=os.Getenv("AEVRIX_BETA_SUBSCRIPTION")
 price:=os.Getenv("AEVRIX_BETA_PRICE")
 if !validRef(customer,"cus_")||!validRef(subscription,"sub_")||!validRef(price,"price_"){t.Fatal("sandbox identifiers missing or invalid")}
 lookup,err:=NewTestLookup(key);if err!=nil{t.Fatal("sandbox key missing or invalid")}
 policy:=billing.Policy{PriceID:price}
 var seed,secret [32]byte
 if _,err:=rand.Read(seed[:]);err!=nil{t.Fatal("seed generation failed")}
 if _,err:=rand.Read(secret[:]);err!=nil{t.Fatal("invitation generation failed")}
 invitation:=base64.RawURLEncoding.EncodeToString(secret[:])
 digest:=sha256.Sum256([]byte(invitation))
 bindings,err:=json.Marshal([]map[string]string{{"token_sha256":hex.EncodeToString(digest[:]),"customer_id":customer,"subscription_id":subscription}})
 if err!=nil{t.Fatal("binding generation failed")}
 cfg,err:=billing.NewBetaServer(hex.EncodeToString(seed[:]),price,string(bindings),func(ctx context.Context,c,s string)(billing.PaidSubscription,billing.InvoiceEvidence,error){
 return lookup.Lookup(ctx,policy,c,s)
 })
 if err!=nil{t.Fatal("sandbox server configuration failed")}
 // httptest listens on an ephemeral loopback port. No public deployment.
 server:=httptest.NewServer(cfg.Handler);defer server.Close()
 client:=&http.Client{Timeout:10*time.Second}
 issue:=func(token string,expected int)string{
  t.Helper()
  req,err:=http.NewRequest(http.MethodPost,server.URL+"/v1/license",nil);if err!=nil{t.Fatal("request failed")}
  req.Header.Set("Authorization","Bearer "+token)
  res,err:=client.Do(req);if err!=nil{t.Fatal("loopback request failed")};defer res.Body.Close()
  if res.StatusCode!=expected{t.Fatalf("unexpected HTTP status: got %d want %d",res.StatusCode,expected)}
  if expected!=http.StatusOK{return ""}
  if res.Header.Get("Cache-Control")!="no-store"{t.Fatal("missing no-store")}
  var result struct{License string}
  if err:=json.NewDecoder(res.Body).Decode(&result);err!=nil||result.License==""{t.Fatal("invalid license response")}
  return result.License
 }
 issue("invalid",http.StatusUnauthorized)
 token:=issue(invitation,http.StatusOK)
 pub:=ed25519.NewKeyFromSeed(seed[:]).Public().(ed25519.PublicKey)
 claims,err:=billing.VerifyLicense(pub,policy,customer,token,time.Now())
 if err!=nil||claims.SubscriptionID!=subscription||claims.LiveMode{t.Fatal("license verification failed")}
 if _,err:=billing.VerifyLicense(pub,policy,"cus_wrong",token,time.Now());err==nil{t.Fatal("wrong customer accepted")}
 if _,err:=billing.VerifyLicense(pub,policy,customer,token,time.Unix(claims.ExpiresAt,0));err==nil{t.Fatal("expired license accepted")}
 t.Log("sandbox live read + loopback HTTP license issuance and verification succeeded")
}
