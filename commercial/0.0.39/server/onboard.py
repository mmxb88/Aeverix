"""Operator-approved Sandbox onboarding; no payment creation or ownership inference."""
import argparse
import hmac
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile

from license_guard import unique, validate_trust
from remote_client import origin
from .audit_ops import read_private
from .beta import Denied
from .delivery import Claims, MAX_AGE, _id, _now
from .fulfillment import _identity, _validate_plan
from .gateway import Gateway
from .invitations import Invitations, digest


def _encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'))+'\n').encode('ascii')


def _sync_dir(path):
    if os.name == 'posix':
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _publish(path, raw):
    """Publish complete private bytes without replacement; exact retry is allowed."""
    path = Path(path).absolute()
    Invitations._check_parent(path)
    fd, tmp = tempfile.mkstemp(prefix='.onboard-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, path)
        except FileExistsError:
            if not hmac.compare_digest(read_private(path, 8192), raw):
                raise Denied() from None
        _sync_dir(path.parent)
    finally:
        os.unlink(tmp)


def _connection(gateway, plan):
    if (not isinstance(gateway, Gateway) or gateway.beta.registry.audit is None
            or gateway.beta.registry.checkpoint is None):
        raise Denied()
    return {'origin': origin('https://'+gateway.host),
            'trust': gateway.beta.trust(plan['customer'], plan['subscription'])}


def prepare(gateway, claims, path, session, customer, subscription, ttl=MAX_AGE):
    """Create an operator-only durable bundle after independent ownership approval."""
    if not isinstance(claims, Claims) or type(ttl) is not int or not 1 <= ttl <= MAX_AGE:
        raise Denied()
    _identity(session, customer, subscription)
    plan = dict(session=session, customer=customer, subscription=subscription,
                token=secrets.token_urlsafe(32))
    now = _now(claims.clock)
    secret = secrets.token_urlsafe(32)
    bundle = dict(grant=dict(plan=plan, secret_hash=digest(secret), created=now, expires=now+ttl),
                  capability=_id(plan)+'.'+secret, connection=_connection(gateway, plan))
    # Never generate a replacement bundle for the same path on retry.
    _publish(path, _encode(bundle))


def publish(gateway, claims, bundle_path, config_path, capability_path):
    """Publish a grant and separate client files, safely retrying the same bundle."""
    if not isinstance(claims, Claims):
        raise Denied()
    bundle = json.loads(read_private(bundle_path, 8192), object_pairs_hook=unique)
    if not isinstance(bundle, dict) or set(bundle) != {'grant','capability','connection'}:
        raise Denied()
    grant = bundle['grant']
    if not isinstance(grant, dict) or set(grant) != {'plan','secret_hash','created','expires'}:
        raise Denied()
    plan = _validate_plan(grant['plan'])
    cap = bundle['capability']
    if not isinstance(cap, str) or cap.count('.') != 1:
        raise Denied()
    identifier, secret = cap.split('.')
    if identifier != _id(plan) or grant['secret_hash'] != digest(secret):
        raise Denied()
    now = _now(claims.clock)
    created, expires = grant['created'], grant['expires']
    if type(created) is not int or type(expires) is not int or not 0 < created <= now < expires <= created+MAX_AGE:
        raise Denied()
    connection = _connection(gateway, plan)
    if bundle['connection'] != connection:
        raise Denied()
    validate_trust(connection['trust'])
    targets = [Path(p).absolute() for p in (bundle_path, claims.directory/identifier, config_path, capability_path)]
    # Do not let a file double as a grant or a customer output, including hardlinks.
    for i, p in enumerate(targets):
        for q in targets[:i]:
            if p.resolve() == q.resolve() or (p.exists() and q.exists() and p.samefile(q)):
                raise Denied()
    _publish(targets[1], _encode(grant))
    _publish(targets[2], _encode(connection))
    _publish(targets[3], (cap+'\n').encode('ascii'))


def main(argv=None):
    from .hosted import build
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True)
    p.add_argument('--grant-dir', required=True)
    p.add_argument('--bundle', required=True)
    sub = p.add_subparsers(dest='command', required=True)
    a = sub.add_parser('prepare')
    for name in ('session','customer','subscription'):
        a.add_argument('--'+name, required=True)
    a.add_argument('--ttl', type=int, default=MAX_AGE)
    a.add_argument('--ownership-verified', action='store_true', required=True)
    b = sub.add_parser('publish')
    b.add_argument('--client-config', required=True)
    b.add_argument('--capability-file', required=True)
    args = p.parse_args(argv)
    try:
        gateway = build(args.config)
        claims = Claims(args.grant_dir)
        if args.command == 'prepare':
            prepare(gateway, claims, args.bundle, args.session, args.customer, args.subscription, args.ttl)
        else:
            publish(gateway, claims, args.bundle, args.client_config, args.capability_file)
    except Exception:
        print('Sandbox onboarding denied or unavailable; reconcile the existing private bundle.', file=sys.stderr)
        return 3
    print('Private Sandbox onboarding operation completed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
