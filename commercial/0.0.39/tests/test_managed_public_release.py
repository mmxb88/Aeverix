from email.message import Message
from pathlib import Path
import io
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from server.beta import Denied
from server.checkout_binding import CheckoutBinding, AuthenticatedBuyer, CreateIntent
from server.live_managed_browser_checkout import ManagedBrowserCheckout
from server.render_live_webhook_edge import _public_page, HOST
from server.stripe_checkout import StripeLiveCheckoutRead
from server.stripe_live_create import PRICE, PRODUCT
from server.stripe_managed_checkout_retrieve import StripeManagedCheckoutRetrieve, TASKORA_LIVE
from server.stripe_managed_checkout_request import MODE


class PublicRelease(unittest.TestCase):
    def test_replacement_requires_signed_in_buyer_and_authoritative_expiration(self):
        buyer=AuthenticatedBuyer('a'*64,'cus_Public')
        with tempfile.TemporaryDirectory() as tmp:
            ledger=CheckoutBinding.create(Path(tmp)/'managed-checkout.sqlite',
                    authenticate=lambda:buyer,price=PRICE,product=PRODUCT,clock=lambda:5000)
            row=(buyer.principal,buyer.customer,'b'*64,1000,4600,'cs_live_Old',None,None)
            with ledger._tx() as db:
                db.execute('INSERT INTO bindings VALUES (?,?,?,?,?,?,?,?)',row)
            adapter=StripeManagedCheckoutRetrieve(key='rk_'+'live_'+'reader_fixture')
            class Browser:
                writer=adapter
            browser=Browser()
            def read(_reader,path,*,form,idempotency):
                self.assertIsNone(form)
                self.assertIsNone(idempotency)
                if path=='/v1/account':
                    return dict(object='account',id=TASKORA_LIVE)
                self.assertEqual(path,'/v1/checkout/sessions/cs_live_Old')
                return dict(object='checkout.session',id=row[5],livemode=True,mode='subscription',
                    status=status,payment_status='unpaid',customer=row[1],client_reference_id=row[2],
                    expires_at=row[4],invoice=None,subscription=None,payment_link=None,recovered_from=None,
                    managed_payments={'enabled':True},metadata=dict(project='aevrix',price_id=PRICE,billing_mode=MODE))
            with patch.object(StripeLiveCheckoutRead,'_perform',read):
                status='complete'
                with self.assertRaises(Denied):
                    ManagedBrowserCheckout._renew_expired_unpaid(browser,ledger,buyer)
                with ledger._tx() as db:
                    self.assertEqual(ledger._row(db,buyer),row[1:])
                status='expired'
                ManagedBrowserCheckout._renew_expired_unpaid(browser,ledger,buyer)
                with ledger._tx() as db:
                    saved=ledger._row(db,buyer)
                    self.assertEqual(saved[2:],(5000,8600,None,None,None))
                    self.assertNotEqual(saved[1],row[2])
                    db.execute('UPDATE bindings SET created=1,expires=2')
                with self.assertRaises(Denied):
                    ManagedBrowserCheckout._renew_expired_unpaid(browser,ledger,buyer)

    def test_public_landing_legal_links_and_held_landing(self):
        class Request:
            path='/'
            command='GET'
            raw_requestline=b'GET / HTTP/1.1\r\n'
            def __init__(self,host):
                self.headers=Message()
                self.headers['Host']=host
                self.wfile=io.BytesIO()
                self.response_headers={}
            def reply(self,status): self.status=status
            def send_response_only(self,status): self.status=status
            def send_header(self,name,value): self.response_headers[name]=value
            def end_headers(self): pass
        new=Request(HOST)
        self.assertTrue(_public_page(new,HOST,'checkout-managed'))
        self.assertEqual(new.status,200)
        self.assertIn(b'19 $ US',new.wfile.getvalue())
        self.assertIn(b'/v1/signin',new.wfile.getvalue())
        self.assertEqual(new.response_headers['Cache-Control'],'no-store')
        for path,title in (('/politique-de-confidentialite','Politique de confidentialité'),
                           ('/conditions-utilisation','Conditions d’utilisation')):
            self.assertIn(('href="'+path+'"').encode(),new.wfile.getvalue())
            req=Request(HOST)
            req.path=path
            req.raw_requestline=f'GET {path} HTTP/1.1\r\n'.encode()
            self.assertTrue(_public_page(req,HOST,'delivery-managed'))
            self.assertEqual(req.status,200)
            self.assertIn(title.encode(),req.wfile.getvalue())
            self.assertIn('Content-Security-Policy',req.response_headers)
            req=Request(HOST)
            req.path=path
            req.command='HEAD'
            req.raw_requestline=f'HEAD {path} HTTP/1.1\r\n'.encode()
            self.assertTrue(_public_page(req,HOST,'delivery-managed'))
            self.assertEqual(req.status,200)
            self.assertGreater(int(req.response_headers['Content-Length']),0)
            self.assertEqual(req.wfile.getvalue(),b'')
        held=Request(HOST)
        self.assertTrue(_public_page(held,HOST,'delivery-managed'))
        self.assertNotIn(b'19 $ US',held.wfile.getvalue())
        self.assertFalse(_public_page(Request(HOST),HOST,'delivery-operator-pilot'))
        bad=Request('invalid.example')
        self.assertTrue(_public_page(bad,HOST,'checkout-managed'))
        self.assertEqual(bad.status,400)
