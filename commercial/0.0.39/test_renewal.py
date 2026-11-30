import concurrent.futures
import json
import unittest
from unittest.mock import patch

from server.audit import AuditError
from server.beta import Denied
from server.renewal import prepare, process
from server.stripe_lookup import Unavailable
from test_webhooks import NOW, SECRET, signed
import test_fulfillment


class RenewalTests(unittest.TestCase):
    def setUp(self):
        self.f = test_fulfillment.FulfillmentTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.queue(); self.f.run_plan()
        self.dir = self.f.root/'renewals'; self.dir.mkdir(mode=0o700)
        self.invoice = 'in_CheckoutReplay'
        self.plan = prepare(self.dir, self.f.store, 'cus_Replay', 'sub_Replay', self.invoice)
        self.token = json.loads(self.plan.read_text())['token']
        self.f.calls.clear()

    def receipt(self, invoice=None):
        obj = dict(object='event', id='evt_invoice', type='invoice.paid', livemode=False,
                   data={'object':dict(object='invoice', id=invoice or self.invoice, livemode=False)})
        return self.f.inbox.receive(*signed(obj), SECRET, now=NOW)

    def renew(self):
        return process(self.dir, self.invoice, self.f.inbox, self.f.store, self.f.get,
                       'price_Replay', 'prod_Replay')

    def test_requires_signed_invoice_receipt(self):
        with self.assertRaises(Denied): self.renew()
        self.assertEqual(self.f.calls, [])
        self.assertEqual(self.f.store.audit_checkpoint()[0], 1)

    def test_renew_and_reopen_retry(self):
        self.receipt(); self.assertEqual(self.renew(), 'renewed')
        before = self.f.rows()
        self.assertEqual(self.f.store.auth(self.token), ('cus_Replay','sub_Replay'))
        with self.assertRaises(Denied): self.f.store.auth(self.f.token)
        self.assertEqual(before[0][4], min(self.f.now+30*86400, self.f.data['subscription']['items']['data'][0]['current_period_end']))
        self.f.reopen(self.f.store.audit_checkpoint())
        self.f.now += 1
        self.assertEqual(self.renew(), 'already_renewed')
        self.assertEqual(self.f.rows(), before)
        self.assertEqual(self.f.store.audit_checkpoint()[0], 2)
        self.assertEqual(len(self.f.calls), 10)

    def test_concurrent_rotation_once(self):
        self.receipt()
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            result = list(pool.map(lambda _: self.renew(), range(12)))
        self.assertEqual(result.count('renewed'), 1)
        self.assertEqual(result.count('already_renewed'), 11)
        self.assertEqual(self.f.store.audit_checkpoint()[0], 2)

    def test_unpaid_refunded_and_noncurrent_invoice(self):
        self.receipt(); before = self.f.rows()
        self.f.data['invoice']['status']='open'
        with self.assertRaises(Denied): self.renew()
        self.f.data['invoice']['status']='paid'
        self.f.data['charge']['amount_refunded']=100
        with self.assertRaises(Denied): self.renew()
        self.f.data['charge']['amount_refunded']=0
        other = 'in_Other'
        prepare(self.dir,self.f.store,'cus_Replay','sub_Replay',other)
        self.f.inbox.receive(*signed(dict(object='event',id='evt_other',type='invoice.paid',livemode=False,
                    data={'object':dict(object='invoice',id=other,livemode=False)})),SECRET,now=NOW)
        with self.assertRaises(Denied): process(self.dir,other,self.f.inbox,self.f.store,self.f.get,'price_Replay','prod_Replay')
        self.assertEqual(self.f.rows(),before)

    def test_revoked_or_changed_previous_refused(self):
        self.receipt(); self.f.store.rotate('sub_Replay', 60)
        with self.assertRaises(Denied): self.renew()
        self.f.store.revoke('sub_Replay')
        with self.assertRaises(Denied): self.renew()
        self.assertEqual(self.f.store.audit_checkpoint()[0],3)

    def test_audit_failure_rolls_back(self):
        self.receipt(); before=self.f.rows()
        with patch.object(self.f.audit,'append',side_effect=AuditError('fixture')):
            with self.assertRaises(AuditError): self.renew()
        self.assertEqual(self.f.rows(),before)
        self.assertEqual(self.renew(),'renewed')

    def test_plan_exclusive_and_transport_failure(self):
        self.receipt(); before=self.plan.read_bytes()
        with self.assertRaises(Denied): prepare(self.dir,self.f.store,'cus_Replay','sub_Replay',self.invoice)
        self.assertEqual(self.plan.read_bytes(),before)
        with patch.object(self.f,'get',side_effect=Unavailable('fixture')):
            with self.assertRaises(Unavailable): self.renew()
        self.assertEqual(self.renew(),'renewed')

    def test_expired_previous_can_renew_and_retry_does_not_extend(self):
        self.receipt()
        # Advance past the old 24-hour invitation; update synthetic paid period.
        self.f.now+=86400
        item=self.f.data['subscription']['items']['data'][0]
        begin,end=self.f.now-1,self.f.now+31*86400
        item.update(current_period_start=begin,current_period_end=end)
        self.f.data['invoice']['lines']['data'][0]['period']=dict(start=begin,end=end)
        self.assertEqual(self.renew(),'renewed')
        self.assertEqual(self.f.rows()[0][4],self.f.now+30*86400)
        self.f.now+=30*86400
        with self.assertRaises(Denied): self.renew()

    def test_distinct_paid_renewal_invoice_after_previous_period(self):
        self.f.now += 86400
        invoice = 'in_RenewedReplay'
        self.f.data['subscription']['latest_invoice'] = invoice
        self.f.data['invoice']['id'] = invoice
        self.f.data['invoice']['lines']['data'][0]['invoice'] = invoice
        self.f.data['payments']['data'][0]['invoice'] = invoice
        begin, end = self.f.now-1, self.f.now+30*86400
        self.f.data['subscription']['items']['data'][0].update(current_period_start=begin,current_period_end=end)
        self.f.data['invoice']['lines']['data'][0]['period'] = dict(start=begin,end=end)
        get = self.f.get
        def transport(path, query, timeout):
            if path == '/v1/invoices/'+invoice: path = '/v1/invoices/in_CheckoutReplay'
            return get(path, query, timeout)
        self.f.get = transport
        self.receipt()
        with self.assertRaises(Denied): self.renew()
        self.f.inbox.receive(*signed(dict(object='event',id='evt_newinvoice',type='invoice.paid',livemode=False,
                    data={'object':dict(object='invoice',id=invoice,livemode=False)})),SECRET,now=NOW)
        new_plan = prepare(self.dir,self.f.store,'cus_Replay','sub_Replay',invoice)
        self.invoice = invoice
        self.assertEqual(self.renew(),'renewed')
        self.assertEqual(self.f.store.auth(json.loads(new_plan.read_text())['token']),('cus_Replay','sub_Replay'))
        self.assertEqual(self.f.store.audit_checkpoint()[0],2)
