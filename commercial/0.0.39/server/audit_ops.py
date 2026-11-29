"""Private operator files for an audited registry. No Stripe or network access."""
import argparse
import json
import os
import re
import secrets
import stat
import sys
from pathlib import Path

from .audit import Audit, MAX_EVENTS, REVOCATION_RESERVE
from .invitations import Invitations


def read_private(path, maximum):
    path = Path(path).absolute()
    Invitations._check_parent(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError('regular private file required')
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or (st.st_dev, st.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError('file changed')
        if os.name == 'posix' and (st.st_uid != os.getuid() or st.st_mode & 0o077):
            raise ValueError('private file required')
        data = f.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError('file too large')
    return data


def write_new(path, data):
    path = Path(path).absolute()
    Invitations._check_parent(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def load_audit(path):
    return Audit(read_private(path, 32))


def read_checkpoint(path):
    raw = read_private(path, 256)
    # Fixed grammar rejects duplicate fields and noncanonical encodings.
    match = re.fullmatch(rb'aevrix.audit.checkpoint.v1 ([0-9]{1,5}) ([0-9a-f]{64})\n', raw)
    if not match or int(match[1]) > MAX_EVENTS or str(int(match[1])).encode() != match[1]:
        raise ValueError('invalid checkpoint')
    return int(match[1]), match[2].decode('ascii')


def open_registry(path, key=None, checkpoint=None):
    if checkpoint is not None and key is None:
        raise ValueError('checkpoint requires audit key')
    return Invitations(path, audit=load_audit(key) if key else None,
                       checkpoint=read_checkpoint(checkpoint) if checkpoint else None)


def add_registry_flags(parser):
    parser.add_argument('--audit-key')
    parser.add_argument('--audit-checkpoint')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    k = sub.add_parser('generate-key')
    k.add_argument('--output', required=True)
    for name in ('enable', 'verify', 'checkpoint'):
        cmd = sub.add_parser(name)
        cmd.add_argument('--db', required=True)
        cmd.add_argument('--key', required=True)
        if name != 'enable':
            cmd.add_argument('--previous')
        if name == 'checkpoint':
            cmd.add_argument('--output', required=True)
    args = p.parse_args(argv)
    try:
        if args.command == 'generate-key':
            write_new(args.output, secrets.token_bytes(32))
        elif args.command == 'enable':
            Invitations.enable_audit(args.db, load_audit(args.key))
        else:
            store = open_registry(args.db, args.key, args.previous)
            seq, mac = store.audit_checkpoint()
            if args.command == 'checkpoint':
                write_new(args.output, f'aevrix.audit.checkpoint.v1 {seq} {mac}\n'.encode('ascii'))
            else:
                print(json.dumps({'status': 'ok', 'records': seq,
                                  'ordinary_remaining': max(0, MAX_EVENTS - REVOCATION_RESERVE - seq),
                                  'total_remaining': MAX_EVENTS - seq}))
        return 0
    except Exception:
        print('Audit operation denied or unavailable.', file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main())
