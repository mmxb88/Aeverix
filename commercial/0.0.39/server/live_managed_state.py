"""Explicit offline creation of two new Managed-only SQLite stores.

Existing production stores are never rewritten. Start the app only after a
private operator has run this with the signer currently used for delivery.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import fcntl
import os
import sqlite3

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .checkout_binding import CheckoutBinding
from .live_delivery import LiveDelivery
from .live_license import LiveIssuer
from .live_render_runtime import STATE, SERVICE, STORES, PRICE, PRODUCT, PREFIX, seed
from .live_state_bootstrap import READY, INTENT
from .live_webhooks import LiveInbox
from .stripe_checkout import API_VERSION

BINDING = 'managed-checkout.sqlite'
DELIVERY = 'managed-initial-delivery.db'


def initialize(env, *, state=STATE):
    state = Path(state).absolute()
    if (env.get('RENDER')!='true' or env.get('RENDER_SERVICE_TYPE')!='pserv'
            or env.get('RENDER_SERVICE_ID')!=SERVICE or env.get(PREFIX+'MANAGED_INIT')!='1'
            or state.resolve(strict=True)!=state
            or (state==STATE and not state.parent.is_mount())):
        raise ValueError('exact private existing state and explicit provisioning required')
    LiveInbox._private(state,True)
    fd=os.open(state,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        opened, observed = os.fstat(fd), state.lstat()
        if (opened.st_dev,opened.st_ino)!=(observed.st_dev,observed.st_ino):
            raise ValueError('private directory changed')
        for name in (*STORES,READY):
            LiveInbox._private(state/name)
        with (state/READY).open('rb') as ready:
            if ready.read(64)!=b'aevrix-live-state-v1\n' or os.path.lexists(state/INTENT):
                raise ValueError('legacy state incomplete')
        if any(os.path.lexists(state/name) for name in (BINDING,DELIVERY)):
            raise ValueError('Managed stores already exist or need operator review')
        key=lambda name:env[PREFIX+name]
        issuer=LiveIssuer(signing_key=Ed25519PrivateKey.from_private_bytes(seed(key('SIGNER_SEED_HEX'))),
            sandbox_public_key_hex=key('SANDBOX_SIGNER_PUBLIC_HEX'),stripe_key=key('STRIPE_READ_KEY'),
            stripe_version=API_VERSION,price=PRICE,product=PRODUCT)
        # Ensure the production signer/policy is the original, without sending a request.
        LiveDelivery(state/STORES[3],issuer=issuer,authorize_buyer=lambda *args:None)
        with TemporaryDirectory(prefix='managed-staging-',dir=state) as name:
            temp=Path(name)
            CheckoutBinding.create(temp/BINDING,authenticate=lambda:None,price=PRICE,product=PRODUCT)
            LiveDelivery.create(temp/DELIVERY,issuer=issuer,authorize_buyer=lambda *args:None)
            for name in (BINDING,DELIVERY):
                with (temp/name).open('rb') as stream:
                    os.fsync(stream.fileno())
                os.link(temp/name,name,dst_dir_fd=fd,follow_symlinks=False)
            os.fsync(fd)
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    try:
        initialize(os.environ)
    except (ValueError,TypeError,KeyError,OSError,RuntimeError,sqlite3.Error):
        print('Managed state initialization refused; inspect existing state privately.')
        return 3
    return 0


if __name__=='__main__':
    raise SystemExit(main())
