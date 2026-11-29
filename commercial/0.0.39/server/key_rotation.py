"""Offline sandbox signing-key preparation; no automatic trust or live rotation."""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import read_bounded, unique, validate_trust
from remote_client import private_path, origin
from .recovery import publish


def public_hex(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def fingerprint(public):
    if not isinstance(public, str) or re.fullmatch(r'[0-9a-f]{64}', public) is None or public == '0'*64:
        raise ValueError('invalid public key')
    return hashlib.sha256(bytes.fromhex(public)).hexdigest()


def save_new(path, raw):
    path = private_path(path, existing=False)
    if path.exists():
        raise FileExistsError('destination exists')
    with tempfile.TemporaryDirectory(prefix='.rotation-', dir=path.parent) as d:
        temp = Path(d)/'output'
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        publish(temp, path)


def generate(path):
    key = Ed25519PrivateKey.generate()
    public = public_hex(key)
    seed = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    save_new(path, seed)
    return {'schema':'aevrix.signing-key.v1', 'public_key_hex':public, 'sha256':fingerprint(public)}


def prepare_trust(source, destination, new_public, expected_sha256):
    # The fingerprint must be authenticated separately by the operator; a response
    # from the license service or old signing key is not a trust authority.
    actual = fingerprint(new_public)
    if not isinstance(expected_sha256, str) or re.fullmatch(r'[0-9a-f]{64}', expected_sha256) is None or not hmac.compare_digest(actual, expected_sha256):
        raise ValueError('independent fingerprint mismatch')
    cfg = json.loads(read_bounded(private_path(source), 4096), object_pairs_hook=unique)
    if isinstance(cfg, dict) and set(cfg) == {'origin', 'trust'}:
        origin(cfg['origin']); trust = cfg['trust']
    else:
        trust = cfg
    validate_trust(trust)
    if hmac.compare_digest(trust['public_key_hex'].lower(), new_public):
        raise ValueError('replacement key must differ')
    trust['public_key_hex'] = new_public
    validate_trust(trust)
    save_new(destination, (json.dumps(cfg, sort_keys=True, separators=(',', ':'))+'\n').encode('ascii'))
    return {'schema':'aevrix.trust-rotation.v1', 'sha256':actual}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    g = sub.add_parser('generate'); g.add_argument('--output', required=True)
    t = sub.add_parser('prepare-trust'); t.add_argument('--source', required=True); t.add_argument('--output', required=True)
    t.add_argument('--public-key', required=True); t.add_argument('--sha256', required=True)
    a = p.parse_args(argv)
    try:
        result = generate(a.output) if a.command == 'generate' else prepare_trust(a.source, a.output, a.public_key, a.sha256)
    except Exception:
        print('Key preparation denied or unavailable.', file=sys.stderr); return 3
    print(json.dumps(result, sort_keys=True)); return 0


if __name__ == '__main__': sys.exit(main())
