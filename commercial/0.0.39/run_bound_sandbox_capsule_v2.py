"""Run a fixed reviewed Sandbox command from a verified source capsule in isolation."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import sys
import tempfile
import zlib

PIN='3490b174595554397b9a995e01d70ea6bc2d2f0b26a8bbd1ac2bb631d417341b'
OPERATIONS={'state':'server.sandbox_state_bootstrap','acceptance':'server.sandbox_acceptance',
            'receiver':'server.sandbox_receiver'}
def run(argv):
    if not argv or argv[0] not in OPERATIONS:
        raise ValueError('fixed Sandbox operation required')
    with Path(__file__).with_name('bound-sandbox-capsule-v2.txt').open('rb') as src:
        encoded=src.read(64001)
    if len(encoded)>64000 or hashlib.sha256(encoded).hexdigest()!=PIN:
        raise ValueError('capsule does not match pin')
    d=zlib.decompressobj()
    raw=d.decompress(base64.b64decode(encoded.strip(),validate=True),200001)
    if not d.eof or d.unused_data or d.unconsumed_tail or len(raw)>200000:
        raise ValueError('invalid source capsule')
    data=json.loads(raw)
    if type(data) is not dict or len(data)!=26:
        raise ValueError('invalid module manifest')
    sys.dont_write_bytecode=True
    with tempfile.TemporaryDirectory(prefix='aevrix-bound-src-') as name:
        root=Path(name)
        (root/'server').mkdir(mode=0o700)
        for path,(digest,source) in data.items():
            if not re.fullmatch(r'(?:server/)?[a-z][a-z0-9_]+\.py',path) or hashlib.sha256(source.encode()).hexdigest()!=digest:
                raise ValueError('invalid module name or checksum')
            (root/path).write_text(source,encoding='utf-8')
        sys.path.insert(0,str(root))
        sys.argv=[OPERATIONS[argv[0]],*argv[1:]]
        try:
            runpy.run_module(OPERATIONS[argv[0]],run_name='__main__')
        finally:
            sys.path.pop(0)

if __name__=='__main__':
    os.umask(0o077)
    run(sys.argv[1:])
