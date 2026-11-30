from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from server.beta import Denied
from server.checkout_binding import CheckoutBinding
from server.live_buyer_identity import LiveBuyerDirectory, VerifiedSubject

class BuyerIdentityTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.args=dict(issuer='https://id.example.invalid',audience='aevrix-production',
                       key=bytes(range(32)))
        self.path=self.root/'buyers.sqlite'
        self.db=LiveBuyerDirectory.create(self.path,**self.args)
        self.a=self.identity('AlphaStableSubject')
        self.b=self.identity('BravoStableSubject')

    def identity(self,subject):
        return VerifiedSubject(self.args['issuer'],self.args['audience'],subject)

    def proof(self,identity,live=True):
        return lambda customer:dict(id=customer,object='customer',livemode=live,
             metadata={'aevrix_principal':self.db.principal(identity)},email='fiction@example.invalid')

    def test_verified_subject_resolves_to_existing_checkout_binder_after_reopen(self):
        yes=self.db.enrol(self.a,'cus_One',read_customer=self.proof(self.a))
        self.assertEqual(yes,self.db.enrol(self.a,'cus_One',read_customer=self.proof(self.a)))
        reopen=LiveBuyerDirectory(self.path,**self.args)
        bound=CheckoutBinding.create(self.root/'checkout.sqlite',authenticate=lambda:reopen.resolve(self.a),
                                      price='price_Test',product='prod_Test')
        self.assertEqual(bound._buyer(),yes)
        raw=self.path.read_bytes()
        self.assertNotIn(b'AlphaStableSubject',raw)
        self.assertNotIn(b'fiction@example.invalid',raw)

    def test_mismatched_mode_audience_proof_and_key_fail_closed(self):
        for who in (dict(issuer=self.a.issuer,subject=self.a.subject,audience=self.a.audience),
                    VerifiedSubject(self.a.issuer,'another-app',self.a.subject),
                    VerifiedSubject('https://wrong.example.invalid',self.a.audience,self.a.subject)):
            with self.assertRaises(Denied): self.db.resolve(who)
        for check in (self.proof(self.a,live=False),self.proof(self.b)):
            with self.assertRaises(Denied): self.db.enrol(self.a,'cus_One',read_customer=check)
        with self.assertRaises(ValueError):
            LiveBuyerDirectory(self.path,**dict(self.args,key=b'x'*32))
        with self.assertRaises(Denied): self.db.resolve(self.a)

    def test_concurrent_binding_can_never_transfer_and_disable_is_durable(self):
        def enroll(identity):
            try:return self.db.enrol(identity,'cus_Shared',read_customer=self.proof(identity))
            except Denied:return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            rows=list(pool.map(enroll,(self.a,self.b)))
        self.assertEqual(sum(x is not None for x in rows),1)
        winner,loser=(self.a,self.b) if rows[0] else (self.b,self.a)
        self.assertTrue(self.db.disable(winner))
        reopen=LiveBuyerDirectory(self.path,**self.args)
        with self.assertRaises(Denied): reopen.resolve(winner)
        for who in (winner,loser):
            with self.assertRaises(Denied): reopen.enrol(who,'cus_Shared',read_customer=self.proof(who))
