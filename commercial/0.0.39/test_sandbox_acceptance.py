from contextlib import redirect_stderr, redirect_stdout
import io
import json
import secrets
import time
import unittest
from unittest.mock import patch

from server.invitations import digest
from server.sandbox_acceptance import main
from server.sandbox_binding import SandboxBinding
import test_fulfillment
import test_sandbox_binding
from test_sandbox_pilot import put
from test_webhooks import SECRET, event, signed


KEY='rk_test_fixture'
URL='https://checkout.stripe.com/c/pay/cs_test_Replay#Synthetic'


class OperatorAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.f=test_fulfillment.FulfillmentTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        root=self.f.root
        self.key=secrets.token_urlsafe(32)
        from server.checkout_binding import AuthenticatedBuyer
        self.buyer=AuthenticatedBuyer('a'*64,'cus_Replay')
        meta=put(root,'buyer.json',json.dumps(dict(principal=self.buyer.principal,
                 customer=self.buyer.customer,credential_sha256=digest(self.key))).encode())
        audit=put(root,'audit.key',self.f.audit.key)
        independent=root/'independent'
        independent.mkdir(mode=0o700)
        i,mac=self.f.store.audit_checkpoint()
        cp=put(independent,'checkpoint',f'aevrix.audit.checkpoint.v1 {i} {mac}\n'.encode())
        self.binding=SandboxBinding.create(root/'binding',authenticate=lambda:self.buyer,
                                          price='price_Replay',product='prod_Replay')
        self.config=put(root,'acceptance.json',json.dumps(dict(
            binding=str(self.binding.path),inbox=str(self.f.inbox.path),invitation_db=str(self.f.store.path),
            audit_key=str(audit),audit_checkpoint=str(cp),approved_buyer=str(meta),
            price='price_Replay',product='prod_Replay',api_version='2026-11-18.endive',
            return_origin='https://sandbox.example.invalid')).encode())
        mock=test_sandbox_binding.SandboxBindingTests()
        mock.f,mock.calls,mock.intent=self.f,[],{}
        self.mock=mock
        self.f.data['session']['status']='open'
        self.f.data['session']['url']=URL
        self.strip_nonce=False
        p=patch('server.stripe_checkout.urllib.request.build_opener')
        self.opener=p.start().return_value
        self.addCleanup(p.stop)
        self.opener.open.side_effect=self.response
        get=patch('server.sandbox_acceptance.StripeTestGET',return_value=self.f.get)
        get.start()
        self.addCleanup(get.stop)

    def response(self,request,timeout):
        result=self.mock.response(request,timeout)
        if self.strip_nonce and request.get_method()=='GET' and '/line_items?' not in request.full_url:
            response=result.__enter__.return_value
            obj=json.loads(response.read.return_value)
            obj.pop('client_reference_id',None)
            response.read.return_value=json.dumps(obj).encode()
        return result

    def run_cli(self, args, secret=KEY, *, buyer=None):
        values=iter((self.key if buyer is None else buyer,secret))
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err):
            code=main(['--config',str(self.config),*args],read_secret=lambda prompt:next(values))
        rendered=out.getvalue()+err.getvalue()
        for k in (self.key,KEY,SECRET):
            self.assertNotIn(k,rendered)
        return code,rendered

    def receipt_args(self, session='cs_test_Replay'):
        body,sig=signed(event('evt_acceptance',session),int(time.time()))
        b=put(self.f.root,'receipt.body',body)
        s=put(self.f.root,'receipt.signature',sig.encode())
        return ['receipt','--body',str(b),'--signature-file',str(s)]

    def checkout(self):
        code,out=self.run_cli(['checkout','--allow-sandbox-checkout'])
        self.assertEqual(code,0)
        self.assertIn(URL,out.splitlines())
        return out

    def test_explicit_new_checkout_same_intent_safe_url_and_no_live(self):
        self.assertEqual(self.run_cli(['checkout'])[0],3)
        self.assertEqual(self.run_cli(['checkout','--allow-sandbox-checkout'],
                                      secret='rk_live_fixture')[0],3)
        self.assertEqual(self.run_cli(['checkout','--allow-sandbox-checkout'],buyer='wrong')[0],3)
        self.assertEqual(self.mock.calls,[])
        first=self.checkout()
        self.assertEqual(self.checkout(),first)
        self.assertEqual([verb for verb,_ in self.mock.calls],['POST','GET','GET'])
        self.strip_nonce=True
        code,out=self.run_cli(['checkout','--allow-sandbox-checkout'])
        self.assertEqual(code,3)
        self.assertNotIn('checkout.stripe.com',out)

    def test_no_old_paid_receipt_retrobind_or_invite_without_payment_and_matching_receipt(self):
        self.assertEqual(self.run_cli(self.receipt_args(),SECRET)[0],3)
        self.assertEqual(self.mock.calls,[])
        self.checkout()
        self.assertEqual(self.run_cli(self.receipt_args('cs_test_Older'),SECRET)[0],3)
        self.f.data['session']['status']='complete'
        out=self.f.root/'private.invite'
        args=['claim','--invitation-output',str(out)]
        self.assertEqual(self.run_cli(args)[0],3)
        self.assertFalse(out.exists())
        self.assertEqual(self.run_cli(self.receipt_args(),SECRET)[0],0)
        self.strip_nonce=True
        self.assertEqual(self.run_cli(args)[0],3)
        self.assertFalse(out.exists())
        self.strip_nonce=False
        self.f.data['session']['payment_status']='unpaid'
        self.assertEqual(self.run_cli(args)[0],3)
        self.assertFalse(out.exists())
        self.assertEqual(self.f.rows(),[])

    def test_paid_readback_saves_same_private_invitation_on_restart(self):
        self.checkout()
        self.f.data['session']['status']='complete'
        self.assertEqual(self.run_cli(self.receipt_args(),SECRET)[0],0)
        out,other=self.f.root/'private.invite',self.f.root/'retry.invite'
        code,rendered=self.run_cli(['claim','--invitation-output',str(out)])
        self.assertEqual(code,0)
        self.assertEqual(out.stat().st_mode & 0o777,0o600)
        self.assertNotIn(out.read_text().strip(),rendered)
        self.assertEqual(self.run_cli(['claim','--invitation-output',str(other)])[0],0)
        self.assertEqual(other.read_bytes(),out.read_bytes())
        self.assertEqual(len(self.f.rows()),1)
        self.assertEqual(self.f.store.audit_checkpoint()[0],1)
        self.assertEqual(self.run_cli(['claim','--invitation-output',str(out)])[0],3)
        self.assertEqual(sum(verb=='POST' for verb,_ in self.mock.calls),1)
