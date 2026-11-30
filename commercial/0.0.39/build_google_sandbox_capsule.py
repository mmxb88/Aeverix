"""Build a deterministic source-only zipapp for the Google identity pilot."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

FILES = tuple(sorted("""
activate.py license_guard.py remote_client.py server/audit.py server/beta.py
server/checkout_binding.py server/gateway.py server/google_sandbox_login.py
server/google_sandbox_relay.py server/google_sandbox_render.py server/invitations.py
server/live_buyer_identity.py server/live_oidc.py server/live_oidc_exchange.py
server/live_oidc_flow.py server/live_oidc_http.py server/live_oidc_jwks.py
server/live_webhooks.py server/sandbox_render_edge.py server/stripe_lookup.py
server/webhooks.py
""".split()))
ENTRY = b"""import json
import sys
from server.google_sandbox_render import run_public, run_private
if sys.argv[1:] == ['--selftest']:
    print(json.dumps(dict(import_ok=True, outbound_calls=0, mode='sandbox-identity-only')))
elif sys.argv[1:] == ['--public']:
    run_public()
elif sys.argv[1:] == ['--private']:
    run_private()
else:
    raise SystemExit('Specify one exact Sandbox role.')
"""


def build(source, output):
    source = Path(source).resolve(strict=True)
    sources = {}
    for name in FILES:
        file = source/name
        if file.is_symlink() or not file.is_file() or source not in file.resolve().parents:
            raise ValueError('a fixed source was not a local regular file')
        with file.open('rb') as f:
            data = f.read(50001)
        if not 1 <= len(data) <= 50000:
            raise ValueError('source outside allowed size')
        compile(data,name,'exec')
        sources[name] = data
    sources.update({'server/__init__.py':b'', '__main__.py':ENTRY})
    output=Path(output)
    with output.open('xb') as target, ZipFile(target,'w') as archive:
        for name, data in sorted(sources.items()):
            entry=ZipInfo(name,date_time=(1980,1,1,0,0,0))
            entry.create_system=3
            entry.external_attr=0o100644<<16
            archive.writestr(entry,data,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(output) as z:
        if z.namelist()!=sorted(sources) or any(z.read(n)!=v for n,v in sources.items()):
            raise ValueError('capsule readback mismatch')
    return sha256(output.read_bytes()).hexdigest()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output')
    args=parser.parse_args()
    print(build(Path(__file__).parent,args.output))
