"""Synthetic verification for an unspecified USD price, without changing Stripe."""
from copy import deepcopy
import unittest

from server.beta import Denied
from server.stripe_money_policy import checkout_total, invoice_total


class InheritedTaxTests(unittest.TestCase):
    def setUp(self):
        self.price=dict(id='price_fixture',currency='usd',tax_behavior='unspecified')
        self.auto=dict(enabled=True,status='complete')
        self.checkout=dict(currency='usd',automatic_tax=self.auto,
                           total_details=dict(amount_tax=285,amount_discount=0,amount_shipping=0))
        self.item=dict(price=self.price,amount_tax=285,amount_discount=0)
        exclusive=dict(amount=285,tax_behavior='exclusive')
        self.line=dict(taxes=[exclusive])
        self.invoice=dict(currency='usd',automatic_tax=self.auto,total_taxes=[exclusive],
                          total_excluding_tax=1900,subtotal_excluding_tax=1900,total_discount_amounts=[],
                          total_pretax_credit_amounts=[],starting_balance=0,amount_shipping=0,amount_overpaid=0)

    def test_requires_checkout_authoritative_exclusive_math(self):
        self.assertEqual(checkout_total(self.checkout,self.item,1900,live=True),2185)
        for update in ({'currency':'eur'},{'automatic_tax':dict(enabled=True,status='requires_location_inputs')},
                       {'automatic_tax':dict(enabled=False,status='complete')}):
            with self.subTest(update=update), self.assertRaises(Denied):
                checkout_total(self.checkout|update,self.item,1900,live=True)
        for behavior in ('inclusive',None,'unrecognized'):
            with self.subTest(behavior=behavior), self.assertRaises(Denied):
                checkout_total(self.checkout,self.item|{'price':self.price|{'tax_behavior':behavior}},1900,live=True)
        for tax in (284,0,True):
            with self.subTest(tax=tax), self.assertRaises(Denied):
                checkout_total(self.checkout,self.item|{'amount_tax':tax},1900,live=True)
        with self.assertRaises(Denied):
            checkout_total(self.checkout,self.item,1900,live=False)

    def test_matches_aggregate_and_line_and_denies_inclusive_or_unconfirmed(self):
        self.assertEqual(invoice_total(self.invoice,self.line,self.price,1900,live=True),2185)
        for update in ({'currency':'eur'},{'total_excluding_tax':1800},
                       {'total_taxes':[dict(amount=284,tax_behavior='exclusive')]},
                       {'total_taxes':[dict(amount=285,tax_behavior='inclusive')]},
                       {'automatic_tax':dict(enabled=True,status='failed')}):
            with self.subTest(update=update), self.assertRaises(Denied):
                invoice_total(self.invoice|update,self.line,self.price,1900,live=True)
        with self.assertRaises(Denied):
            invoice_total(self.invoice,self.line,self.price|{'tax_behavior':'inclusive'},1900,live=True)
        with self.assertRaises(Denied):
            invoice_total(self.invoice,self.line,self.price,1900,live=False)
