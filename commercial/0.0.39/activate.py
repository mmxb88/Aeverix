"""Activate a sandbox license against an explicitly trusted local beta server."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import urllib.request
from urllib.parse import urlsplit
from license_guard import LicenseError, read_bounded, unique, verify, validate_trust

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def activate(url, invitation, trust_path, output):
    # No external hosts, redirects, proxies, query or credentials in URL.
    parsed = urlsplit(url)
    if not re.fullmatch(r'http://127\.0\.0\.1:[1-9][0-9]{0,4}/v1/license', url) or not 1 <= parsed.port <= 65535:
        raise LicenseError('only explicit loopback beta endpoint allowed')
    if not isinstance(invitation, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', invitation):
        raise LicenseError('invalid invitation')
    trust = json.loads(read_bounded(trust_path, 4096), object_pairs_hook=unique)
    validate_trust(trust)
    req = urllib.request.Request(url, method='POST', headers={'Authorization': 'Bearer '+invitation, 'Content-Length':'0'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=10) as res:
        if res.status != 200 or res.headers.get_content_type() != 'application/json' or 'no-store' not in res.headers.get('Cache-Control','').lower().split(','):
            raise LicenseError('unexpected response')
        raw = res.read(4097)
    if len(raw)>4096: raise LicenseError('response too large')
    body = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(body,dict) or set(body)!= {'license'}: raise LicenseError('invalid response')
    verify(body['license'], trust)
    # Operator must select an already private directory. POSIX tempfile uses 0600.
    output = Path(output)
    if output.resolve() == Path(trust_path).resolve(): raise LicenseError('cannot replace trust')
    fd, temp = tempfile.mkstemp(prefix='.license-', dir=output.parent)
    try:
        with os.fdopen(fd,'w',encoding='ascii') as f:
            f.write(body['license']+'\n'); f.flush(); os.fsync(f.fileno())
        os.replace(temp, output)
    finally:
        if os.path.exists(temp): os.unlink(temp)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--endpoint',default='http://127.0.0.1:8787/v1/license')
    p.add_argument('--trust-config',required=True)
    p.add_argument('--license-file',required=True)
    a=p.parse_args()
    try:
        if not sys.stdin.isatty(): raise LicenseError('interactive terminal required')
        activate(a.endpoint,getpass.getpass('Private beta invitation: '),a.trust_config,a.license_file)
    except (OSError, ValueError, TypeError, RecursionError):
        print('Activation denied or unavailable; previous license preserved.',file=sys.stderr);return 3
    print('Sandbox license verified and saved.');return 0

if __name__=='__main__': sys.exit(main())
