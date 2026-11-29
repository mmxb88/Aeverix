"""Local sandbox administrator CLI; never print invitation tokens or secrets."""
import argparse
import os
import sys
from pathlib import Path
from .invitations import Invitations
from .audit_ops import add_registry_flags, open_registry


def save_invitation(path, operation):
    path = Path(path).absolute()
    Invitations._check_parent(path)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, 'w', encoding='ascii') as f:
            f.write(operation() + '\n')
            f.flush()
            os.fsync(f.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', required=True)
    add_registry_flags(p)
    commands = p.add_subparsers(dest='command', required=True)
    commands.add_parser('init')
    for name in ('invite', 'rotate'):
        sub = commands.add_parser(name)
        sub.add_argument('--subscription', required=True)
        if name == 'invite':
            sub.add_argument('--customer', required=True)
        sub.add_argument('--ttl', type=int, default=86400)
        sub.add_argument('--output', required=True)
    revoke = commands.add_parser('revoke')
    revoke.add_argument('--subscription', required=True)
    a = p.parse_args(argv)
    try:
        if a.command == 'init':
            if a.audit_key or a.audit_checkpoint:
                raise ValueError('initialize before enabling audit')
            Invitations.create(a.db)
        else:
            store = open_registry(a.db, a.audit_key, a.audit_checkpoint)
            if a.command == 'invite':
                save_invitation(a.output, lambda: store.issue(a.customer, a.subscription, a.ttl))
            elif a.command == 'rotate':
                save_invitation(a.output, lambda: store.rotate(a.subscription, a.ttl))
            else:
                store.revoke(a.subscription)
    except Exception:
        print('Invitation operation denied or unavailable.', file=sys.stderr)
        return 3
    print('Invitation registry operation completed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
