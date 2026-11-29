"""Private sandbox HTTPS client. Trust and endpoint are provisioned independently.
No redirects, proxies, public signup, or live licenses.
"""
import argparse
import getpass
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import ssl
import stat
import sys
import tempfile
import urllib.request
from urllib.parse import urlsplit
from activate import NoRedirect
from license_guard import LicenseError, decode_segment, read_bounded, unique, validate_trust, verify

ARCHIVE_SHA256 = '2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195'


def origin(value):
    if not isinstance(value, str) or not re.fullmatch(r'https://[a-zA-Z0-9.-]+(?::[1-9][0-9]{0,4})?', value):
        raise LicenseError('explicit HTTPS origin required')
    u = urlsplit(value)
    if not u.hostname or u.port is not None and not 1 <= u.port <= 65535:
        raise LicenseError('invalid origin')
    try:
        ipaddress.IPv4Address(u.hostname)
    except ValueError:
        if len(u.hostname) > 253 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label) for label in u.hostname.split('.')):
            raise LicenseError('invalid hostname')
    return value


def private_path(path, existing=True):
    path = Path(path).absolute()
    parent = path.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or (os.name == 'posix' and (parent.st_uid != os.getuid() or parent.st_mode & 0o077)):
        raise LicenseError('private directory required')
    try:
        st = path.lstat()
    except FileNotFoundError:
        if existing: raise
    else:
        if not stat.S_ISREG(st.st_mode) or (os.name == 'posix' and (st.st_uid != os.getuid() or st.st_mode & 0o077)):
            raise LicenseError('private regular file required')
    return path


def write_atomic(path, body):
    fd, temp = tempfile.mkstemp(prefix='.aevrix-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(body); f.flush(); os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp): os.unlink(temp)


class Client:
    def __init__(self, config_path, *, cafile=None):
        self.config_path = private_path(config_path)
        config = json.loads(read_bounded(self.config_path, 4096), object_pairs_hook=unique)
        if not isinstance(config, dict) or set(config) != {'origin', 'trust'}:
            raise LicenseError('invalid connection configuration')
        self.origin = origin(config['origin'])
        self.trust = config['trust']; validate_trust(self.trust)
        self.cafile = private_path(cafile) if cafile is not None else None
        context = ssl.create_default_context(cafile=str(self.cafile) if self.cafile else None)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(), urllib.request.HTTPSHandler(context=context))

    def _output(self, path, *protected):
        out = private_path(path, existing=False)
        for p in (self.config_path, self.cafile, *protected):
            if p is not None and (out.resolve() == p.resolve() or out.exists() and os.path.samefile(out, p)):
                raise LicenseError('protected input cannot be replaced')
        return out

    def _request(self, route, invitation, license=None):
        if not isinstance(invitation, str) or len(invitation) != 43 or len(decode_segment(invitation)) != 32:
            raise LicenseError('invalid invitation')
        is_license = route == '/v1/license'
        headers = {'Authorization': 'Bearer '+invitation, 'Accept-Encoding':'identity'}
        if is_license: headers['Content-Length'] = '0'
        else: headers['X-Aevrix-License'] = license
        req = urllib.request.Request(self.origin+route, method='POST' if is_license else 'GET', headers=headers)
        limit = 4096 if is_license else 16*1024*1024
        with self.opener.open(req, timeout=10) as res:
            if res.status != 200 or res.geturl() != self.origin+route or res.headers.get_all('Content-Type') != ['application/json' if is_license else 'application/zip']:
                raise LicenseError('unexpected response')
            if 'no-store' not in [x.strip().lower() for x in ','.join(res.headers.get_all('Cache-Control') or []).split(',')]:
                raise LicenseError('no-store required')
            lengths = res.headers.get_all('Content-Length') or []
            if len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,9}',lengths[0]) or not 0<int(lengths[0])<=limit or res.headers.get_all('Transfer-Encoding') or res.headers.get_all('Content-Encoding') not in (None,['identity']):
                raise LicenseError('invalid response framing')
            if not is_license and res.headers.get_all('X-Archive-SHA256') != [ARCHIVE_SHA256]:
                raise LicenseError('archive digest header mismatch')
            raw = res.read(limit+1)
            if len(raw) != int(lengths[0]): raise LicenseError('response length mismatch')
        return raw

    def activate(self, invitation, output):
        out = self._output(output)
        body = json.loads(self._request('/v1/license', invitation), object_pairs_hook=unique)
        if not isinstance(body, dict) or set(body) != {'license'}: raise LicenseError('invalid response')
        verify(body['license'], self.trust)
        write_atomic(out, (body['license']+'\n').encode('ascii'))

    def download(self, invitation, license_path, output):
        path = private_path(license_path)
        out = self._output(output, path)
        token = read_bounded(path,2050).decode('ascii').rstrip('\r\n')
        verify(token, self.trust)
        raw = self._request('/v1/download', invitation, token)
        if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),ARCHIVE_SHA256):
            raise LicenseError('archive digest mismatch')
        verify(token, self.trust)
        write_atomic(out, raw)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',required=True);p.add_argument('--ca-file')
    p.add_argument('operation',choices=['activate','download']);p.add_argument('--license-file',required=True);p.add_argument('--output')
    a=p.parse_args(argv)
    try:
        if not sys.stdin.isatty(): raise LicenseError('interactive terminal required')
        client=Client(a.config,cafile=a.ca_file)
        token=getpass.getpass('Private sandbox invitation: ')
        if a.operation=='activate' and a.output is None: client.activate(token,a.license_file)
        elif a.operation=='download' and a.output: client.download(token,a.license_file,a.output)
        else: raise LicenseError('invalid operation arguments')
    except Exception:
        print('Sandbox operation denied or unavailable; existing files preserved.',file=sys.stderr);return 3
    print('Sandbox operation completed.');return 0

if __name__=='__main__': sys.exit(main())
