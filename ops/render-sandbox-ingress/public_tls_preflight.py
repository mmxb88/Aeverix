"""Startup-only Render Sandbox probe, no inbound webhook or real credentials."""
import base64, http.client, json, os, ssl
from http.server import HTTPServer
from edge import Handler, ROUTE

HOST, PORT = 'aevrix-sandbox-private-0vrm', 10041
CA = 'LS0tLS1CRUdJTiBDRVJUSUZJQ0FURS0tLS0tCk1JSUJ5VENDQVcrZ0F3SUJBZ0lVVWRTS0R1b0R5Wmp2aXROanRDTXFqWHZqUlJjd0NnWUlLb1pJemowRUF3SXcKSmpFa01DSUdBMVVFQXd3YllXVjJjbWw0TFhOaGJtUmliM2d0Y0hKcGRtRjBaUzB3ZG5KdE1CNFhEVEkyTVRFegpNREF5TlRFeU9Wb1hEVEkyTVRJd01UQXlOVEV5T1Zvd0pqRWtNQ0lHQTFVRUF3d2JZV1YyY21sNExYTmhibVJpCmIzZ3RjSEpwZG1GMFpTMHdkbkp0TUZrd0V3WUhLb1pJemowQ0FRWUlLb1pJemowREFRY0RRZ0FFY2FvMjFOQzYKYUI1a29uY3lWZW1mQmFrVWpQWFMyZWc1SGM0UkJCYVpDV2paNkJXVmlON3ZOeHNNc2ZSSGVjamdpNVZORUEwQwphTXV1Q3NJMldwMnFKS043TUhrd0hRWURWUjBPQkJZRUZKM3d5NXFXOWRaU2d3UllmbFdPU2lsUDlLSmFNQjhHCkExVWRJd1FZTUJhQUZKM3d5NXFXOWRaU2d3UllmbFdPU2lsUDlLSmFNQThHQTFVZEV3RUIvd1FGTUFNQkFmOHcKSmdZRFZSMFJCQjh3SFlJYllXVjJjbWw0TFhOaGJtUmliM2d0Y0hKcGRtRjBaUzB3ZG5KdE1Bb0dDQ3FHU000OQpCQU1DQTBnQU1FVUNJRHgxUVdqWmEwRnhKNEpPaHdnNGpLYThJRmpqalNLNW5ReDlrWVk3cWhON0FpRUFsamxnCm1JdVlQNllHTWxnT25aNmt4ZWUreGN4bEthMldBSjNoRFltTDE3TT0KLS0tLS1FTkQgQ0VSVElGSUNBVEUtLS0tLQo='
def probe():
    validator=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    validator.load_verify_locations(cadata=base64.b64decode(CA,validate=True).decode('ascii'))
    validator.minimum_version=ssl.TLSVersion.TLSv1_2
    conn=http.client.HTTPSConnection(HOST,PORT,timeout=5,context=validator)
    try:
        conn.request('GET','/synthetic-tls-health',headers={'Connection':'close'})
        response=conn.getresponse()
        return response.status==200 and response.read(64)==b'AEVRIX-SYNTHETIC-TLS-ONLY-v1',None
    except (OSError,http.client.HTTPException) as e:
        return False,type(e).__name__
    finally:
        conn.close()
if __name__=='__main__':
    ok, err=probe()
    info=dict(status='ok',scope='sandbox-private-tls',private_tls=ok,error=err,
              webhook_armed=False,stripe_calls=0)
    print('AEVRIX_PRIVATE_TLS '+json.dumps(info,sort_keys=True),flush=True)
    class Health(Handler):
        def do_GET(self):
            self.reply(200,json.dumps(info).encode()) if self.path=='/healthz' else self.reply(404)
        do_HEAD = do_GET
        def do_POST(self):
            self.reply(503 if self.path==ROUTE else 404)
    with HTTPServer(('0.0.0.0',int(os.environ['PORT'])),Health) as server:
        server.serve_forever()
