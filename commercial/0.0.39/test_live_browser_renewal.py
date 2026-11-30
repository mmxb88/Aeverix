"""Check the bound buyer's renewal with real local TLS, signed mock ID and SQLite."""
from hashlib import sha256
import time
import unittest

import test_live_browser_delivery
from test_live_webhooks import NOW, event, signed
from server.live_handoff import CANDIDATE_SHA256
from server.live_license import verify_live
from server.live_delivery import LiveDelivery
from server.gateway import Budget


class BrowserRenewalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_live_browser_delivery.BrowserDeliveryTests.setUpClass()

    def test_paid_current_invoice_renews_for_same_authenticated_buyer(self):
        f=test_live_browser_delivery.BrowserDeliveryTests()
        f.setUp(); self.addCleanup(f.doCleanups)
        f.app.delivery.budget=Budget(identity=12)  # one complete scenario, not a production change
        session=f.login()
        previous=f.issue(session)
        trust=f.issuer.trust('cus_A','sub_A')
        prior=verify_live(previous,trust)
        data=f.pay.fixture
        now=int(time.time())
        sub=data['/v1/subscriptions/sub_A']
        sub['latest_invoice']='in_B'
        sub['items']['data'][0].update(current_period_start=now-1,current_period_end=now+7200)
        invoice=data['/v1/invoices/in_B']=dict(data['/v1/invoices/in_A'], id='in_B')
        line=invoice['lines']['data'][0]
        line.update(invoice='in_B',period=dict(start=now-1,end=now+7200))
        data['/v1/invoice_payments']['data'][0]['invoice']='in_B'

        url='/v1/live/license'
        headers={'Cookie':session,'Origin':f.f.origin}
        self.assertEqual(f.request('POST',url,headers=headers)[0],403)
        self.assertEqual(f.pay.rows(),1)
        self.assertEqual(f.pay.inbox.receive(*signed(event('invoice.paid','evt_B','in_B')),now=NOW),'queued')
        invoice['customer']='cus_other'
        self.assertEqual(f.request('POST',url,headers=headers)[0],403)
        invoice['customer']='cus_A'
        self.assertEqual(f.request('GET','/v1/live/download',
                                    headers={'Cookie':session,'X-Aevrix-License':previous})[0],403)
        new=f.issue(session)
        self.assertNotEqual(new,previous)
        self.assertGreater(verify_live(new,trust)['expires_at'],prior['expires_at'])
        self.assertEqual(f.issue(session),new)
        status,_,archive=f.request('GET','/v1/live/download',
                                    headers={'Cookie':session,'X-Aevrix-License':new})
        self.assertEqual(status,200)
        self.assertEqual(sha256(archive).hexdigest(),CANDIDATE_SHA256)
        self.assertEqual(f.pay.rows(),2)
        LiveDelivery(f.pay.path,issuer=f.issuer,authorize_buyer=lambda *args:None).revoke_subscription('sub_A')
        self.assertEqual(f.request('GET','/v1/live/download',
                                    headers={'Cookie':session,'X-Aevrix-License':new})[0],403)

if __name__=='__main__': unittest.main()
