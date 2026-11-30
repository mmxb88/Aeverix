"""Drive the public and private Render adapters with real loopback TLS."""
import http.client
from pathlib import Path
import ssl
import tempfile
import threading
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlencode, urlsplit

from cryptography.hazmat.primitives import serialization

from server.google_sandbox_login import ISSUER, PRIVATE_ID
from server.live_google_identity import (EDGE, IdentityEdge, PUBLIC_HOST, PrivateTLS,
    mount, preview_app, protect_private, identity_grant)
from server.live_oidc import LiveIdTokenVerifier
from server.live_oidc_flow import COOKIE
from server.live_oidc_http import FORM, RETURN, SESSION, START, STATUS
from server.sandbox_render_edge import ROUTE
import test_live_oidc
import test_remote_client

CLIENT='714998809521-exampleonlyabcdefghijkl.apps.googleusercontent.com'
GRANT='x'*43


class ProductionIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_remote_client.RemoteTests.setUpClass()
        test_live_oidc.LiveOidcTests.setUpClass()

    def setUp(self):
        holder=test_remote_client.RemoteTests
        signer=test_live_oidc.LiveOidcTests()
        signer.setUp()
        self.signer=signer
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.ca=holder.cert.public_bytes(serialization.Encoding.PEM).decode()
        cert,key=root/'cert.pem',root/'key.pem'
        cert.write_text(self.ca)
        key.write_bytes(holder.key.private_bytes(serialization.Encoding.PEM,
                            serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        key.chmod(0o600)
        self.tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.tls.load_cert_chain(cert,key)
        self.client=ssl.create_default_context(cadata=self.ca)
        env={'RENDER':'true','RENDER_SERVICE_TYPE':'pserv','RENDER_SERVICE_ID':PRIVATE_ID,
             'AEVRIX_LIVE_ORIGIN':EDGE, 'AEVRIX_LIVE_GOOGLE_CLIENT':CLIENT,
             'AEVRIX_LIVE_GOOGLE_SECRET':'mock-secret-1234567890'}
        self.env=env
        app=preview_app(env)
        app.flow.verifier=LiveIdTokenVerifier(issuer=ISSUER,audience=CLIENT,
                                                keys={'k1':signer.key.public_key()})
        app.flow._utc=lambda:test_live_oidc.NOW
        self.exchange=Mock()
        app.flow._exchange=self.exchange
        self.private=self.start_tls(mount(protect_private(app,identity_grant(GRANT),form_post=True),private=True))
        edge=IdentityEdge(grant=identity_grant(GRANT),certificate=self.ca,form_post=True)
        edge._socket=lambda:http.client.HTTPSConnection('127.0.0.1',self.private.server_port,
                                                     context=edge.ctx,timeout=3)
        self.edge=self.start_tls(mount(edge))

    def start_tls(self,handler):
        server=PrivateTLS(('127.0.0.1',0),handler,self.tls)
        self.addCleanup(server.server_close)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(thread.join,3)
        self.addCleanup(server.shutdown)
        return server

    def req(self,path,method='GET',body=None,**headers):
        conn=http.client.HTTPSConnection('127.0.0.1',self.edge.server_port,
                                          context=self.client,timeout=4)
        try:
            conn.request(method,path,body=body,headers={'Host':PUBLIC_HOST,**headers})
            response=conn.getresponse()
            response.read()
            return response.status,response.headers
        finally:
            conn.close()

    def begin(self):
        code,h=self.req(START)
        self.assertEqual(code,303)
        query=parse_qs(urlsplit(h['Location']).query)
        self.assertEqual(query['response_mode'],['form_post'])
        self.assertEqual(query['redirect_uri'],[EDGE+RETURN])
        self.assertIn('SameSite=None',h['Set-Cookie'])
        cookie=h['Set-Cookie'].split(';')[0]
        self.signer.claims.update(iss=ISSUER,aud=CLIENT,nonce=query['nonce'][0])
        self.exchange.return_value=self.signer.token()
        return cookie,urlencode(dict(code='one-time',state=query['state'][0],
                                     iss=ISSUER,scope='openid',authuser='0'))

    def post(self,body,cookie,origin=ISSUER,endpoint=RETURN):
        return self.req(endpoint,'POST',body,Cookie=cookie,Origin=origin,
                        **{'Content-Type':FORM})

    def test_form_post_passes_two_tls_legs_then_redirects_without_code(self):
        cookie,form=self.begin()
        status,h=self.post(form,cookie)
        self.assertEqual(status,303)
        self.assertEqual(h['Location'],STATUS)
        self.assertEqual(h['Referrer-Policy'],'no-referrer')
        cookies=h.get_all('Set-Cookie')
        self.assertTrue(any(c.startswith(COOKIE+'=;') and 'SameSite=None' in c for c in cookies))
        signed=next(c for c in cookies if c.startswith(SESSION+'='))
        self.assertIn('SameSite=Lax',signed)
        preview,p=self.req(STATUS,Cookie=signed.split(';')[0])
        self.assertEqual(preview,200)
        self.assertIn("form-action 'self';",p['Content-Security-Policy'])
        self.assertNotIn('checkout.stripe.com',p['Content-Security-Policy'])
        self.assertEqual(self.post(form,cookie)[0],401)
        self.exchange.assert_called_once()
        self.assertEqual(self.req('/v1/signin/logout','POST',Cookie=signed.split(';')[0],Origin=EDGE)[0],200)
        self.assertEqual(self.req(STATUS,Cookie=signed.split(';')[0])[0],401)
        self.assertNotEqual(identity_grant(GRANT),GRANT)

    def test_url_callbacks_wrong_origins_or_unbounded_forms_are_refused(self):
        cookie,form=self.begin()
        self.assertEqual(self.req(RETURN+'?'+form,Cookie=cookie)[0],400)
        self.assertEqual(self.post(form,cookie,endpoint=RETURN+'?x=1')[0],400)
        self.assertEqual(self.post(form,cookie,'https://other.example.test')[0],400)
        self.assertEqual(self.post('x'*4097,cookie)[0],400)
        self.assertEqual(self.post(form+'&code=oops',cookie)[0],401)
        self.assertEqual(self.req(START,**{'X-Aevrix-Production-Identity':identity_grant(GRANT)})[0],400)
        self.exchange.assert_not_called()
        self.assertEqual(self.post(form,cookie,'null')[0],303)

    def test_operator_route_denies_other_origins_and_filters_checkout_redirect(self):
        from server.live_google_identity import CHECKOUT, Gateway
        from unittest.mock import Mock
        good='https://checkout.stripe.com/c/pay/cs_live_Example#Synthetic'
        responder=Mock()
        def route(env,start):
            if env['PATH_INFO']==STATUS:
                return Gateway.reply(start,200)
            responder(env)
            loc=good if env.get('HTTP_COOKIE')=='fixture=allowed' else 'https://example.invalid/cs_live_Leak'
            return Gateway.reply(start,303,extra=(('Location',loc),))
        private=self.start_tls(mount(protect_private(route,identity_grant(GRANT),form_post=True,
                                                    checkout=True),private=True,checkout=True))
        edge=IdentityEdge(grant=identity_grant(GRANT),certificate=self.ca,form_post=True,checkout=True)
        edge._socket=lambda:http.client.HTTPSConnection('127.0.0.1',private.server_port,
                                                     context=edge.ctx,timeout=3)
        self.edge=self.start_tls(mount(edge,checkout=True))
        status,h=self.req(STATUS)
        self.assertEqual(status,200)
        self.assertEqual(h['Referrer-Policy'],'same-origin')
        self.assertIn("form-action 'self' https://checkout.stripe.com;",h['Content-Security-Policy'])
        self.assertNotIn('https://example.invalid',h['Content-Security-Policy'])
        from server.live_google_identity import _PILOT_SCRIPT_HASH
        self.assertIn("script-src 'sha256-"+_PILOT_SCRIPT_HASH+"'",h['Content-Security-Policy'])
        self.assertNotIn("'unsafe-inline'",h['Content-Security-Policy'])

        self.assertEqual(self.req(CHECKOUT,'POST',Origin='null')[0],400)
        self.assertEqual(self.req(CHECKOUT,'POST',Origin='https://other.invalid')[0],400)
        self.assertEqual(self.req(CHECKOUT+'?a=2','POST',Origin=EDGE)[0],400)
        self.assertEqual(self.req(CHECKOUT,'POST',body='x',Origin=EDGE)[0],400)
        responder.assert_not_called()
        status,h=self.req(CHECKOUT,'POST',Origin=EDGE,Cookie='fixture=allowed')
        self.assertEqual(status,303)
        self.assertEqual(h['Location'],good)
        status,h=self.req(CHECKOUT,'POST',Origin=EDGE,Cookie='fixture=denied')
        self.assertEqual(status,503)
        self.assertNotIn('Location',h)

    def test_identity_only_pilot_pins_account_through_tls_without_checkout(self):
        from server.live_buyer_identity import LiveBuyerDirectory, VerifiedSubject
        from server.live_customer_enrollment import CustomerEnrollment, PilotGoogleIdentity
        from server.live_google_identity import CHECKOUT
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        email='operator.fixture@gmail.com'
        directory=LiveBuyerDirectory.create(Path(tmp.name)/'buyers.sqlite',
                             issuer=ISSUER,audience=CLIENT,key=b'A'*32)
        CustomerEnrollment(directory,permit=lambda _:False).initialize()
        selector=PilotGoogleIdentity(directory,email)
        app=preview_app(self.env,pilot_identity=selector)
        app.flow.verifier=LiveIdTokenVerifier(issuer=ISSUER,audience=CLIENT,
                         keys={'k1':self.signer.key.public_key()},pilot_email=True)
        app.flow._utc=lambda:test_live_oidc.NOW
        app.flow._exchange=self.exchange
        private=self.start_tls(mount(protect_private(app,identity_grant(GRANT),form_post=True),private=True))
        edge=IdentityEdge(grant=identity_grant(GRANT),certificate=self.ca,form_post=True)
        edge._socket=lambda:http.client.HTTPSConnection('127.0.0.1',private.server_port,
                                                     context=edge.ctx,timeout=3)
        self.edge=self.start_tls(mount(edge))
        self.signer.claims.update(email='wrong@gmail.com',email_verified=True)
        cookie,form=self.begin()
        self.assertEqual(self.post(form,cookie)[0],401)
        self.signer.claims.update(email=email,email_verified=True)
        cookie,form=self.begin()
        status,h=self.post(form,cookie)
        self.assertEqual(status,303)
        self.assertEqual(h['Location'],STATUS)
        signed=next(c for c in h.get_all('Set-Cookie') if c.startswith(SESSION+'='))
        self.assertEqual(self.req(STATUS,Cookie=signed.split(';')[0])[0],200)
        self.assertNotEqual(self.req(CHECKOUT,'POST',Cookie=signed.split(';')[0],Origin=EDGE)[0],303)
        identity=VerifiedSubject(ISSUER,CLIENT,self.signer.claims['sub'],email)
        self.assertTrue(selector.allows(directory.principal(identity)))
        with directory._tx() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM buyers").fetchone()[0],0)
