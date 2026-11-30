"""Sandbox claim capability; trusted operator must first verify customer ownership."""
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import time

from license_guard import unique
from .audit_ops import read_private, write_new
from .beta import Denied
from .fulfillment import _load_plan, _process_plan, _validate_plan
from .invitations import Invitations, digest

MAX_AGE = 86400
FIELDS = {'plan', 'secret_hash', 'created', 'expires'}


def _id(plan):
    return hashlib.sha256(plan['session'].encode('ascii')).hexdigest()


def _now(clock):
    now = clock()
    if type(now) is not int or not 0 < now <= 2**63-1-MAX_AGE:
        raise ValueError('invalid clock')
    return now


class Claims:
    """Private grant directory; no network, automatic identity proof or delivery."""
    def __init__(self, directory, clock=None):
        self.directory = Path(directory).absolute()
        self.clock = clock or (lambda: int(time.time()))
        if self.directory.is_symlink() or not self.directory.is_dir():
            raise ValueError('private grant directory required')
        Invitations._check_parent(self.directory/'placeholder')

    def prepare(self, plan_path, ttl=MAX_AGE):
        """Call only after ownership approval; transfer returned secret privately."""
        if type(ttl) is not int or not 1 <= ttl <= MAX_AGE:
            raise ValueError('invalid claim lifetime')
        plan = _load_plan(plan_path)
        now = _now(self.clock)
        secret = secrets.token_urlsafe(32)
        grant = dict(plan=plan, secret_hash=digest(secret), created=now, expires=now+ttl)
        identifier = _id(plan)
        write_new(self.directory/identifier, (json.dumps(grant, sort_keys=True, separators=(',', ':'))+'\n').encode('ascii'))
        return identifier+'.'+secret

    def claim(self, capability, inbox, store, get, price, product):
        """Repeatable retrieval of same active invitation, with fresh payment proof."""
        if not isinstance(capability, str) or not re.fullmatch(r'[0-9a-f]{64}\.[A-Za-z0-9_-]{43}', capability):
            raise Denied()
        identifier, secret = capability.split('.')
        try:
            supplied = digest(secret)
            grant = json.loads(read_private(self.directory/identifier, 4096), object_pairs_hook=unique)
            if not isinstance(grant, dict) or set(grant) != FIELDS:
                raise Denied()
            plan = _validate_plan(grant['plan'])
            now = _now(self.clock)
            created, expires, stored = grant['created'], grant['expires'], grant['secret_hash']
            if (type(created) is not int or type(expires) is not int or not 0 < created <= now < expires <= created+MAX_AGE
                    or not isinstance(stored, str) or not re.fullmatch('[0-9a-f]{64}', stored)
                    or not hmac.compare_digest(stored, supplied) or not hmac.compare_digest(_id(plan), identifier)):
                raise Denied()
        except (FileNotFoundError, ValueError, TypeError, UnicodeError, RecursionError):
            raise Denied() from None
        def still_valid():
            if not created <= _now(self.clock) < expires:
                raise Denied()

        _process_plan(inbox, store, plan, get, price, product, guard=still_valid)
        still_valid()
        if store.auth(plan['token']) != (plan['customer'], plan['subscription']):
            raise Denied()
        return plan['token']
