from contextlib import closing
from hashlib import sha256
from pathlib import Path
from http.client import HTTPSConnection
import json
from unittest.mock import Mock

from build_live_package import build
from server.gateway import Gateway
from server.live_delivery_response import (
    LICENSE, DOWNLOAD, ARCHIVE_HEADER, ARCHIVE_DISPOSITION,
)
from server.live_google_identity import (
    EDGE, PUBLIC_HOST, IdentityEdge, protect_private, mount, identity_grant,
)
import test_live_google_identity as fixture


class DeliveryRelayTests(fixture.ProductionIdentityTests):
    def test_receipt_outputs_cross_exact_two_tls_hops_only_with_buyer_cookie(self):
        zip_data=build(Path(__file__).parent)
        pin=sha256(zip_data).hexdigest()
        license_value='fixture_payload.fixture_signature'
        got=Mock()
        def transport(env,start):
            got(env['PATH_INFO'])
            if env.get('HTTP_COOKIE')!='fixture=admitted':
                return Gateway.reply(start,401)
            if env['PATH_INFO']==LICENSE:
                return Gateway.reply(start,200,json.dumps({'license':license_value}).encode(),'application/json')
            if env.get('HTTP_X_AEVRIX_LICENSE')!=license_value:
                return Gateway.reply(start,403)
            return Gateway.reply(start,200,zip_data,'application/zip',
                ((ARCHIVE_HEADER,pin),('Content-Disposition',ARCHIVE_DISPOSITION)))
        secret=identity_grant(fixture.GRANT)
        private=self.start_tls(mount(protect_private(transport,secret,form_post=True,delivery=True),
                                     private=True,delivery=True))
        edge=IdentityEdge(grant=secret,certificate=self.ca,form_post=True,delivery=True)
        edge._socket=lambda: HTTPSConnection('127.0.0.1',private.server_port,context=edge.ctx,timeout=3)
        front=self.start_tls(mount(edge,delivery=True))
        def call(path,method,**headers):
            with closing(HTTPSConnection('127.0.0.1',front.server_port,context=self.client,timeout=3)) as conn:
                conn.request(method,path,headers={'Host':PUBLIC_HOST,**headers})
                with conn.getresponse() as res:
                    return res.status,res.headers,res.read()
        self.assertEqual(call(LICENSE,'POST',Origin='https://other.example')[0],400)
        got.assert_not_called()
        self.assertEqual(call(LICENSE,'POST',Origin=EDGE)[0],401)
        proof={'Cookie':'fixture=admitted'}
        status,h,data=call(LICENSE,'POST',Origin=EDGE,**proof)
        self.assertEqual(status,200)
        self.assertEqual(json.loads(data),{'license':license_value})
        self.assertEqual(h['Cache-Control'],'no-store')
        self.assertEqual(call(DOWNLOAD,'GET',**proof)[0],403)
        status,h,data=call(DOWNLOAD,'GET',**(proof|{'X-Aevrix-License':license_value}))
        self.assertEqual(status,200)
        self.assertEqual(h[ARCHIVE_HEADER],pin)
        self.assertEqual(sha256(data).hexdigest(),pin)
        self.assertEqual(call(DOWNLOAD,'GET',**(proof|{'X-Aevrix-License':'wrong'}))[0],400)
        self.assertEqual(call(DOWNLOAD+'?license=fixture','GET',**proof)[0],400)
        self.assertEqual(self.req(DOWNLOAD)[0],404)  # default transport still closed

    def test_signed_payment_fixture_yields_license_then_archive_over_actual_relay(self):
        from server.live_browser_delivery import BrowserDelivery
        from server.live_license import verify_live
        from server.live_oidc_flow import COOKIE
        from server.live_oidc_http import FORM, RETURN, SESSION, START
        from urllib.parse import parse_qs, urlencode, urlsplit
        import test_live_browser_delivery as delivery_fixture

        delivery_fixture.BrowserDeliveryTests.setUpClass()
        bundle=delivery_fixture.BrowserDeliveryTests()
        bundle.setUp()
        self.addCleanup(bundle.doCleanups)
        flow=bundle.f.fx.flow
        flow.redirect_uri=EDGE+RETURN
        from server.live_google_identity import AUTHORIZE
        flow.authorize_url=AUTHORIZE
        app=BrowserDelivery(external_origin=EDGE,flow=flow,sessions=bundle.sessions,
            source=Path(__file__).parent,paths=(bundle.ck.path,bundle.pay.path),
            issuer=bundle.issuer,inbox=bundle.pay.inbox,
            checkout_get=bundle.ck.paid,items_get=bundle.ck.items)
        grant=identity_grant(fixture.GRANT)
        private=self.start_tls(mount(protect_private(app,grant,form_post=True,delivery=True),
                                     private=True,delivery=True))
        edge=IdentityEdge(grant=grant,certificate=self.ca,form_post=True,delivery=True)
        edge._socket=lambda: HTTPSConnection('127.0.0.1',private.server_port,context=edge.ctx,timeout=3)
        front=self.start_tls(mount(edge,delivery=True))
        def call(path,method='GET',body=None,**headers):
            with closing(HTTPSConnection('127.0.0.1',front.server_port,context=self.client,timeout=3)) as conn:
                conn.request(method,path,body=body,headers={'Host':PUBLIC_HOST,**headers})
                with conn.getresponse() as res:
                    return res.status,res.headers,res.read()

        code,h,_=call(START)
        self.assertEqual(code,303)
        q=parse_qs(urlsplit(h['Location']).query)
        c=bundle.f.cookies(h)[COOKIE].value
        bundle.f.fx.signer.claims['nonce']=q['nonce'][0]
        form=urlencode(dict(code='fixture-code',state=q['state'][0],iss=bundle.subject.issuer))
        code,h,_=call(RETURN,'POST',form,Cookie=f'{COOKIE}={c}',
                      Origin='null',**{'Content-Type':FORM})
        self.assertEqual(code,303)
        cookie=SESSION+'='+bundle.f.cookies(h)[SESSION].value
        code,h,body=call('/v1/signin/session',Cookie=cookie)
        self.assertEqual(code,200)
        from server.live_delivery_ui import HASH
        self.assertIn("script-src 'sha256-"+HASH+"'",h['Content-Security-Policy'])
        self.assertIn("connect-src 'self'",h['Content-Security-Policy'])
        self.assertIn(b'id="license-download"',body)
        self.assertNotIn(b'payload.signature',body)
        code,h,body=call(LICENSE,'POST',Cookie=cookie,Origin=EDGE)
        self.assertEqual(code,200)
        lic=json.loads(body)['license']
        self.assertIs(verify_live(lic,bundle.issuer.trust('cus_A','sub_A'))['live_mode'],True)
        code,h,body=call(DOWNLOAD,Cookie=cookie,**{'X-Aevrix-License':lic})
        self.assertEqual(code,200)
        self.assertEqual(sha256(body).hexdigest(),h[ARCHIVE_HEADER])
        self.assertEqual(bundle.pay.rows(),1)
        bundle.directory.disable(bundle.subject)
        self.assertEqual(call(DOWNLOAD,Cookie=cookie,**{'X-Aevrix-License':lic})[0],401)

    def test_delivery_response_rejects_tampering_before_any_output(self):
        from io import BytesIO
        from server.live_delivery_response import _headers, validate
        fixture=b'{"license":"validlike.signature"}'
        bad=(
            (LICENSE,200,tuple(_headers(LICENSE,200,len(fixture)))+(('Location','https://other.example'),),fixture),
            (LICENSE,200,tuple(_headers(LICENSE,200,len(fixture)))+(('Set-Cookie','x=y'),),fixture),
            (LICENSE,200,tuple(_headers(LICENSE,200,len(fixture)))+(('Content-Length','1'),),fixture),
            (LICENSE,200,_headers(LICENSE,200,4097),fixture),
            (LICENSE,200,_headers(LICENSE,200,len(fixture)+1),fixture),
            (DOWNLOAD,200,_headers(DOWNLOAD,200,3),b'zip'),
            (DOWNLOAD,403,_headers(DOWNLOAD,403,1),b'x'),
        )
        for path,status,fields,body in bad:
            with self.subTest(path=path,status=status,fields=fields):
                with self.assertRaises(ValueError):
                    validate(path,status,fields,BytesIO(body).read)
