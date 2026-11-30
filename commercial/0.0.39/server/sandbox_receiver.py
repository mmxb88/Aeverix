"""Time-bounded, private Render Sandbox receipt receiver. No Stripe API calls."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from license_guard import unique
from .audit_ops import read_private
from .sandbox_acceptance import PilotAcceptance, prompt_hidden
from .sandbox_listener import SandboxListener
from .sandbox_receipt_handoff import PrivateReceiptPush, ROUTE

SERVICE = 'srv-dc69lbh5efls73avjf50'
HOST = 'aevrix-sandbox-private-0vrm'
PORT = 10041
MOUNT = Path('/var/data')
ROOT = MOUNT / 'aevrix-bound-checkout-v1'
NETWORKS = tuple(ipaddress.IPv4Network(x) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))


def runtime_guard(env, mounts):
    if (env.get('RENDER')!='true' or env.get('RENDER_SERVICE_TYPE')!='pserv'
            or env.get('RENDER_SERVICE_ID')!=SERVICE or env.get('AEVRIX_BOUND_SANDBOX')!='1'
            or not any(len(f:=line.split())>5 and f[4]==str(MOUNT) for line in mounts.splitlines())):
        raise ValueError('exact private Render Sandbox and mounted disk required')


def private_ip(text):
    candidates=set()
    for token in text.split():
        try:
            ip=ipaddress.IPv4Address(token)
        except ipaddress.AddressValueError:
            continue
        if any(ip in net for net in NETWORKS):
            candidates.add(str(ip))
    if len(candidates)!=1:
        raise ValueError('one isolated private instance address required')
    return candidates.pop()


def build_listener(root, ip, buyer, signing_secret, *, host=HOST, port=PORT, clock=time.time):
    for p in (root, *root.parents):
        if p.is_symlink():
            raise ValueError('symlink in private state path')
    config=json.loads(read_private(root/'acceptance.json',8192),object_pairs_hook=unique)
    for k in ('binding','inbox','invitation_db','audit_key','audit_checkpoint','approved_buyer'):
        p=Path(config[k])
        if (p.resolve()!=p or not p.is_relative_to(root) or p.parent==root and k=='audit_checkpoint'):
            raise ValueError('separate private pilot state required')
    pilot=PilotAcceptance(root/'acceptance.json',buyer,clock=clock)
    name=f'{host}:{port}'
    capture=PrivateReceiptPush(pilot,external_origin='https://'+name,permit_path=root/'permit.json',
                               webhook_secret=signing_secret,allow=True)
    end=capture.permit['expires']
    if not capture.permit['created']<=int(clock())<end:
        raise ValueError('inactive grant')
    pin=read_private(root/'certificate.sha256',65).decode('ascii').strip()
    listener=SandboxListener((ip,port),app=capture,route=ROUTE,host=name,
                             tls_identity=(root/'receiver.pem',root/'receiver.key',pin))
    listener.timeout=0.25
    return listener,end


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-exact-sandbox-receipt',action='store_true')
    args=parser.parse_args(argv)
    try:
        if not args.allow_exact_sandbox_receipt:
            raise ValueError('explicit Sandbox consent required')
        runtime_guard(os.environ,Path('/proc/self/mountinfo').read_text())
        os.umask(0o077)
        ip=private_ip(subprocess.run(['hostname','-I'],timeout=4,check=True,
                                     capture_output=True,text=True).stdout)
        buyer=prompt_hidden('Private pilot buyer credential: ')
        secret=prompt_hidden('Exact Sandbox endpoint signing secret: ')
        server,end=build_listener(ROOT,ip,buyer,secret)
        with server:
            print('Private Sandbox receiver ready.',flush=True)
            # Monotonic limit keeps the socket bounded even if wall-time rolls back.
            stop=time.monotonic()+min(300,max(0,end-time.time()))
            while time.time()<end and time.monotonic()<stop:
                server.handle_request()
        print('Private Sandbox receiver closed.',flush=True)
        return 0
    except Exception:
        print('Private Sandbox receiver denied or unavailable.',file=sys.stderr,flush=True)
        return 3

if __name__=='__main__':
    sys.exit(main())
