package billing

import "time"

// InvoiceEvidence is a normalized server-side snapshot, not a Stripe API
// response or a cryptographic proof. The trusted adapter must retrieve the
// matching invoice, subscription line and payment/refund/dispute state.
// Unknown or incomplete payment state must leave PaymentStateComplete false.
type InvoiceEvidence struct {
 CustomerID, SubscriptionID, InvoiceID, PriceID string
 LiveMode, Paid, PaymentStateComplete, Refunded, Disputed bool
 PaidFrom, PaidThrough, ObservedAt time.Time
}

// EvaluateWithInvoice requires an authenticated customer binding and matching,
// fresh invoice evidence before using the lower-level entitlement policy.
// Callers must not construct either snapshot from client input or redirects.
func EvaluateWithInvoice(p Policy, s PaidSubscription, i InvoiceEvidence, authenticatedCustomerID string, now time.Time) (Entitlement, error) {
 if authenticatedCustomerID != s.CustomerID || i.CustomerID != s.CustomerID || i.SubscriptionID != s.SubscriptionID || i.InvoiceID != s.InvoiceID || i.PriceID != s.PriceID || i.LiveMode != s.LiveMode || !i.Paid || !i.PaymentStateComplete || i.Refunded || i.Disputed || i.ObservedAt.IsZero() || i.ObservedAt.After(now) || now.Sub(i.ObservedAt) > 5*time.Minute || !i.PaidFrom.Equal(s.PaidFrom) || !i.PaidThrough.Equal(s.PaidThrough) {
  return Entitlement{}, ErrNotEntitled
 }
 return Evaluate(p, s, now)
}
