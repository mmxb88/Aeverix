"""Operator-approved Sandbox renewal, with a durable retry plan and audited rotation."""
import hashlib
import hmac
import json
from pathlib import Path
import secrets
from contextlib import closing

from license_guard import ref, unique
from .audit_ops import read_private
from .beta import Denied
from .invitations import Invitations, MAX_TTL, digest
from .onboard import _encode, _publish
from .stripe_lookup import StripeLookup
from .webhooks import Inbox

FIELDS = {'invoice', 'customer', 'subscription', 'previous', 'created', 'expires', 'token'}


def _path(directory, invoice):
    if not ref(invoice, 'in_'):
        raise Denied()
    directory = Path(directory).absolute()
    if directory.is_symlink() or not directory.is_dir():
        raise Denied()
    Invitations._check_parent(directory/'placeholder')
    return directory/hashlib.sha256(invoice.encode('ascii')).hexdigest()


def _registry(store):
    if not isinstance(store, Invitations) or store.audit is None or store.checkpoint is None:
        raise Denied()


def prepare(directory, store, customer, subscription, invoice):
    """Trusted operator verifies ownership first; one private plan per invoice/directory."""
    _registry(store)
    path = _path(directory, invoice)
    if not ref(customer, 'cus_') or not ref(subscription, 'sub_'):
        raise Denied()
    with store._write() as db:
        row = db.execute('SELECT digest, created, expires FROM invitations '
                         'WHERE customer=? AND subscription=? AND revoked IS NULL',
                         (customer, subscription)).fetchone()
        if row is None or row[1] > store._now():
            raise Denied()
    plan = dict(invoice=invoice, customer=customer, subscription=subscription,
                previous=row[0], created=row[1], expires=row[2], token=secrets.token_urlsafe(32))
    _publish(path, _encode(plan))
    return path


def process(directory, invoice, inbox, store, get, price, product):
    """Recheck paid entitlement, rotate once, or confirm the same current token.

    Returns status only; an operator must securely deliver the private plan token.
    No automatic ownership verification, scheduler, network listener or live mode.
    """
    _registry(store)
    if not isinstance(inbox, Inbox):
        raise Denied()
    plan = json.loads(read_private(_path(directory, invoice), 2048), object_pairs_hook=unique)
    if (not isinstance(plan, dict) or set(plan) != FIELDS or plan['invoice'] != invoice
            or not ref(plan['customer'], 'cus_') or not ref(plan['subscription'], 'sub_')
            or not isinstance(plan['previous'], str) or len(plan['previous']) != 64
            or any(ch not in '0123456789abcdef' for ch in plan['previous'])
            or type(plan['created']) is not int or type(plan['expires']) is not int
            or not 0 < plan['created'] < plan['expires'] <= plan['created'] + MAX_TTL):
        raise Denied()
    key = digest(plan['token'])
    if hmac.compare_digest(key, plan['previous']):
        raise Denied()
    with closing(inbox._connect()) as db:
        if db.execute('PRAGMA user_version').fetchone()[0] != 1 or not db.execute(
                'SELECT 1 FROM receipts WHERE kind=? AND object_id=?', ('invoice.paid', invoice)).fetchone():
            raise Denied()
    store.audit_checkpoint()
    c, s = plan['customer'], plan['subscription']
    evidence = StripeLookup(get, price, product, clock=store.clock)(c, s)
    if evidence.invoice_id != invoice:
        raise Denied()
    with store._write() as db:
        now = store._now()
        if not evidence.paid_from <= now < evidence.paid_through or not 0 <= now-evidence.observed_at <= 300:
            raise Denied()
        end = min(evidence.paid_through, now+MAX_TTL)
        row = db.execute('SELECT digest, created, expires, revoked FROM invitations '
                         'WHERE customer=? AND subscription=?', (c, s)).fetchone()
        if row is None or row[3] is not None:
            raise Denied()
        if hmac.compare_digest(row[0], key):
            if row[1] <= now < row[2] <= evidence.paid_through:
                return 'already_renewed'
            raise Denied()
        if row[:3] != (plan['previous'], plan['created'], plan['expires']) or row[1] > now:
            raise Denied()
        if db.execute('UPDATE invitations SET digest=?, created=?, expires=? WHERE customer=? '
                      'AND subscription=? AND digest=? AND created=? AND expires=? AND revoked IS NULL',
                      (key, now, end, c, s, *row[:3])).rowcount != 1:
            raise Denied()
        store._record(db, 'rotate', s)
    return 'renewed'
