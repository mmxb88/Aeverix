package stripeadapter

import (
 "context"
 "errors"
 "strings"
 "time"

 "github.com/mmxb8/Aevrix/billing"
 stripe "github.com/stripe/stripe-go/v87"
)

// TestLookup is intentionally restricted to sandbox credentials. It exposes
// only retrieval functions, not Stripe mutation APIs. The calling server must
// obtain subscriptionID from a trusted customer-to-subscription mapping.
type TestLookup struct {
 subscription func(context.Context,string,*stripe.SubscriptionRetrieveParams)(*stripe.Subscription,error)
 invoice func(context.Context,string,*stripe.InvoiceRetrieveParams)(*stripe.Invoice,error)
 intent func(context.Context,string,*stripe.PaymentIntentRetrieveParams)(*stripe.PaymentIntent,error)
 charge func(context.Context,string,*stripe.ChargeRetrieveParams)(*stripe.Charge,error)
}

var ErrLookupUnavailable = errors.New("Stripe payment lookup unavailable")

func NewTestLookup(key string) (*TestLookup,error) {
 if !(strings.HasPrefix(key,"sk_test_") || strings.HasPrefix(key,"rk_test_")) || len(key)<16 || len(key)>512 || strings.TrimSpace(key)!=key {return nil,ErrLookupUnavailable}
 c:=stripe.NewClient(key)
 return &TestLookup{c.V1Subscriptions.Retrieve,c.V1Invoices.Retrieve,c.V1PaymentIntents.Retrieve,c.V1Charges.Retrieve},nil
}

func validRef(v,prefix string)bool{
 if !strings.HasPrefix(v,prefix)||len(v)<=len(prefix)||len(v)>128{return false}
 for _,r:=range v[len(prefix):]{if !(r>='a'&&r<='z'||r>='A'&&r<='Z'||r>='0'&&r<='9'||r=='_'){return false}}
 return true
}

// Lookup reads fresh objects and passes them through the narrow normalizer.
// It never caches payment evidence, creates charges, or accepts live mode.
// A separate authentication/mapping layer and actual sandbox testing remain required.
func (l *TestLookup) Lookup(ctx context.Context,p billing.Policy,customer,subscriptionID string)(billing.PaidSubscription,billing.InvoiceEvidence,error){
 fail:=func(e error)(billing.PaidSubscription,billing.InvoiceEvidence,error){return billing.PaidSubscription{},billing.InvoiceEvidence{},e}
 if l==nil||l.subscription==nil||l.invoice==nil||l.intent==nil||l.charge==nil||p.LiveMode||!validRef(customer,"cus_")||!validRef(subscriptionID,"sub_")||!validRef(p.PriceID,"price_"){return fail(billing.ErrNotEntitled)}
 ctx,cancel:=context.WithTimeout(ctx,5*time.Second);defer cancel()
 observed:=time.Now()
 if ctx.Err()!=nil{return fail(ErrLookupUnavailable)}
 s,err:=l.subscription(ctx,subscriptionID,nil)
 if err!=nil||ctx.Err()!=nil{return fail(ErrLookupUnavailable)}
 if s==nil||s.ID!=subscriptionID||s.Livemode||s.Customer==nil||s.Customer.ID!=customer||string(s.Status)!="active"||s.LatestInvoice==nil||!validRef(s.LatestInvoice.ID,"in_"){return fail(billing.ErrNotEntitled)}
 ip:=&stripe.InvoiceRetrieveParams{};ip.AddExpand("payments")
 in,err:=l.invoice(ctx,s.LatestInvoice.ID,ip)
 if err!=nil||ctx.Err()!=nil{return fail(ErrLookupUnavailable)}
 if in==nil||in.ID!=s.LatestInvoice.ID||in.Livemode||in.Customer==nil||in.Customer.ID!=customer||in.Payments==nil||in.Payments.HasMore||len(in.Payments.Data)!=1{return fail(billing.ErrNotEntitled)}
 pay:=in.Payments.Data[0]
 if pay==nil||pay.Payment==nil||string(pay.Payment.Type)!="payment_intent"||pay.Payment.PaymentIntent==nil||!validRef(pay.Payment.PaymentIntent.ID,"pi_"){return fail(billing.ErrNotEntitled)}
 id:=pay.Payment.PaymentIntent.ID
 pi,err:=l.intent(ctx,id,nil)
 if err!=nil||ctx.Err()!=nil{return fail(ErrLookupUnavailable)}
 if pi==nil||pi.ID!=id||pi.Livemode||pi.Customer==nil||pi.Customer.ID!=customer||pi.LatestCharge==nil||!validRef(pi.LatestCharge.ID,"ch_"){return fail(billing.ErrNotEntitled)}
 ch,err:=l.charge(ctx,pi.LatestCharge.ID,nil)
 if err!=nil||ctx.Err()!=nil{return fail(ErrLookupUnavailable)}
 if ch==nil||ch.ID!=pi.LatestCharge.ID{return fail(billing.ErrNotEntitled)}
 return NormalizePaidSubscription(p,customer,s,in,pi,ch,observed,time.Now())
}
