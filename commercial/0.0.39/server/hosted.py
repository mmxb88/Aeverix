"""Explicit WSGI factory for a private, audited Stripe sandbox; no listener."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import read_bounded, ref, unique
from remote_client import origin
from .audit_ops import load_audit, read_checkpoint, read_private
from .beta import Beta
from .gateway import Gateway
from .invitations import Invitations
from .run import ARCHIVE_SHA256
from .stripe_lookup import StripeLookup, StripeTestGET

FIELDS = {'db', 'signing_key', 'audit_key', 'checkpoint', 'archive',
          'price', 'product', 'stripe_version', 'origin'}
MAINTENANCE_AT = 8000


def build(config_path, environ=None, transport_factory=StripeTestGET):
    """No external requests, migrations, or listener creation at startup."""
    env = os.environ if environ is None else environ
    key = env.get('AEVRIX_STRIPE_TEST_KEY', '')
    if not isinstance(key, str) or not re.fullmatch(r'rk_test_[A-Za-z0-9_]+', key):
        raise ValueError('restricted sandbox credential required')
    config = json.loads(read_private(config_path, 8192), object_pairs_hook=unique)
    if not isinstance(config, dict) or set(config) != FIELDS:
        raise ValueError('invalid hosted configuration')
    for name in ('db', 'signing_key', 'audit_key', 'checkpoint', 'archive'):
        path = config[name]
        if not isinstance(path, str) or not Path(path).is_absolute():
            raise ValueError('absolute paths required')
    paths = [Path(config[n]) for n in ('db', 'signing_key', 'audit_key', 'checkpoint', 'archive')]
    for i, p in enumerate(paths):
        for q in paths[:i]:
            if p.samefile(q):
                raise ValueError('distinct configuration inputs required')
    if paths[3].parent.resolve() in {p.parent.resolve() for p in paths[:3]}:
        raise ValueError('separate checkpoint directory required')
    external_origin = origin(config['origin'])
    if not ref(config['price'], 'price_') or not ref(config['product'], 'prod_'):
        raise ValueError('invalid sandbox price/product')
    version = config['stripe_version']
    if not isinstance(version, str) or not re.fullmatch(r'20[0-9]{2}-[0-9]{2}-[0-9]{2}\.[a-z]+', version):
        raise ValueError('explicit Stripe API version required')
    audit = load_audit(paths[2])
    signing_seed = read_private(paths[1], 32)
    if len(signing_seed) != 32 or hmac.compare_digest(signing_seed, audit.key):
        raise ValueError('distinct signing and audit keys required')
    registry = Invitations(paths[0], audit=audit, checkpoint=read_checkpoint(paths[3]))
    seq, _ = registry.audit_checkpoint()
    if seq >= MAINTENANCE_AT:
        raise ValueError('audit maintenance required before startup')
    archive = read_bounded(paths[4], 16 * 1024 * 1024)
    if not hmac.compare_digest(hashlib.sha256(archive).hexdigest(), ARCHIVE_SHA256):
        raise ValueError('archive integrity failure')
    lookup = StripeLookup(transport_factory(key, version), config['price'], config['product'])
    beta = Beta(Ed25519PrivateKey.from_private_bytes(signing_seed), config['price'], [],
                lookup, archive, ARCHIVE_SHA256, registry=registry)
    return Gateway(beta, external_origin)


def create_app():
    """Call once in a single-process WSGI server; ingress is externally trusted."""
    return build(os.environ.get('AEVRIX_HOSTED_CONFIG', ''))


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True)
    a = p.parse_args(argv)
    try:
        build(a.config)
    except Exception:
        print('Hosted sandbox configuration denied or unavailable.', file=sys.stderr)
        return 3
    print('Hosted sandbox configuration valid; no network checks performed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
