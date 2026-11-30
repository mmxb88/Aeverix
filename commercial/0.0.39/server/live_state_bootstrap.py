"""Offline, explicit one-time initialization of the private Render Live stores."""
import fcntl
import os
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .checkout_binding import CheckoutBinding
from .google_sandbox_login import ISSUER
from .live_buyer_identity import LiveBuyerDirectory
from .live_delivery import LiveDelivery
from .live_license import LiveIssuer
from .live_render_runtime import STATE, SERVICE, STORES, PRICE, PRODUCT, PREFIX, compose, seed
from .live_webhooks import LiveInbox
from .stripe_checkout import API_VERSION

READY = '.initialized-v1'
INTENT = '.bootstrap-in-progress-v1'


def _new(dirfd, name, contents):
    with os.fdopen(os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                          0o600, dir_fd=dirfd), 'wb') as stream:
        stream.write(contents)
        stream.flush()
        os.fsync(stream.fileno())


def initialize(env, *, source, state=STATE):
    state = Path(state).absolute()
    if (env.get('RENDER') != 'true' or env.get('RENDER_SERVICE_TYPE') != 'pserv'
            or env.get('RENDER_SERVICE_ID') != SERVICE
            or state.resolve(strict=True) != state
            or (state == STATE and not STATE.parent.is_mount())):
        raise ValueError('exact private state and Render service required')
    LiveInbox._private(state, True)
    fd = os.open(state, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        opened, observed = os.fstat(fd), state.lstat()
        if (opened.st_uid != os.getuid() or opened.st_mode & 0o077
                or (opened.st_dev, opened.st_ino) != (observed.st_dev, observed.st_ino)):
            raise ValueError('private state directory required')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if os.listdir(fd):
            raise ValueError('existing state or interrupted initialization; no changes made')
        get = lambda name: env[PREFIX + name]
        with TemporaryDirectory(prefix='staging-', dir=state) as stage:
            p = Path(stage)
            issuer = LiveIssuer(signing_key=Ed25519PrivateKey.from_private_bytes(seed(get('SIGNER_SEED_HEX'))),
                sandbox_public_key_hex=get('SANDBOX_SIGNER_PUBLIC_HEX'), stripe_key=get('STRIPE_READ_KEY'),
                stripe_version=API_VERSION, price=PRICE, product=PRODUCT)
            LiveInbox.create(p/STORES[0], price=PRICE, secret=get('WEBHOOK_SECRET'),
                             sandbox_secret_sha256=get('SANDBOX_WEBHOOK_SHA256'))
            LiveBuyerDirectory.create(p/STORES[1], issuer=ISSUER, audience=get('GOOGLE_CLIENT'),
                                     key=seed(get('BUYERS_KEY_HEX')))
            CheckoutBinding.create(p/STORES[2], authenticate=lambda:None, price=PRICE, product=PRODUCT)
            LiveDelivery.create(p/STORES[3], issuer=issuer, authorize_buyer=lambda *args:None)
            compose(env, source=source, state=p)
            _new(fd, INTENT, b'aevrix-live-state-v1\n')
            os.fsync(fd)
            for name in STORES:
                with (p/name).open('rb') as stream:
                    os.fsync(stream.fileno())
                os.link(p/name, name, dst_dir_fd=fd, follow_symlinks=False)
            os.fsync(fd)
        os.fsync(fd)
        _new(fd, READY, b'aevrix-live-state-v1\n')
        os.fsync(fd)
        os.unlink(INTENT, dir_fd=fd)
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    try:
        initialize(os.environ, source=Path(__file__).resolve().parents[1])
    except (ValueError, TypeError, OSError, KeyError, RuntimeError, sqlite3.Error):
        # Do not expose the value, type or location of failing credentials.
        print('Live state initialization refused; inspect private state without overwriting it.')
        return 3
    print('Live state initialized; Checkout remains closed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
