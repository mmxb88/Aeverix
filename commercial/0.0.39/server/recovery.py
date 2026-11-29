"""Private sandbox recovery inventory; deliberately cannot restore active invitations."""
import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from license_guard import ref, unique, read_bounded
from .invitations import Invitations, MAX_BINDINGS, MAX_TTL
from .audit_ops import add_registry_flags, open_registry

SCHEMA = 'aevrix.recovery.v1'
MAX_BYTES = 1024 * 1024
FIELDS = {'customer', 'subscription', 'created', 'expires', 'revoked'}


def validate(body):
    if not isinstance(body, dict) or set(body) != {'schema', 'observed_at', 'records'} or body['schema'] != SCHEMA:
        raise ValueError('invalid recovery inventory')
    now, rows = body['observed_at'], body['records']
    if type(now) is not int or not 0 < now <= 2**63-1-MAX_TTL or not isinstance(rows, list) or len(rows) > MAX_BINDINGS:
        raise ValueError('invalid recovery bounds')
    customers, subscriptions = set(), set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != FIELDS:
            raise ValueError('invalid recovery row')
        c,s,start,end,rev = (row[k] for k in ('customer','subscription','created','expires','revoked'))
        if not ref(c,'cus_') or not ref(s,'sub_') or c in customers or s in subscriptions:
            raise ValueError('invalid recovery identity')
        if type(start) is not int or type(end) is not int or not 0 < start <= now or not start < end <= start+MAX_TTL:
            raise ValueError('invalid recovery lifetime')
        if rev is not None and (type(rev) is not int or not start <= rev <= now):
            raise ValueError('invalid recovery revocation')
        customers.add(c); subscriptions.add(s)
    return body


def publish(temp, destination):
    # Same filesystem, no replacement even if the target is a symlink.
    with Path(temp).open('rb') as f:
        os.fsync(f.fileno())
    os.link(temp, destination)
    if os.name == 'posix':
        fd = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)


def snapshot(store, destination):
    destination = Path(destination).absolute()
    Invitations._check_parent(destination)
    with closing(store._connect()) as db:
        db.execute('BEGIN')
        store._audit_mode(db)
        rows = db.execute('SELECT customer, subscription, created, expires, revoked FROM invitations ORDER BY subscription LIMIT ?', (MAX_BINDINGS+1,)).fetchall()
        now = store._now()
    body = validate({'schema':SCHEMA,'observed_at':now,'records':[dict(zip(('customer','subscription','created','expires','revoked'),row)) for row in rows]})
    raw = (json.dumps(body, sort_keys=True, separators=(',',':'))+'\n').encode('ascii')
    if len(raw)>MAX_BYTES: raise ValueError('inventory too large')
    with tempfile.TemporaryDirectory(prefix='.recovery-',dir=destination.parent) as d:
        path = Path(d)/'inventory.json'
        fd = os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'wb') as f: f.write(raw)
        publish(path,destination)
    return {'records':len(rows),'sha256':hashlib.sha256(raw).hexdigest()}


def restore_denied(source, expected_sha256, destination, clock=None):
    source, destination = Path(source).absolute(), Path(destination).absolute()
    # Use same private-file checks as the database, without interpreting it as SQLite.
    probe = object.__new__(Invitations); probe.path = source; probe._check_file()
    Invitations._check_parent(destination)
    if not isinstance(expected_sha256,str) or re.fullmatch('[0-9a-f]{64}',expected_sha256) is None:
        raise ValueError('expected digest required')
    raw = read_bounded(source,MAX_BYTES)
    if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),expected_sha256):
        raise ValueError('inventory digest mismatch')
    body = validate(json.loads(raw, object_pairs_hook=unique))
    with tempfile.TemporaryDirectory(prefix='.recovery-',dir=destination.parent) as d:
        path = Path(d)/'registry.db'
        store = Invitations.create(path,clock)
        now = store._now()
        if now < body['observed_at']: raise ValueError('clock before inventory')
        with store._write() as db:
            for row in body['records']:
                # No original token digest is retained. Every recovered identity is
                # permanently revoked, including those active in the old snapshot.
                rev = row['revoked'] if row['revoked'] is not None else now
                db.execute('INSERT INTO invitations VALUES (?,?,?,?,?,?)', (row['subscription'],row['customer'],secrets.token_hex(32),row['created'],row['expires'],rev))
        publish(path,destination)
    return {'records':len(body['records']),'revoked':len(body['records'])}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    s=sub.add_parser('snapshot');s.add_argument('--db',required=True);s.add_argument('--output',required=True)
    add_registry_flags(s)
    r=sub.add_parser('restore-denied');r.add_argument('--inventory',required=True);r.add_argument('--sha256',required=True);r.add_argument('--output',required=True)
    a=p.parse_args(argv)
    try:
        result=snapshot(open_registry(a.db,a.audit_key,a.audit_checkpoint),a.output) if a.command=='snapshot' else restore_denied(a.inventory,a.sha256,a.output)
    except Exception:
        print('Recovery operation denied or unavailable.',file=sys.stderr);return 3
    print(json.dumps(result,sort_keys=True));return 0

if __name__=='__main__': sys.exit(main())
