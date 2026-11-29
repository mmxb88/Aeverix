"""Operator-approved, retryable Sandbox Checkout invitation issuance; no listener."""
import hmac
import json
import re
import secrets
from contextlib import closing

from license_guard import ref, unique
from .audit_ops import read_private, write_new
from .beta import Denied
from .checkout import fulfill
from .invitations import Invitations, MAX_BINDINGS, digest
from .webhooks import Inbox

FIELDS = {'session', 'customer', 'subscription', 'token'}
TTL = 86400


def _identity(session, customer, subscription):
    if (not isinstance(session, str) or not re.fullmatch(r'cs_test_[A-Za-z0-9]{1,120}', session)
            or not ref(customer, 'cus_') or not ref(subscription, 'sub_')):
        raise Denied()


def prepare(path, session, customer, subscription):
    """Trusted operator independently checks ownership before making a private plan."""
    _identity(session, customer, subscription)
    plan = dict(session=session, customer=customer, subscription=subscription,
                token=secrets.token_urlsafe(32))
    write_new(path, (json.dumps(plan, sort_keys=True, separators=(',', ':'))+'\n').encode('ascii'))


class _RetryableIssue:
    def __init__(self, store, plan, guard=None):
        self.store, self.plan, self.clock = store, plan, store.clock
        self.guard = guard

    def issue(self, customer, subscription, ttl):
        if (customer, subscription, ttl) != (self.plan['customer'], self.plan['subscription'], TTL):
            raise Denied()
        key = digest(self.plan['token'])
        with self.store._write() as db:
            if self.guard is not None:
                self.guard()
            now, expires = self.store._expiry(ttl)
            rows = db.execute('SELECT customer, subscription, digest, created, expires, revoked '
                              'FROM invitations WHERE customer=? OR subscription=? OR digest=?',
                              (customer, subscription, key)).fetchall()
            if rows:
                if len(rows) == 1:
                    c, s, stored, created, end, revoked = rows[0]
                    if (c, s) == (customer, subscription) and hmac.compare_digest(stored, key) and revoked is None and created <= now < end:
                        return 'already_issued'
                raise Denied()
            if db.execute('SELECT count(*) FROM invitations').fetchone()[0] >= MAX_BINDINGS:
                raise Denied()
            db.execute('INSERT INTO invitations VALUES (?,?,?,?,?,NULL)',
                       (subscription, customer, key, now, expires))
            self.store._record(db, 'invite', subscription)
        return 'issued'


def process(inbox, store, plan_path, get, price, product):
    """Use only a trusted plan and trusted Stripe GET adapter. Returns status, not token.

    A retry rechecks payment before confirming an unchanged active invitation.
    No automatic renewal, rotation, ownership assertion, or customer delivery.
    """
    return _process_plan(inbox, store, _load_plan(plan_path), get, price, product)


def _load_plan(plan_path):
    plan = json.loads(read_private(plan_path, 2048), object_pairs_hook=unique)
    return _validate_plan(plan)


def _validate_plan(plan):
    if not isinstance(plan, dict) or set(plan) != FIELDS:
        raise Denied()
    _identity(plan['session'], plan['customer'], plan['subscription'])
    digest(plan['token'])
    return plan


def _process_plan(inbox, store, plan, get, price, product, *, guard=None):
    if (not isinstance(inbox, Inbox) or not isinstance(store, Invitations)
            or store.audit is None or store.checkpoint is None):
        raise Denied()
    _validate_plan(plan)
    # The inbox is only a trigger. It is not a payment or ownership authority.
    with closing(inbox._connect()) as db:
        if db.execute('PRAGMA user_version').fetchone()[0] != 1:
            raise Denied()
        if not db.execute('SELECT 1 FROM receipts WHERE kind=? AND object_id=?',
                          ('checkout.session.completed', plan['session'])).fetchone():
            raise Denied()
    store.audit_checkpoint()
    return fulfill(get, _RetryableIssue(store, plan, guard), plan['session'], plan['customer'],
                   plan['subscription'], price, product, TTL)
