"""Signed mock IdP with genuine browser cookie flow, loopback TLS and SQLite."""
from contextlib import closing
from hashlib import sha256
from http.client import HTTPSConnection
import json
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
import unittest

from server.checkout_binding import CheckoutBinding
from server.live_buyer_identity import LiveBuyerDirectory, MARKER, VerifiedSubject
from server.live_browser_delivery import BrowserDelivery
from server.live_handoff import CANDIDATE_SHA256
from server.live_license import LiveIssuer,verify_live
from server.live_oidc_flow import COOKIE
from server.live_oidc_http import BuyerSessions,FORM,LOGOUT,RETURN,SESSION,START
import test_checkout_binding
import test_live_delivery
import test_live_oidc
import test_live_oidc_http

class BrowserDeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_live_oidc_http.SignInHttpsTests.setUpClass()

    def setUp(self):
        f=self.f=test_live_oidc_http.SignInHttpsTests()
        f.setUp(); self.addCleanup(f.doCleanups)
        self.pay=test_live_delivery.LiveDeliveryTests()
        self.pay.setUp(); self.addCleanup(self.pay.doCleanups)
        self.ck=test_checkout_binding.CheckoutBindingTests()
        self.ck.setUp(); self.addCleanup(self.ck.doCleanups)
        fx=f.fx
        self.subject=VerifiedSubject(test_live_oidc.ISS,test_live_oidc.AUD,'buyer-A')
        self.directory=LiveBuyerDirectory.create(self.ck.path.parent/'browser-buyers.db',
                                     issuer=self.subject.issuer,audience=self.subject.audience,key=b'C'*32)
        mark=self.directory.principal(self.subject)
        self.directory.enrol(self.subject,'cus_A',read_customer=lambda c:
            dict(id=c,object='customer',livemode=True,metadata={MARKER:mark}))
        buyer=self.directory.resolve(self.subject)
        fx.flow.directory=self.directory; fx.flow.form_post=True
        self.ck.buyer=buyer
        self.ck.binding.start(self.ck.create)
        self.sessions=BuyerSessions(recheck=self.directory.recheck_buyer,clock=lambda:fx.tick)
        self.issuer=LiveIssuer(**self.pay.config)
        self.app=BrowserDelivery(external_origin=f.origin,flow=fx.flow,sessions=self.sessions,
            source=Path(__file__).parent,paths=(self.ck.path,self.pay.path),issuer=self.issuer,
            inbox=self.pay.inbox,checkout_get=self.ck.paid,items_get=self.ck.items)
        f.http.set_app(self.app)

    def request(self,method,path,*,headers=None,body=None):
        c=HTTPSConnection('127.0.0.1',self.f.http.server_port,context=self.f.context,timeout=3)
        try:
            c.request(method,path,headers=headers or {},body=body)
            with c.getresponse() as r: return r.status,r.headers,r.read()
        finally:
            c.close()

    def login(self):
        code,h,_=self.request('GET',START)
        self.assertEqual(code,303)
        q=parse_qs(urlsplit(h['Location']).query)
        self.assertEqual(q['response_mode'],['form_post'])
        cookie=self.f.cookies(h)[COOKIE]
        self.assertEqual(cookie['samesite'],'None')
        self.f.fx.signer.claims['nonce']=q['nonce'][0]
        body=urlencode(dict(code='upstream-code',state=q['state'][0],iss=self.subject.issuer))
        code,h,_=self.request('POST',RETURN,body=body,
            headers={'Cookie':f'{COOKIE}={cookie.value}','Content-Type':FORM,'Origin':self.subject.issuer})
        self.assertEqual(code,303)
        session=self.f.cookies(h)[SESSION]
        self.assertTrue(session['secure'] and session['httponly'])
        return f'{SESSION}={session.value}'

    def issue(self,cookie):
        code,h,data=self.request('POST','/v1/live/license',headers={'Cookie':cookie,'Origin':self.f.origin})
        self.assertEqual(code,200)
        self.assertEqual(h['Cache-Control'],'no-store')
        lic=json.loads(data)['license']
        self.assertIs(verify_live(lic,self.issuer.trust('cus_A','sub_A'))['live_mode'],True)
        return lic

    def test_verified_identity_gets_only_the_pinned_package_then_revocation_denies(self):
        session=self.login()
        lic=self.issue(session)
        self.assertEqual(self.issue(session),lic)
        status,h,body=self.request('GET','/v1/live/download',
                                    headers={'Cookie':session,'X-Aevrix-License':lic})
        self.assertEqual(status,200)
        self.assertEqual(sha256(body).hexdigest(),CANDIDATE_SHA256)
        self.assertEqual(h['X-Archive-SHA256'],CANDIDATE_SHA256)
        self.assertEqual(self.pay.rows(),1)
        self.directory.disable(self.subject)
        self.assertEqual(self.request('GET','/v1/live/download',
                            headers={'Cookie':session,'X-Aevrix-License':lic})[0],401)

    def test_untrusted_browser_requests_never_hit_payment_provider(self):
        session=self.login()
        for headers,status in (({},403),
            ({'Origin':self.f.origin},401),
            ({'Cookie':session,'Origin':'https://other.invalid'},403),
            ({'Cookie':session,'Origin':self.f.origin,'Authorization':'Bearer detached'},400),
            ({'Cookie':session,'Origin':self.f.origin,'Sec-Fetch-Site':'cross-site'},400)):
            self.assertEqual(self.request('POST','/v1/live/license',headers=headers)[0],status)
        self.assertEqual(self.request('POST','/v1/live/checkout',headers={'Cookie':session})[0],404)
        self.assertEqual(self.request('POST',LOGOUT,headers={'Cookie':session,'Origin':self.f.origin})[0],200)
        self.assertEqual(self.request('POST','/v1/live/license',headers={'Cookie':session,'Origin':self.f.origin})[0],401)
        self.assertEqual(self.pay.calls,[])
        self.assertEqual(self.pay.rows(),0)

if __name__=='__main__': unittest.main()
