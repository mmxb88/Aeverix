"""Prepare a separate durable and audited Sandbox pilot. No network or Stripe call."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import sys

from .audit_ops import load_audit, open_registry, write_new
from .checkout_binding import AuthenticatedBuyer
from .invitations import Invitations, digest
from .sandbox_acceptance import PilotAcceptance
from .sandbox_binding import SandboxBinding
from .sandbox_receiver import ROOT, runtime_guard
from .stripe_checkout import API_VERSION
from .webhooks import Inbox

PRODUCT='prod_aevrix_professional_sandbox'
PRICE='price_1Ugj3YCVQhFIRU99DS28HaSH'
RETURN_ORIGIN='https://aevrix-webhook-sandbox-preflight.onrender.com'

def initialize(root, customer):
    if not root.is_absolute() or root.parent.resolve()!=root.parent or not re.fullmatch(r'cus_[A-Za-z0-9]{1,120}',customer):
        raise ValueError('exact private root and Sandbox fixture customer required')
    root.mkdir(mode=0o700,exist_ok=False)
    proof=root/'checkpoint'
    proof.mkdir(mode=0o700)
    buyer=AuthenticatedBuyer(secrets.token_hex(32),customer)
    buyer_key=secrets.token_urlsafe(32)
    paths={'binding':root/'binding.sqlite','inbox':root/'receipts.sqlite',
           'invitation_db':root/'invitations.sqlite','audit_key':root/'audit.key',
           'audit_checkpoint':proof/'first.anchor','approved_buyer':root/'buyer.json'}
    def new(path,data):
        write_new(path,data)
    new(paths['audit_key'],secrets.token_bytes(32))
    new(root/'signing.key',secrets.token_bytes(32))
    new(paths['approved_buyer'],json.dumps({'principal':buyer.principal,'customer':buyer.customer,
                                       'credential_sha256':digest(buyer_key)}).encode())
    SandboxBinding.create(paths['binding'],authenticate=lambda:buyer,price=PRICE,product=PRODUCT)
    Inbox.create(paths['inbox'])
    Invitations.create(paths['invitation_db'])
    Invitations.enable_audit(paths['invitation_db'],load_audit(paths['audit_key']))
    idx,mac=open_registry(paths['invitation_db'],paths['audit_key']).audit_checkpoint()
    new(paths['audit_checkpoint'],f'aevrix.audit.checkpoint.v1 {idx} {mac}\n'.encode())
    cfg={k:str(v) for k,v in paths.items()}
    cfg.update(price=PRICE,product=PRODUCT,return_origin=RETURN_ORIGIN,api_version=API_VERSION)
    new(root/'acceptance.json',json.dumps(cfg).encode())
    PilotAcceptance(root/'acceptance.json',buyer_key) # Verify reopen and all permission guards.
    new(root/'buyer.credential',(buyer_key+'\n').encode('ascii'))
    new(root/'BOOTSTRAP-READY',b'AEVRIX_SANDBOX_STATE_V1\n')
    fd=os.open(root,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fixture-customer',required=True)
    p.add_argument('--allow-new-private-state',action='store_true')
    args=p.parse_args(argv)
    try:
        if not args.allow_new_private_state:
            raise ValueError()
        runtime_guard(os.environ,Path('/proc/self/mountinfo').read_text())
        os.umask(0o077)
        initialize(ROOT,args.fixture_customer)
        print('Private Sandbox state ready; no provider calls.',flush=True)
        return 0
    except Exception:
        print('Sandbox state not created or already present; inspect without overwriting.',file=sys.stderr)
        return 3

if __name__=='__main__':
    sys.exit(main())
