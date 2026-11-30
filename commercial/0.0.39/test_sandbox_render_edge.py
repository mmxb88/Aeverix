import http.client
import threading
import unittest
from server.sandbox_render_edge import PUBLIC, SERVICE, ROUTE, QuietServer, configured, handler


class RenderEdgeTests(unittest.TestCase):
    def test_disarmed_exact_environment_and_partial_grants(self):
        env={'RENDER':'true','RENDER_SERVICE_TYPE':'web','RENDER_SERVICE_ID':SERVICE,
             'RENDER_EXTERNAL_HOSTNAME':PUBLIC,'RENDER_EXTERNAL_URL':'https://'+PUBLIC}
        with configured(env) as app:
            self.assertIsNone(app)
        for bad in ({'RENDER_SERVICE_ID':'foreign'},{'AEVRIX_EDGE_ENABLE':'1'},
                    {'AEVRIX_EDGE_SIGNING_SECRET':'partial'}):
            with self.assertRaises(ValueError):
                with configured(dict(env,**bad)): pass

    def test_fixed_raw_post_preserves_bytes_and_ignores_forwarded_headers(self):
        seen=[]
        def app(env):
            seen.append((env['wsgi.input'].read(),env['HTTP_STRIPE_SIGNATURE'],set(env)))
            return 204
        with QuietServer(('127.0.0.1',0),handler(app)) as server:
            t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.02},daemon=True)
            t.start()
            def post(path=ROUTE,host=PUBLIC,media='application/json'):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=2)
                try:
                    c.request('POST',path,body=b'{ "synthetic": true }\n',headers={
                        'Host':host,'Content-Type':media,'Stripe-Signature':'t=1,v1=dead',
                        'X-Forwarded-Proto':'http'})
                    resp=c.getresponse()
                    self.assertEqual(resp.read(),b'')
                    if resp.status==204:
                        self.assertIsNone(resp.getheader('Content-Length'))
                    return resp.status
                finally:
                    c.close()
            try:
                self.assertEqual(post(media='application/json; charset=UTF-8'),204)
                self.assertEqual(post(media='application/json; charset=latin1'),400)
                self.assertEqual(post(ROUTE+'?x=1'),404)
                self.assertEqual(post(host='other.example'),400)
                self.assertEqual(len(seen),1)
                self.assertEqual(seen[0][:2],(b'{ "synthetic": true }\n','t=1,v1=dead'))
                self.assertTrue(all('FORWARDED' not in key for key in seen[0][2]))
            finally:
                server.shutdown()
                t.join(2)

    def test_verified_two_hop_acks_only_after_private_commit(self):
        import ssl
        from unittest.mock import patch
        from server import sandbox_render_edge as edge
        from test_sandbox_receipt_handoff import SandboxRelayTests
        from test_webhooks import SECRET
        f=SandboxRelayTests()
        f.setUpClass()
        f.setUp()
        self.addCleanup(f.doCleanups)
        pem=f.ca.read_text()
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.load_verify_locations(cadata=pem)
        app=edge.capture('cs_test_Replay',SECRET,f.token,ctx,clock=lambda:f.clock)
        public_server=QuietServer(('127.0.0.1',0),handler(app))
        self.addCleanup(public_server.server_close)
        thread=threading.Thread(target=public_server.serve_forever,kwargs={'poll_interval':.02},daemon=True)
        thread.start()
        self.addCleanup(thread.join,2)
        self.addCleanup(public_server.shutdown)

        def post(raw,sig):
            c=http.client.HTTPConnection('127.0.0.1',public_server.server_port,timeout=2)
            try:
                c.request('POST',ROUTE,body=raw,headers={'Host':PUBLIC,'Content-Type':'application/json',
                                                        'Stripe-Signature':sig})
                rsp=c.getresponse()
                return rsp.status,rsp.read()
            finally:
                c.close()
        raw,sig=f.body.read_bytes(),f.signature.read_text()
        with patch.object(edge,'PRIVATE','127.0.0.1'),patch.object(edge,'PRIVATE_PORT',f.http.server_port):
            with patch.object(f.pilot.inbox,'receive',side_effect=OSError('fixture storage')):
                self.assertEqual(post(raw,sig),(503,b''))
            self.assertEqual(f.rows(),[])
            self.assertEqual(post(raw+b' ',sig),(403,b''))
            self.assertEqual(post(raw,sig),(204,b''))
            self.assertEqual(post(raw,sig),(204,b''))
            self.assertEqual(len(f.rows()),1)
