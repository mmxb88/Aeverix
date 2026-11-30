"""Verify one existing invitation on the private Render Sandbox over loopback TLS."""
import getpass
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading

from render_stripe_probe import cert_for_loopback, listen
from license_guard import verify
from remote_client import Client
from server.audit_ops import open_registry, read_private, write_new
from server.hosted import build
from server.run import ARCHIVE_SHA256
from server.stripe_lookup import StripeTestGET, check

ROOT=Path('/var/data/aevrix-bound-checkout-v1')
PIN='5aec2f064b3a55eb539f0e673f75ab945e05c48086ec10c61bd89abba0f61434'

def run():
    assert os.environ.get('RENDER')=='true' and os.environ.get('RENDER_SERVICE_TYPE')=='pserv'
    assert os.environ.get('RENDER_SERVICE_ID')=='srv-dc69lbh5efls73avjf50'
    cfg=json.loads(read_private(ROOT/'acceptance.json',8192))
    with sqlite3.connect((ROOT/'binding.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        rows=db.execute('SELECT customer,session,subscription,invoice FROM bindings').fetchall()
    assert len(rows)==1
    customer,session,subscription,invoice=rows[0]
    assert hashlib.sha256(session.encode()).hexdigest()==PIN and all((customer,subscription,invoice))
    with sqlite3.connect((ROOT/'receipts.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        assert db.execute('SELECT kind,object_id FROM receipts').fetchall()==[('checkout.session.completed',session)]
        assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
    invitation=read_private(ROOT/'pilot.invitation',128).decode().strip()
    registry=open_registry(cfg['invitation_db'],cfg['audit_key'],cfg['audit_checkpoint'])
    records=registry.audit_checkpoint()[0]
    assert records==1 and registry.auth(invitation)==(customer,subscription)
    key=getpass.getpass('Restricted Stripe Sandbox key for delivery: ')
    assert key.startswith('rk_test_')
    transport=StripeTestGET(key,cfg['api_version'])
    count=0
    def counted(path,query,timeout):
        nonlocal count
        count+=1
        result=transport(path,query,timeout)
        if path.startswith('/v1/invoices/'):
            check(result,id=invoice,billing_reason='subscription_create')
        return result
    release=Path('professional-original.zip').resolve()
    assert hashlib.sha256(release.read_bytes()).hexdigest()==ARCHIVE_SHA256
    with tempfile.TemporaryDirectory(prefix='bound-delivery-',dir=ROOT) as dirname:
        p=Path(dirname)
        cert,key_path=p/'loopback.pem',p/'loopback.key'
        cert_for_loopback(cert,key_path)
        with listen(cert,key_path) as http:
            ext=f'https://127.0.0.1:{http.server_port}'
            fc=p/'server.json'
            write_new(fc,json.dumps(dict(db=cfg['invitation_db'], audit_key=cfg['audit_key'],
                      checkpoint=cfg['audit_checkpoint'], signing_key=str(ROOT/'signing.key'),
                      archive=str(release), price=cfg['price'], product=cfg['product'],
                      stripe_version=cfg['api_version'], origin=ext)).encode())
            app=build(fc,{'AEVRIX_STRIPE_TEST_KEY':key},lambda *_:counted)
            http.set_app(app)
            trust=app.beta.trust(customer,subscription)
            client_cfg=p/'client.json'
            write_new(client_cfg,json.dumps(dict(origin=ext,trust=trust)).encode())
            client=Client(client_cfg,cafile=cert)
            worker=threading.Thread(target=http.serve_forever,daemon=True)
            worker.start()
            try:
                lic=p/'license.txt'
                client.activate(invitation,lic)
                verify(lic.read_text().strip(),trust)
                download=p/'download.zip'
                client.download(invitation,lic,download)
                assert hashlib.sha256(download.read_bytes()).hexdigest()==ARCHIVE_SHA256
            finally:
                http.shutdown()
                worker.join(3)
    assert count>=10 and registry.audit_checkpoint()[0]==records
    print('AEVRIX_BOUND_DELIVERY '+json.dumps(dict(status='ok',mode='sandbox',signed_receipts=1,
          issued_invitations=records,license_signature_verified=True,download_sha256_verified=True,
          stripe_https_get=count,public_download=False,stripe_writes=0)),flush=True)
