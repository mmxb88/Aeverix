"""Private operator handoff for the pinned Live Advisor candidate; no customer endpoint."""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from build_live_package import build
from .live_fulfillment import issue_from_receipt
from .live_license import LiveIssuer
from .live_webhooks import LiveInbox

CANDIDATE_SHA256 = '9cbc59d20c6fc1d12de343aac6c689738b75c67e836f1a8bd1ac274ce3568b88'


def private_dir(path):
    path = Path(path).absolute()
    s = path.lstat()
    if os.name != 'posix' or not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077:
        raise ValueError('private POSIX directory required')
    return path


def private_seed(path):
    path = Path(path).absolute()
    private_dir(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        s = os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077:
            raise ValueError('private seed required')
        seed = f.read(33)
    if len(seed) != 32:
        raise ValueError('invalid seed')
    return seed


def save(inbox, issuer, *, output, invoice, customer, subscription, ownership_confirmed):
    """Create one private, non-overwriting JSON handoff; no automatic delivery.

    Use a separately authenticated channel for the trust key and archive digest.
    Retry after failure requires a fresh Stripe evidence check; no exactly-once claim.
    """
    output = Path(output).absolute()
    directory = private_dir(output.parent)
    if os.path.lexists(output):
        raise FileExistsError('handoff exists')
    archive = build(Path(__file__).resolve().parents[1])
    sha = hashlib.sha256(archive).hexdigest()
    if not hmac.compare_digest(sha, CANDIDATE_SHA256):
        raise ValueError('candidate integrity failure')
    bundle = issue_from_receipt(inbox, issuer, invoice=invoice, customer=customer,
                                subscription=subscription, ownership_confirmed=ownership_confirmed)
    data = (json.dumps(dict(format='aevrix-live-handoff-v1', archive_sha256=sha,
                            license=bundle['license'], trust=bundle['trust']),
                       sort_keys=True, separators=(',', ':'))+'\n').encode('ascii')
    fd, name = tempfile.mkstemp(prefix='.handoff-', dir=directory)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.link(name, output, follow_symlinks=False)
        dfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
    finally:
        Path(name).unlink(missing_ok=True)
    return {'status': 'private_handoff_saved', 'archive_sha256': sha, 'delivered': False}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('inbox', 'signing-seed', 'sandbox-public-key', 'price', 'product', 'stripe-version',
                 'invoice', 'customer', 'subscription', 'output'):
        p.add_argument('--'+name, required=True)
    p.add_argument('--ownership-confirmed', action='store_true')
    a = p.parse_args(argv)
    try:
        if not a.ownership_confirmed:
            raise ValueError('independent ownership check required')
        inbox = LiveInbox(a.inbox, price=a.price, secret=os.environ.get('AEVRIX_STRIPE_LIVE_WEBHOOK_SECRET', ''),
                          sandbox_secret_sha256=os.environ.get('AEVRIX_SANDBOX_WEBHOOK_SHA256', ''))
        issuer = LiveIssuer(signing_key=Ed25519PrivateKey.from_private_bytes(private_seed(a.signing_seed)),
                            sandbox_public_key_hex=a.sandbox_public_key, stripe_key=os.environ.get('AEVRIX_STRIPE_LIVE_KEY', ''),
                            stripe_version=a.stripe_version, price=a.price, product=a.product)
        result = save(inbox, issuer, output=a.output, invoice=a.invoice, customer=a.customer,
                      subscription=a.subscription, ownership_confirmed=a.ownership_confirmed)
    except Exception:
        print('Live handoff denied or unavailable; inspect private output before retry.', file=sys.stderr)
        return 3
    print(json.dumps(result)); return 0


if __name__ == '__main__':
    sys.exit(main())
