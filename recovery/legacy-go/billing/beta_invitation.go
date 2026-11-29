package billing

import (
 "context"
 "crypto/rand"
 "crypto/sha256"
 "encoding/base64"
 "encoding/hex"
 "encoding/json"
 "time"
)

// ProvisionBetaInvitation is an administrator-only operation. The supplied
// customer/subscription must come from a trusted operator, not a browser
// redirect. A fresh lookup must establish eligibility before generating a
// credential. The returned binding contains only the digest, never the token.
// Callers must deliver the secret via an authenticated private channel.
func ProvisionBetaInvitation(ctx context.Context,p Policy,customer,subscription string,lookup BetaLookup)(token string,bindingJSON []byte,err error){
 if p.LiveMode||!stripeID(p.PriceID,"price_")||!stripeID(customer,"cus_")||!stripeID(subscription,"sub_")||lookup==nil{return "",nil,ErrBetaUnauthorized}
 ctx,cancel:=context.WithTimeout(ctx,5*time.Second);defer cancel()
 if ctx.Err()!=nil{return "",nil,ErrBetaUnauthorized}
 s,i,err:=lookup(ctx,customer,subscription)
 if err!=nil||ctx.Err()!=nil||s.SubscriptionID!=subscription||i.SubscriptionID!=subscription{return "",nil,ErrBetaUnauthorized}
 if _,err=EvaluateWithInvoice(p,s,i,customer,time.Now());err!=nil{return "",nil,ErrBetaUnauthorized}
 var secret [32]byte
 if _,err=rand.Read(secret[:]);err!=nil{return "",nil,ErrBetaUnauthorized}
 token=base64.RawURLEncoding.EncodeToString(secret[:])
 digest:=sha256.Sum256([]byte(token))
 if ctx.Err()!=nil{return "",nil,ErrBetaUnauthorized}
 bindingJSON,err=json.Marshal([]map[string]string{{"token_sha256":hex.EncodeToString(digest[:]),"customer_id":customer,"subscription_id":subscription}})
 if err!=nil{return "",nil,ErrBetaUnauthorized}
 return token,bindingJSON,nil
}
