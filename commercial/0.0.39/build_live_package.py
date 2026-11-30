"""Build the private Live Advisor distribution candidate, never publish it."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import zipfile

PINS = {
    'advisor.py': 'd56e4af2114b277d60ec910d1e7b8cdd49bd51919ded39e39ebd38b5c56e3e5d',
    'license_guard.py': 'b0b6ad4b19fd7b2c06eda2a71c93bc851e36e649618bd5682f279f62f88da01d',
    'live_advisor.py': '90b4e088b67808ffb6fdf6e37e26cb973012c8d6913d63347cf3e95127c94232',
    'live_license_guard.py': 'f3082fe8258e5ca1045c463723c1cc4cb108e998f03a75322e69c2f70ea2728e',
    'requirements.txt': '70d96cb5e00a94f59d9450d29f502e9a4e305febd379b5cc2d481c63a80f39f1',
}
README = b'''# AEVRIX Professional Live Advisor 0.0.39 - private release candidate

For approved recipients only; not an offer for sale. Requires Python 3.11+ and
cryptography as pinned in requirements.txt. Install dependencies from a trusted
package source. The dependency itself is not bundled.

Run: python live_advisor.py input.json --workload arithmetic --agents 32 --license-file /private/live.lic --trust-config /private/live-trust.json

Obtain the licence and independently authenticated trust configuration from the
operator over an authenticated private channel. Do not accept a trust key from
an unverified source. Licence lifetime is at most 24 hours; offline validation
cannot observe a later refund or revocation before expiry. Contact the operator
for renewal. This is not tamper-resistant DRM. The advisor analyzes supplied
measurements only; it does not guarantee savings, capacity or performance.

Verify the archive SHA-256 against the value received independently from the
operator before extraction. The enclosed manifest describes file integrity,
not publisher authentication. No Stripe keys, server code, customer data,
licences, or trust configuration are included. Keep the package private.
'''


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(root):
    root = Path(root)
    files = {}
    for name, expected in PINS.items():
        p = root / name
        if not stat.S_ISREG(p.lstat().st_mode):
            raise ValueError('regular source required')
        with p.open('rb') as f:
            data = f.read(65537)
        if len(data) > 65536 or digest(data) != expected:
            raise ValueError('source integrity failure')
        files[name] = data
    files['README-LIVE.md'] = README
    files['MANIFEST.sha256'] = ''.join(f'{digest(data)}  {name}\n' for name, data in sorted(files.items())).encode('ascii')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_STORED) as z:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data)
    return out.getvalue()


def write_candidate(path, data):
    path = Path(path).absolute()
    info = path.parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or (os.name == 'posix' and (info.st_uid != os.getuid() or info.st_mode & 0o077)):
        raise ValueError('private output directory required')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True)
    a = p.parse_args(argv)
    try:
        data = build(Path(__file__).parent)
        write_candidate(a.output, data)
    except (OSError, ValueError):
        print('Live package build denied or unavailable.', file=sys.stderr)
        return 3
    print(json.dumps({'status': 'candidate_built', 'sha256': digest(data), 'bytes': len(data), 'published': False}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
