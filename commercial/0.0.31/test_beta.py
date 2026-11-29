import hashlib, json, secrets, tempfile, threading, time, unittest, urllib.request, urllib.error, subprocess, sys, zipfile, io
from dataclasses import replace
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from server.beta import Beta,Evidence,make_server,Denied
from activate import activate
from license_guard import verify

class BetaTests(unittest.TestCase):
    def setUp(self):
        self.now=int(time.time());self.e=Evidence('cus_test','sub_test','in_test','price_test',False,True,True,True,False,False,self.now-1,self.now+3600,self.now)
        self.token=secrets.token_urlsafe(32);self.archive=Path(__file__).with_name('professional-original.zip').read_bytes();self.digest=hashlib.sha256(self.archive).hexdigest();self.key=Ed25519PrivateKey.generate()
        self.bindings=[(hashlib.sha256(self.token.encode()).hexdigest(),'cus_test','sub_test')]
        self.beta=Beta(self.key,'price_test',self.bindings,lambda c,s:self.e,self.archive,self.digest,lambda:self.now)
        self.http=make_server(self.beta);self.t=threading.Thread(target=self.http.serve_forever,daemon=True);self.t.start();self.url=f'http://127.0.0.1:{self.http.server_port}'
    def tearDown(self):self.http.shutdown();self.http.server_close();self.t.join()
    def req(self,path,method='GET',token=None,license=None,extra=None):
        h=dict(extra or {})
        if token is not None:h['Authorization']='Bearer '+token
        if license is not None:h['X-Aevrix-License']=license
        r=urllib.request.Request(self.url+path,method=method,headers=h,data=b'' if method=='POST' else None)
        try:
            with urllib.request.urlopen(r,timeout=5) as f:return f.status,f.read(),f.headers
        except urllib.error.HTTPError as e:return e.code,e.read(),e.headers
    def test_existing_activation_and_delivery(self):
        with tempfile.TemporaryDirectory() as d:
            trust=Path(d)/'trust.json';out=Path(d)/'license.txt';trust.write_text(json.dumps(self.beta.trust('cus_test','sub_test')))
            activate(self.url+'/v1/license',self.token,trust,out)
            token=out.read_text().strip();claims=verify(token,json.loads(trust.read_text()),self.now)
            self.assertEqual(claims['expires_at'],self.now+3600)
            status,body,headers=self.req('/v1/download',token=self.token,license=token)
            self.assertEqual((status,body),(200,self.archive));self.assertEqual(headers['X-Archive-SHA256'],self.digest);self.assertEqual(headers['Cache-Control'],'no-store')
            with zipfile.ZipFile(io.BytesIO(body)) as z:self.assertIsNone(z.testzip())
            cmd=[sys.executable,'advisor.py','example.synthetic.json','--workload','arithmetic','--agents','32','--license-file',str(out),'--trust-config',str(trust)]
            r=subprocess.run(cmd,cwd=Path(__file__).parent,capture_output=True,text=True,timeout=10);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)['matching_trials'],9)
            out.write_text('invalid');r=subprocess.run(cmd,cwd=Path(__file__).parent,capture_output=True,text=True,timeout=10);self.assertEqual((r.returncode,r.stdout),(3,''))
            self.e=replace(self.e,refunded=True);self.assertEqual(self.req('/v1/download',token=self.token,license=token)[0],403)
    def test_evidence_denials(self):
        original=self.e
        for change in [dict(customer_id='cus_other'),dict(subscription_id='sub_other'),dict(invoice_id='bad'),dict(price_id='price_other'),dict(live_mode=True),dict(active=False),dict(paid=False),dict(complete=False),dict(refunded=True),dict(disputed=True),dict(paid_from=self.now+1),dict(paid_through=self.now),dict(observed_at=self.now-301),dict(observed_at=self.now+1),dict(paid=1)]:
            with self.subTest(change=change):
                self.e=replace(original,**change);self.assertEqual(self.req('/v1/license','POST',self.token)[0],403)
    def test_auth_and_request_denials(self):
        token=self.beta.issue('cus_test','sub_test')
        for path,method,auth,lic,extra,expected in [('/v1/license','GET',self.token,None,{},405),('/v1/license','POST',None,None,{},401),('/v1/license','POST',secrets.token_urlsafe(32),None,{},401),('/v1/license?x=1','POST',self.token,None,{},404),('/v1/download','GET',self.token,None,{},401),('/v1/download','GET',self.token,token+'x',{},403),('/v1/download','GET',self.token,token,{'Range':'bytes=0-1'},400),('/v1/download','GET',self.token,token,{'Content-Length':'1'},400),('/healthz','GET',None,None,{},204),('/healthz','GET',None,None,{'Host':'example.invalid'},400),('/healthz','GET',None,None,{'Origin':'https://example.invalid'},400)]:
            with self.subTest(path=path,expected=expected):self.assertEqual(self.req(path,method,auth,lic,extra)[0],expected)
    def test_expiry_and_backend_error(self):
        token=self.beta.issue('cus_test','sub_test');self.now+=3600;self.assertEqual(self.req('/v1/download',token=self.token,license=token)[0],403)
        def bad(c,s):raise RuntimeError('secret')
        self.beta.lookup=bad;status,body,_=self.req('/v1/license','POST',self.token);self.assertEqual((status,body),(503,b''))
    def test_config(self):
        for bindings,digest in [(self.bindings,'0'*64),(self.bindings*2,self.digest),([],self.digest)]:
            with self.subTest(bindings=len(bindings)):
                with self.assertRaises(ValueError):Beta(self.key,'price_test',bindings,lambda c,s:self.e,self.archive,digest)
if __name__=='__main__':unittest.main()
