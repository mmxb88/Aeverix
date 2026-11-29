"""Launch the private loopback Stripe sandbox beta. No live payments or public bind."""
import argparse
import os
import re
import stat
import sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import read_bounded
from .beta import Beta, make_server
from .invitations import Invitations
from .stripe_lookup import StripeLookup, StripeTestGET

ARCHIVE_SHA256 = '2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195'


def load_private_key(path):
    path = Path(path).absolute()
    Invitations._check_parent(path)
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or (os.name == 'posix' and (st.st_uid != os.getuid() or st.st_mode & 0o077)):
        raise ValueError('private regular signing key required')
    raw = read_bounded(path,32)
    if len(raw) != 32:
        raise ValueError('raw 32-byte Ed25519 key required')
    return Ed25519PrivateKey.from_private_bytes(raw)


def build(args, environ=None, transport_factory=StripeTestGET):
    env = os.environ if environ is None else environ
    key = env.get('AEVRIX_STRIPE_TEST_KEY','')
    if not re.fullmatch(r'rk_test_[A-Za-z0-9_]+',key):
        raise ValueError('restricted sandbox key required')
    if not 1 <= args.port <= 65535:
        raise ValueError('invalid port')
    registry = Invitations(args.db)
    signing = load_private_key(args.signing_key)
    archive = read_bounded(args.archive,16*1024*1024)
    lookup = StripeLookup(transport_factory(key,args.stripe_version),args.price,args.product)
    return Beta(signing,args.price,[],lookup,archive,ARCHIVE_SHA256,registry=registry)


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',required=True)
    p.add_argument('--signing-key',required=True)
    p.add_argument('--archive',required=True)
    p.add_argument('--price',required=True)
    p.add_argument('--product',required=True)
    p.add_argument('--stripe-version',required=True)
    p.add_argument('--port',type=int,default=8787)
    p.add_argument('--check-config',action='store_true')
    return p


def main(argv=None):
    a=parser().parse_args(argv)
    try:
        beta=build(a)
        if a.check_config:
            print('Local sandbox configuration valid; Stripe connectivity not tested.')
            return 0
        with make_server(beta,a.port) as server:
            print('Private sandbox beta listening on loopback.',flush=True)
            try: server.serve_forever()
            except KeyboardInterrupt: pass
        return 0
    except Exception:
        print('Sandbox configuration or server unavailable.',file=sys.stderr)
        return 3


if __name__=='__main__':sys.exit(main())
