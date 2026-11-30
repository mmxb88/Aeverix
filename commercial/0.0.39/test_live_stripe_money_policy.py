"""Synthetic authenticated provider objects. No real tax or transfer calls."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from server.beta import Denied
import test_checkout_binding
import test_live_license


class StripeMoneyTests(unittest.TestCase):
    def test_checkout_exact_provider_reported_tax(self):
        f=test_checkout_binding.CheckoutBindingTests()
        f.setUp(); self.addCleanup(f.doCleanups)
        f.binding.start(f.create)
        f.extra=dict(amount_total=2185,automatic_tax=dict(enabled=True,status='complete'),
                     total_details=dict(amount_discount=0,amount_shipping=0,amount_tax=285))
        def items(session):
            once=f.items(session)
            item=once['data'][0]
            item.update(amount_tax=285,amount_discount=0,amount_total=2185)
            item['price']['tax_behavior']='exclusive'
            return once
        for invalid in ({'amount_total':2186}, {'automatic_tax':{'enabled':True,'status':'failed'}},
                        {'total_details':dict(amount_discount=1,amount_shipping=0,amount_tax=285)},
                        {'total_details':dict(amount_discount=0,amount_shipping=0,amount_tax=True)}):
            original=f.extra; f.extra=f.extra|invalid
            with self.assertRaises(Denied): f.binding.verify_checkout(f.paid,items)
            f.extra=original
        def wrong_line(session):
            obj=items(session); obj['data'][0]['amount_tax']=284; return obj
        with self.assertRaises(Denied): f.binding.verify_checkout(f.paid,wrong_line)
        self.assertEqual(f.binding.verify_checkout(f.paid,items),('in_A','cus_A','sub_A'))

    def test_exact_invoice_payment_chain_and_refuses_mismatches(self):
        f=test_live_license.LiveLicenseTests()
        f.setUp(); self.addCleanup(f.doCleanups)
        d=f.data
        d['/v1/subscriptions/sub_A']['items']['data'][0]['price']['tax_behavior']='exclusive'
        invoice=d['/v1/invoices/in_A']
        taxes=[dict(amount=95,tax_behavior='exclusive'),dict(amount=190,tax_behavior='exclusive')]
        invoice.update(amount_paid=2185,amount_due=2185,total=2185,total_taxes=deepcopy(taxes),
            automatic_tax=dict(enabled=True,status='complete'), total_excluding_tax=1900,
            subtotal_excluding_tax=1900,total_discount_amounts=[], total_pretax_credit_amounts=[],
            starting_balance=0,amount_shipping=0,amount_overpaid=0)
        invoice['lines']['data'][0]['taxes']=taxes
        d['/v1/invoice_payments']['data'][0].update(amount_paid=2185,amount_requested=2185)
        d['/v1/payment_intents/pi_A'].update(amount=2185,amount_received=2185)
        d['/v1/charges/ch_A'].update(amount=2185,amount_captured=2185)
        ok=deepcopy(d)
        for key,change in [('/v1/invoices/in_A',dict(total=2186)),
              ('/v1/invoices/in_A',dict(total_excluding_tax=1899)),
              ('/v1/invoices/in_A',dict(total_discount_amounts=[{}])),
              ('/v1/invoices/in_A',dict(amount_overpaid=1)),
              ('/v1/invoices/in_A',dict(total_taxes=[dict(amount=285,tax_behavior='exclusive')])),
              ('/v1/invoices/in_A',dict(total_taxes=[dict(amount=95,tax_behavior='inclusive'),dict(amount=190,tax_behavior='exclusive')])),
              ('/v1/payment_intents/pi_A',dict(amount_received=2184)),
              ('/v1/charges/ch_A',dict(amount_refunded=1)),
              ('/v1/charges/ch_A',dict(amount_captured=2184))]:
            f.data=deepcopy(ok); f.data[key].update(change)
            with self.assertRaises(Denied): f.issue()
        f.data=ok
        evidence,now=f.issuer.check_invoice('cus_A','sub_A','in_A')
        self.assertTrue(evidence.paid)
        self.assertTrue(f.issue())
