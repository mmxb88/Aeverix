"""Private operator CLI: new bound Sandbox Checkout; no Live or hosted service."""
import argparse
import getpass
import json
from pathlib import Path
import sys
import time
import warnings

from license_guard import unique
from .audit_ops import open_registry, read_private, write_new
from .beta import Denied
from .sandbox_binding import SandboxBinding
from .sandbox_pilot import ApprovedPilotBuyer
from .stripe_checkout import StripeSandboxCheckout
from .stripe_lookup import StripeTestGET, check
from .webhooks import Inbox, MAX_BODY, authenticate

PATHS={'binding','inbox','invitation_db','audit_key','audit_checkpoint','approved_buyer'}
FIELDS=PATHS | {'price','product','return_origin','api_version'}


class PilotAcceptance:
    """Explicit private run. Constructing this class performs no API request."""

    def __init__(self, config_path, buyer_credential, *, clock=time.time):
        config=json.loads(read_private(config_path,8192),object_pairs_hook=unique)
        if type(config) is not dict or set(config)!=FIELDS:
            raise ValueError('invalid private acceptance configuration')
        paths=[Path(config[k]) for k in PATHS]
        if any(not p.is_absolute() for p in paths) or any(
                p.samefile(q) for i,p in enumerate(paths) for q in paths[:i]):
            raise ValueError('separate absolute private state required')
        if Path(config['audit_checkpoint']).parent.resolve() in {Path(config[k]).parent.resolve() for k in ('invitation_db','audit_key','binding','inbox')}:
            raise ValueError('separate audit anchor directory required')
        self.config,self.clock=config,clock
        verifier=ApprovedPilotBuyer(config['approved_buyer'])
        buyer=verifier(buyer_credential)
        if buyer is None:
            raise Denied()
        self.binding=SandboxBinding(config['binding'],authenticate=lambda:buyer,
                                    price=config['price'],product=config['product'],clock=clock)
        self.inbox=Inbox(config['inbox'])
        self.store=open_registry(config['invitation_db'],config['audit_key'],config['audit_checkpoint'])
        if self.store.audit is None or self.store.checkpoint is None:
            raise Denied()

    def _adapter(self, restricted_key, create=False):
        return StripeSandboxCheckout(key=restricted_key,price=self.config['price'],
                                     product=self.config['product'],version=self.config['api_version'],
                                     return_origin=self.config['return_origin'],allow_create=create)

    def _bound(self):
        buyer=self.binding._buyer()
        with self.binding._tx() as db:
            row=self.binding._row(db,buyer)
            if row is None or not self.binding._valid_session(row[4]):
                raise Denied()
            return row

    def checkout(self, restricted_key, *, allow_create=False):
        """Create/resume one server-created intent; never take a session from the caller."""
        if allow_create is not True:
            raise Denied()
        adapter=self._adapter(restricted_key,create=True)
        session=self.binding.start(adapter.create)
        customer,nonce,_,expires,stored,_,_=self._bound()
        if stored!=session:
            raise Denied()
        response=adapter.handoff(stored)
        check(response,id=stored,customer=customer,client_reference_id=nonce,expires_at=expires,status='open')
        if int(self.clock())>=expires:
            raise Denied()
        # Return only the validated open hosted target. A refresh or navigation is not proof.
        return response['handoff_url']

    def receipt(self, raw, signature, webhook_secret):
        """Accept only the exact separately delivered fresh signed Sandbox receipt."""
        session=self._bound()[4]
        now=int(self.clock())
        event=authenticate(raw,signature,webhook_secret,now)
        if event is None or event[1:]!=('checkout.session.completed',session):
            raise Denied()
        return self.inbox.receive(raw,signature,webhook_secret,now=now)

    def claim(self, restricted_key):
        """Recheck actual paid evidence before returning an existing or initial invite."""
        adapter=self._adapter(restricted_key)
        entitlement=StripeTestGET(restricted_key,self.config['api_version'])
        return self.binding.claim(adapter=adapter,inbox=self.inbox,
                                  invitations=self.store,entitlement_get=entitlement)


def prompt_hidden(label):
    if not (sys.stdin.isatty() and sys.stderr.isatty()):
        raise ValueError('only a private interactive terminal may read credentials')
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        return getpass.getpass(label)


def main(argv=None, *, read_secret=prompt_hidden):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',required=True)
    sub=p.add_subparsers(dest='operation',required=True)
    sub.add_parser('checkout').add_argument('--allow-sandbox-checkout',action='store_true')
    receipt=sub.add_parser('receipt')
    receipt.add_argument('--body',required=True)
    receipt.add_argument('--signature-file',required=True)
    sub.add_parser('claim').add_argument('--invitation-output',required=True)
    a=p.parse_args(argv)
    try:
        if a.operation=='checkout' and not a.allow_sandbox_checkout:
            raise Denied()
        if a.operation=='claim':
            out=Path(a.invitation_output).absolute()
            if out.exists() or out.is_symlink():
                raise Denied()
        pilot=PilotAcceptance(a.config,read_secret('Private buyer credential: '))
        if a.operation=='checkout':
            url=pilot.checkout(read_secret('Restricted Stripe Sandbox key: '),allow_create=True)
            print('Open only this Stripe-hosted Sandbox URL privately, using a Stripe test card only:')
            print(url)
        elif a.operation=='receipt':
            raw=read_private(a.body,MAX_BODY)
            signature=read_private(a.signature_file,2048).decode('ascii').rstrip('\r\n')
            status=pilot.receipt(raw,signature,read_secret('Sandbox webhook signing secret: '))
            if status not in ('queued','duplicate'):
                raise Denied()
            print('Signed Sandbox Checkout receipt verified.')
        else:
            invitation=pilot.claim(read_secret('Restricted Stripe Sandbox key: '))
            write_new(out,(invitation+'\n').encode('ascii'))
            print('Sandbox payment rechecked; private invitation saved.')
        return 0
    except Exception:
        print('Private Sandbox acceptance denied or unavailable.',file=sys.stderr)
        return 3


if __name__=='__main__':
    sys.exit(main())
