from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Lock
import unittest
from unittest.mock import Mock

from server.beta import Denied
from server.live_buyer_identity import LiveBuyerDirectory, VerifiedSubject
from server.live_customer_enrollment import CustomerEnrollment, CustomerIntent, RETRY_WINDOW, StripeLiveCustomerEnrollment

class CustomerEnrollmentTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.p=Path(t.name)/"buyers.sqlite"
        self.config=dict(issuer="https://accounts.google.com",audience="test-aevrix",key=b"J"*32)
        self.directory=LiveBuyerDirectory.create(self.p,**self.config)
        self.id=VerifiedSubject(self.config["issuer"],self.config["audience"],"opaque-google-subject")
        self.principal=self.directory.principal(self.id)
        self.now=30000
        self.resolver=self.new()
        self.resolver.initialize()
        self.seen={}; self.lock=Lock()

    def new(self,permit=lambda p: True):
        d=LiveBuyerDirectory(self.p,**self.config)
        return CustomerEnrollment(d,permit=permit,clock=lambda: self.now)

    def fixture(self, customer="cus_First", principal=None, live=True):
        return dict(id=customer,object="customer",livemode=live,metadata={"project":"aevrix",
                    "aevrix_principal":principal or self.principal},email="fixture@example.invalid")

    def create(self,intent):
        with self.lock:
            return self.seen.setdefault(intent.idempotency_key,self.fixture())

    def enroll(self,resolver=None):
        return (resolver or self.resolver).enroll(self.id,create_customer=self.create,read_customer=lambda _:self.fixture())

    def test_concurrent_requests_and_restart_reuse_one_customer(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            got=list(pool.map(lambda n:self.enroll(self.new()),range(8)))
        self.assertEqual(len(set(got)),1)
        self.assertEqual(len(self.seen),1)
        self.assertEqual(self.enroll(self.new()),got[0])
        self.assertNotIn(b"opaque-google-subject",self.p.read_bytes())
        self.assertNotIn(b"fixture@example.invalid",self.p.read_bytes())

    def test_ambiguous_post_retries_same_key_after_reopen(self):
        def ambiguous(intent):
            self.create(intent)
            raise TimeoutError()
        with self.assertRaises(TimeoutError):
            self.resolver.enroll(self.id,create_customer=ambiguous,read_customer=lambda _:self.fixture())
        self.assertEqual(self.enroll(self.new()).customer,"cus_First")
        self.assertEqual(len(self.seen),1)

    def test_old_ambiguous_post_never_mints_a_new_key(self):
        with self.assertRaises(TimeoutError):
            self.resolver.enroll(self.id,create_customer=Mock(side_effect=TimeoutError),read_customer=Mock())
        self.now+=RETRY_WINDOW
        with self.assertRaises(Denied):
            self.enroll(self.new())
        self.assertEqual(self.seen,{})

    def test_invalid_subject_policy_wrong_customer_and_testmode_are_denied(self):
        with self.assertRaises(Denied):
            self.enroll(self.new(permit=lambda p:False))
        sender=Mock()
        with self.assertRaises(Denied):
            self.resolver.enroll({"subject":"opaque-google-subject"},create_customer=sender,read_customer=sender)
        sender.assert_not_called()
        for row in (self.fixture(live=False),self.fixture(customer="cus_Second"),self.fixture(principal="8"*64)):
            with self.assertRaises(Denied):
                self.resolver.enroll(self.id,create_customer=self.create,read_customer=lambda _:row)
        with self.assertRaises(Denied):
            self.directory.resolve(self.id)

    def test_disabled_principal_is_never_reenrolled_even_after_restart(self):
        self.enroll()
        self.assertTrue(self.directory.disable(self.id))
        with self.assertRaises(Denied):
            self.enroll(self.new())
        self.assertEqual(len(self.seen),1)

    def test_transport_has_only_customer_operations_and_no_pii_or_payment(self):
        with self.assertRaises(ValueError):
            StripeLiveCustomerEnrollment(read_key="rk_live_A",write_key="rk_live_A")
        disabled=StripeLiveCustomerEnrollment(read_key="rk_live_A",write_key="rk_live_B")
        with self.assertRaises(Denied):
            disabled.create(CustomerIntent(self.principal,"8"*64))
        co=StripeLiveCustomerEnrollment(read_key="rk_live_A",write_key="rk_live_B",enabled=True)
        co._writer._perform=Mock(return_value=self.fixture())
        co._perform=Mock(return_value=self.fixture())
        got=co.create(CustomerIntent(self.principal,"8"*64))
        self.assertNotIn("email",got)
        co._writer._perform.assert_called_once_with("/v1/customers",form={
            "metadata[aevrix_principal]":self.principal,"metadata[project]":"aevrix"},idempotency="8"*64)
        co.retrieve(got["id"])
        co._perform.assert_called_once_with("/v1/customers/cus_First",form=None,idempotency=None)
        with self.assertRaises(Denied):
            co.retrieve("cus_X/../../payment_intents")

    def test_verified_gmail_pins_exactly_one_google_subject_without_storing_email(self):
        from server.live_customer_enrollment import PilotGoogleIdentity
        selected='operator.fixture@gmail.com'
        pin=PilotGoogleIdentity(self.directory,selected)
        pin.verify_schema()
        for email in (None, 'other@gmail.com','operatorfixture@gmail.com'):
            with self.assertRaises(Denied):
                pin.pin(VerifiedSubject(self.id.issuer,self.id.audience,self.id.subject,email))
        self.assertFalse(pin.allows(self.principal))
        identity=VerifiedSubject(self.id.issuer,self.id.audience,self.id.subject,selected)
        self.assertEqual(pin.pin(identity),self.principal)
        restarted=PilotGoogleIdentity(self.new().directory,selected)
        self.assertTrue(restarted.allows(self.principal))
        self.assertEqual(restarted.pin(identity),self.principal)
        with self.assertRaises(Denied):
            restarted.pin(VerifiedSubject(self.id.issuer,self.id.audience,'different-sub',selected))
        self.assertNotIn(selected.encode(),self.p.read_bytes())
