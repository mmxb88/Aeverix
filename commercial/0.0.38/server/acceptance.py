"""Read-only Stripe sandbox acceptance; ephemeral local license and download."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from activate import activate, NoRedirect
from license_guard import read_bounded, verify
from .beta import Beta, make_server
from .checkout import fulfill
from .invitations import Invitations
from .run import ARCHIVE_SHA256
from .stripe_lookup import StripeLookup, StripeTestGET


def exercise(args, environ=None, transport_factory=StripeTestGET):
    env = os.environ if environ is None else environ
    key = env.get('AEVRIX_STRIPE_TEST_KEY', '')
    if not re.fullmatch(r'rk_test_[A-Za-z0-9_]+', key):
        raise ValueError('restricted sandbox credential required')
    archive = read_bounded(args.archive, 16 * 1024 * 1024)
    if hashlib.sha256(archive).hexdigest() != ARCHIVE_SHA256:
        raise ValueError('unexpected archive')
    transport = transport_factory(key, args.stripe_version)
    calls = 0
    def get(path, query, timeout):
        nonlocal calls
        calls += 1
        return transport(path, query, timeout)
    with tempfile.TemporaryDirectory(prefix='aevrix-acceptance-') as temp:
        root = Path(temp)
        registry = Invitations.create(root / 'invitations.db')
        token = fulfill(get, registry, args.session, args.customer, args.subscription,
                        args.price, args.product, ttl=300)
        beta = Beta(Ed25519PrivateKey.generate(), args.price, [],
                    StripeLookup(get, args.price, args.product), archive,
                    ARCHIVE_SHA256, registry=registry)
        trust = beta.trust(args.customer, args.subscription)
        trust_path = root / 'trust.json'
        trust_path.write_text(json.dumps(trust), encoding='utf-8')
        trust_path.chmod(0o600)
        license_path = root / 'license.txt'
        with make_server(beta) as server:
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                origin = f'http://127.0.0.1:{server.server_port}'
                activate(origin + '/v1/license', token, trust_path, license_path)
                license_token = license_path.read_text(encoding='ascii').strip()
                verify(license_token, trust)
                req = urllib.request.Request(origin + '/v1/download', headers={
                    'Authorization': 'Bearer ' + token, 'X-Aevrix-License': license_token})
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
                with opener.open(req, timeout=10) as response:
                    if (response.status != 200 or response.headers.get_content_type() != 'application/zip'
                        or response.headers.get('X-Archive-SHA256') != ARCHIVE_SHA256
                        or response.read(len(archive) + 1) != archive):
                        raise ValueError('download mismatch')
                registry.revoke(args.subscription)
                before = calls
                try:
                    with opener.open(req, timeout=10):
                        raise ValueError('revocation not enforced')
                except urllib.error.HTTPError as exc:
                    with exc:
                        if exc.code != 401:
                            raise ValueError('unexpected revocation response') from None
                if calls != before:
                    raise ValueError('revocation did not block lookup')
            finally:
                server.shutdown()
                t.join(3)
        return {'schema': 'aevrix.acceptance.v1', 'status': 'ok', 'mode': 'sandbox',
                'transport': 'stripe_https_get' if transport_factory is StripeTestGET else 'injected_test',
                'checks': ['checkout', 'paid_entitlement', 'activation', 'signed_license',
                           'archive_integrity', 'local_revocation'], 'stripe_get_calls': calls,
                'archive_sha256': ARCHIVE_SHA256}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('session', 'customer', 'subscription', 'price', 'product', 'stripe-version'):
        p.add_argument('--' + name, required=True)
    p.add_argument('--archive', default='professional-original.zip')
    args = p.parse_args(argv)
    try:
        result = exercise(args)
    except Exception:
        print(json.dumps({'schema':'aevrix.acceptance.v1','status':'not_passed',
                          'message':'Sandbox configuration, evidence or transport unavailable.'}))
        return 3
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
