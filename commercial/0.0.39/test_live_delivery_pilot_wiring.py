from base64 import b64encode
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from server import live_google_identity as private
from server import render_live_webhook_edge as edge


class DeliveryPilotWiring(TestCase):
    def test_render_edge_imports_without_site_packages(self):
        check = subprocess.run(
            [sys.executable, '-S', '-B', '-c',
             "from server import render_live_webhook_edge; "
             "import sys; assert 'cryptography' not in sys.modules"],
            cwd=Path(__file__).resolve().parent, capture_output=True, timeout=5)
        self.assertEqual(check.returncode, 0, check.stderr.decode('utf-8','replace'))

    def test_public_modes_never_enable_checkout_and_delivery_together(self):
        with patch.object(edge, 'LiveWebhookRelay'), patch.object(edge, 'IdentityEdge') as Identity, patch.object(edge,'mount') as mount:
            env={'RENDER':'true','RENDER_SERVICE_TYPE':'web',
                 'RENDER_SERVICE_ID':edge.SERVICE,'RENDER_EXTERNAL_HOSTNAME':edge.HOST,
                 'RENDER_EXTERNAL_URL':'https://'+edge.HOST,
                 edge._PREFIX+'PUBLIC_ORIGIN':'https://'+edge.HOST,
                 edge._PREFIX+'CERT_B64':b64encode(b'certificate fixture').decode(),
                 edge._PREFIX+'CERT_SHA256':'0'*64,
                 edge._PREFIX+'GRANT':'g'*43}
            for mode,checkout,delivery in [('webhook-and-identity',False,False),
                                          ('checkout-operator-pilot',True,False),
                                          ('delivery-operator-pilot',False,True)]:
                with self.subTest(mode=mode):
                    _,_,armed=edge.build(env|{edge._PREFIX+'MODE':mode})
                    self.assertTrue(armed)
                    for call in (Identity.call_args,mount.call_args):
                        self.assertIs(call.kwargs['checkout'],checkout)
                        self.assertIs(call.kwargs['delivery'],delivery)
            self.assertIs(edge.build(env|{edge._PREFIX+'MODE':'public-sales'})[2],False)

    def test_private_requires_existing_operator_pilot(self):
        env={'AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT':'g'*43}
        with patch.object(private,'PrivateTLS'), patch.object(private,'protect_private') as protect, patch.object(private,'mount') as mount:
            for value in ('1','0','true',''):
                protected_env=env|{'AEVRIX_PRIVATE_PILOT_DELIVERY':value}
                with self.subTest(value=value):
                    with self.assertRaises(ValueError):
                        private.private_identity_listener(protected_env,'127.0.0.1',None)
                protect.assert_not_called()
            app=SimpleNamespace(checkout=object())
            private.private_identity_listener(env,'127.0.0.1',None,pilot_app=app)
            for call in (protect.call_args,mount.call_args):
                self.assertIs(call.kwargs['checkout'],True)
                self.assertIs(call.kwargs['delivery'],False)
            private.private_identity_listener(env|{'AEVRIX_PRIVATE_PILOT_DELIVERY':'1'},
                                              '127.0.0.1',None,pilot_app=app)
            self.assertIs(protect.call_args.args[0],app)
            for call in (protect.call_args,mount.call_args):
                self.assertIs(call.kwargs['checkout'],False)
                self.assertIs(call.kwargs['delivery'],True)
