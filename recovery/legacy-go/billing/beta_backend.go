package billing

import (
 "context"
 "crypto/sha256"
 "encoding/base64"
 "errors"
)

// BetaBinding is provisioned by an administrator, never by a client. Tokens
// must be generated with crypto/rand (32 bytes), then base64url encoded.
// Store only the SHA-256 digest of the encoded token in the private config.
type BetaBinding struct {
 TokenDigest [32]byte
 CustomerID, SubscriptionID string
}
type BetaLookup func(context.Context,string,string)(PaidSubscription,InvoiceEvidence,error)

// BetaBackend is an immutable allowlist for an invite-only sandbox. Rotate
// credentials by replacing the backend; it is not a customer identity system.
type BetaBackend struct {
 tokens map[[32]byte]string
 subscriptions map[string]string
 lookup BetaLookup
}
var ErrBetaUnauthorized = errors.New("beta authorization failed")

func NewBetaBackend(bindings []BetaBinding, lookup BetaLookup)(*BetaBackend,error){
 if len(bindings)==0||len(bindings)>1000||lookup==nil{return nil,ErrBetaUnauthorized}
 b:=&BetaBackend{make(map[[32]byte]string),make(map[string]string),lookup}
 seen:=make(map[string]bool)
 for _,v:=range bindings{
  if v.TokenDigest==([32]byte{})||!stripeID(v.CustomerID,"cus_")||!stripeID(v.SubscriptionID,"sub_")||seen[v.SubscriptionID]{return nil,ErrBetaUnauthorized}
  if _,ok:=b.tokens[v.TokenDigest];ok{return nil,ErrBetaUnauthorized}
  if _,ok:=b.subscriptions[v.CustomerID];ok{return nil,ErrBetaUnauthorized}
  b.tokens[v.TokenDigest]=v.CustomerID;b.subscriptions[v.CustomerID]=v.SubscriptionID;seen[v.SubscriptionID]=true
 }
 return b,nil
}
func(b *BetaBackend)Authenticate(ctx context.Context,token string)(string,error){
 if b==nil||ctx.Err()!=nil||len(token)!=43{return "",ErrBetaUnauthorized}
 raw,err:=base64.RawURLEncoding.Strict().DecodeString(token);if err!=nil||len(raw)!=32||base64.RawURLEncoding.EncodeToString(raw)!=token{return "",ErrBetaUnauthorized}
 customer,ok:=b.tokens[sha256.Sum256([]byte(token))];if !ok{return "",ErrBetaUnauthorized};return customer,nil
}
func(b *BetaBackend)Lookup(ctx context.Context,customer string)(PaidSubscription,InvoiceEvidence,error){
 fail:=func()(PaidSubscription,InvoiceEvidence,error){return PaidSubscription{},InvoiceEvidence{},ErrBetaUnauthorized}
 if b==nil||ctx.Err()!=nil{return fail()}
 id,ok:=b.subscriptions[customer];if !ok{return fail()}
 s,i,err:=b.lookup(ctx,customer,id)
 if err!=nil||ctx.Err()!=nil||s.CustomerID!=customer||i.CustomerID!=customer||s.SubscriptionID!=id||i.SubscriptionID!=id||s.LiveMode||i.LiveMode{return fail()}
 return s,i,nil
}
