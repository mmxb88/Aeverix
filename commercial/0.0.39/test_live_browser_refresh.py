"""A paid month outlasts a 24h token; verify with synthetic provider state."""
from hashlib import sha256
import time
import unittest
from unittest.mock import patch

from license_guard import MAX_LIFETIME, LicenseError
from server.gateway import Budget
from server.live_delivery import LiveDelivery
from server.live_handoff import CANDIDATE_SHA256
from server.live_license import verify_live
import test_live_browser_delivery


class BrowserRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_live_browser_delivery.BrowserDeliveryTests.setUpClass()

    def setup_paid_month(self):
        f=test_live_browser_delivery.BrowserDeliveryTests()
        f.setUp(); self.addCleanup(f.doCleanups)
        f.app.delivery.budget=Budget(identity=16)
        now=int(time.time())
        end=now+30*86400
        data=f.pay.fixture
        data['/v1/subscriptions/sub_A']['items']['data'][0]['current_period_end']=end
        data['/v1/invoices/in_A']['lines']['data'][0]['period']['end']=end
        return f,end,f.login()

    def test_expired_token_refreshes_once_within_same_month(self):
        f,through,session=self.setup_paid_month()
        old=f.issue(session)
        trust=f.issuer.trust('cus_A','sub_A')
        initial=verify_live(old,trust)
        self.assertEqual(initial['expires_at']-initial['issued_at'],MAX_LIFETIME)
        with patch('time.time',return_value=initial['expires_at']):
            with self.assertRaises(LicenseError): verify_live(old,trust)
            self.assertEqual(f.request('GET','/v1/live/download',
                headers={'Cookie':session,'X-Aevrix-License':old})[0],403)
            self.assertEqual(f.pay.rows(),1)
            new=f.issue(session)
            self.assertNotEqual(new,old)
            renewed=verify_live(new,trust)
            self.assertEqual(renewed['issued_at'],initial['expires_at'])
            self.assertLessEqual(renewed['expires_at'],through)
            self.assertEqual(renewed['expires_at']-renewed['issued_at'],MAX_LIFETIME)
            self.assertEqual(f.issue(session),new)
            status,_,body=f.request('GET','/v1/live/download',
                headers={'Cookie':session,'X-Aevrix-License':new})
            self.assertEqual(status,200)
            self.assertEqual(sha256(body).hexdigest(),CANDIDATE_SHA256)
            self.assertEqual(f.pay.rows(),1)

    def test_expiration_does_not_refresh_revoked_or_tampered_state(self):
        f,_,session=self.setup_paid_month()
        old=f.issue(session)
        trust=f.issuer.trust('cus_A','sub_A')
        end=verify_live(old,trust)['expires_at']
        headers={'Cookie':session,'Origin':f.f.origin}
        with patch('time.time',return_value=end):
            charge=f.pay.fixture['/v1/charges/ch_A']
            charge['amount_refunded']=1
            self.assertEqual(f.request('POST','/v1/live/license',headers=headers)[0],403)
            charge['amount_refunded']=0
            f.pay.sql("UPDATE delivery SET signature=zeroblob(64)")
            self.assertEqual(f.request('POST','/v1/live/license',headers=headers)[0],403)
            LiveDelivery(f.pay.path,issuer=f.issuer,authorize_buyer=lambda *a:None).revoke_subscription('sub_A')
            self.assertEqual(f.request('POST','/v1/live/license',headers=headers)[0],403)
            self.assertEqual(f.pay.rows(),1)
