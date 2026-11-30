"""Operator-approved Sandbox customer CLI; no live payments or public signup."""
import argparse
import getpass
import json
import re
import sys
import urllib.request

from license_guard import LicenseError, decode_segment, read_bounded, unique
from remote_client import Client, private_path, write_atomic


def _secret(value):
    if not isinstance(value, str) or len(value) != 43 or len(decode_segment(value)) != 32:
        raise LicenseError('invalid private credential')
    return value


def retrieve(client, capability, output):
    """Recover an invitation from a separately provisioned capability over verified TLS."""
    if not isinstance(capability, str) or not re.fullmatch(r'[0-9a-f]{64}\.[A-Za-z0-9_-]{43}', capability):
        raise LicenseError('invalid claim capability')
    _secret(capability.split('.')[1])
    out = client._output(output)
    url = client.origin+'/v1/claim'
    req = urllib.request.Request(url, method='POST', headers={
        'Authorization':'Bearer '+capability, 'Content-Length':'0', 'Accept-Encoding':'identity'})
    with client.opener.open(req, timeout=10) as res:
        if res.status != 200 or res.geturl() != url or res.headers.get_all('Content-Type') != ['application/json']:
            raise LicenseError('unexpected claim response')
        if 'no-store' not in [x.strip().lower() for x in ','.join(res.headers.get_all('Cache-Control') or []).split(',')]:
            raise LicenseError('no-store required')
        lengths = res.headers.get_all('Content-Length') or []
        if (len(lengths) != 1 or not re.fullmatch(r'[1-9][0-9]{0,3}', lengths[0]) or int(lengths[0]) > 4096
                or res.headers.get_all('Transfer-Encoding') or res.headers.get_all('Content-Encoding') not in (None,['identity'])):
            raise LicenseError('invalid response framing')
        raw = res.read(4097)
        if len(raw) != int(lengths[0]):
            raise LicenseError('response length mismatch')
    body = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(body, dict) or set(body) != {'invitation'}:
        raise LicenseError('invalid claim response')
    write_atomic(out, (_secret(body['invitation'])+'\n').encode('ascii'))


def _invitation(path):
    path = private_path(path)
    raw = read_bounded(path, 45).decode('ascii').rstrip('\r\n')
    return path, _secret(raw)


def activate_saved(client, invitation, license_file):
    path, token = _invitation(invitation)
    client._output(license_file, path)
    client.activate(token, license_file)


def download_saved(client, invitation, license_file, output):
    path, token = _invitation(invitation)
    client._output(output, path, private_path(license_file))
    client.download(token, license_file, output)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True)
    p.add_argument('--ca-file')
    p.add_argument('--invitation-file', required=True)
    sub = p.add_subparsers(dest='operation', required=True)
    sub.add_parser('claim')
    for name in ('activate', 'download'):
        op = sub.add_parser(name)
        op.add_argument('--license-file', required=True)
        if name == 'download': op.add_argument('--output', required=True)
    a = p.parse_args(argv)
    try:
        client = Client(a.config, cafile=a.ca_file)
        if a.operation == 'claim':
            if not sys.stdin.isatty(): raise LicenseError('interactive terminal required')
            retrieve(client, getpass.getpass('Private Sandbox claim capability: '), a.invitation_file)
        elif a.operation == 'activate':
            activate_saved(client, a.invitation_file, a.license_file)
        else:
            download_saved(client, a.invitation_file, a.license_file, a.output)
    except Exception:
        print('Sandbox operation denied or unavailable; existing files preserved.', file=sys.stderr)
        return 3
    print('Sandbox operation completed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
