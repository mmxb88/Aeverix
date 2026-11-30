import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from server.sandbox_acceptance import PilotAcceptance
from server.sandbox_state_bootstrap import initialize, PRODUCT, PRICE


class BootstrapTests(unittest.TestCase):
    def test_state_is_private_audited_and_reopens_without_checkout(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'pilot'
            initialize(root,'cus_SyntheticPilot')
            cfg=json.loads((root/'acceptance.json').read_text())
            buyer=(root/'buyer.credential').read_text().strip()
            pilot=PilotAcceptance(root/'acceptance.json',buyer)
            self.assertEqual((cfg['price'],cfg['product']),(PRICE,PRODUCT))
            self.assertEqual(pilot.binding._buyer().customer,'cus_SyntheticPilot')
            self.assertEqual(pilot.store.audit_checkpoint()[0],0)
            self.assertTrue((root/'BOOTSTRAP-READY').exists())
            self.assertTrue(all(not p.stat().st_mode&0o077 for p in [root,*root.rglob('*')]))
            self.assertNotIn(buyer,(root/'buyer.json').read_text())

    def test_existing_or_noncanonical_state_not_overwritten(self):
        with TemporaryDirectory() as tmp:
            parent=Path(tmp)
            root=parent/'actual'
            root.mkdir()
            (root/'historical').write_text('keep')
            with self.assertRaises(FileExistsError):
                initialize(root,'cus_SyntheticPilot')
            self.assertEqual((root/'historical').read_text(),'keep')
            with self.assertRaises(ValueError):
                initialize(parent/'new','not_customer')
            self.assertFalse((parent/'new').exists())
