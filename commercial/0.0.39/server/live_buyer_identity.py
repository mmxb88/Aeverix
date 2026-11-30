"""Bind verified first-party sign-in to an independently confirmed Live customer.

Trusted callers verify OIDC and local session lifetime before constructing a
VerifiedSubject. This module is not a token verifier, HTTP endpoint, or Stripe
transport. Never construct a VerifiedSubject from client JSON, email or headers.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

from .beta import Denied
from .checkout_binding import AuthenticatedBuyer
from .live_webhooks import LiveInbox, valid

APP_ID=0x41455649
LIMIT=10000
MARKER='aevrix_principal'

@dataclass(frozen=True)
class VerifiedSubject:
    issuer: str
    audience: str
    subject: str
    verified_pilot_email: str | None = field(default=None, repr=False)

def _issuer(value):
    if not valid(value,r'https://[A-Za-z0-9.-]+(?::[1-9][0-9]{0,4})?(?:/[A-Za-z0-9._~/-]*)?'):
        raise ValueError('exact TLS identity issuer required')
    u=urlsplit(value)
    if not u.hostname or u.port is not None and not 1<=u.port<=65535:
        raise ValueError('invalid issuer')
    return value

class LiveBuyerDirectory:
    """Durable one-to-one mapping; only trusted server components have write access."""
    def __init__(self,path,*,issuer,audience,key):
        self.path=Path(path).absolute()
        self.issuer=_issuer(issuer)
        if not valid(audience,r'[A-Za-z0-9._-]{3,255}') or type(key) is not bytes or len(key)!=32 or key==b'\x00'*32:
            raise ValueError('fixed configured identity and strong key required')
        self.audience,self.key=audience,key
        self.policy=(self.issuer,audience,self._digest(b'aevrix.live.identity.key.v1',audience.encode()))
        with self._tx(): pass

    def _digest(self,domain,data):
        return hmac.new(self.key,domain+b'\0'+data,hashlib.sha256).hexdigest()

    def principal(self,identity):
        if (type(identity) is not VerifiedSubject or identity.issuer!=self.issuer
                or identity.audience!=self.audience
                or not valid(identity.subject,r'[\x21-\x7e]{1,255}')):
            raise Denied()
        encoded=json.dumps([identity.issuer,identity.subject],separators=(',',':')).encode('ascii')
        return self._digest(b'aevrix.live.identity.subject.v1',encoded)

    @classmethod
    def create(cls,path,*,issuer,audience,key):
        path=Path(path).absolute()
        LiveInbox._private(path.parent,True)
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        try:
            policy=(_issuer(issuer),audience,hmac.new(key,b'aevrix.live.identity.key.v1\0'+audience.encode(),hashlib.sha256).hexdigest())
            with closing(sqlite3.connect(path)) as db,db:
                db.execute('PRAGMA synchronous=EXTRA')
                db.execute('BEGIN IMMEDIATE')
                db.execute(f'PRAGMA application_id={APP_ID}')
                db.execute('PRAGMA user_version=1')
                db.execute('CREATE TABLE policy(issuer TEXT NOT NULL,audience TEXT NOT NULL,key_probe TEXT NOT NULL)')
                db.execute('INSERT INTO policy VALUES(?,?,?)',policy)
                db.execute('CREATE TABLE buyers(principal TEXT PRIMARY KEY NOT NULL,'
                           'customer TEXT UNIQUE NOT NULL,enabled INTEGER NOT NULL CHECK(enabled IN (0,1)))')
            return cls(path,issuer=issuer,audience=audience,key=key)
        except BaseException:
            path.unlink(missing_ok=True)
            raise

    @contextmanager
    def _tx(self,write=False):
        LiveInbox._private(self.path.parent,True)
        LiveInbox._private(self.path)
        with closing(sqlite3.connect(self.path.as_uri()+('?mode=rw' if write else '?mode=ro'),uri=True,timeout=2)) as db,db:
            if (db.execute('PRAGMA journal_mode').fetchone()[0]!='delete'
                    or db.execute('PRAGMA application_id').fetchone()[0]!=APP_ID
                    or db.execute('PRAGMA user_version').fetchone()[0]!=1
                    or db.execute('SELECT issuer,audience,key_probe FROM policy').fetchall()!=[self.policy]):
                raise ValueError('wrong private Live buyer directory')
            if write:
                db.execute('PRAGMA synchronous=EXTRA')
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db

    def enrol(self,identity,customer,*,read_customer):
        """Trusted operator/onboarding only; enforce an exact live provider binding."""
        principal=self.principal(identity)
        if not valid(customer,r'cus_[A-Za-z0-9]{1,120}') or not callable(read_customer):
            raise Denied()
        proof=read_customer(customer)
        if (type(proof) is not dict or proof.get('id')!=customer or proof.get('object')!='customer'
                or proof.get('livemode') is not True or proof.get('deleted',False) is not False
                or type(proof.get('metadata')) is not dict
                or proof['metadata'].get(MARKER)!=principal):
            raise Denied()
        with self._tx(write=True) as db:
            p=db.execute('SELECT customer,enabled FROM buyers WHERE principal=?',(principal,)).fetchone()
            alt=db.execute('SELECT principal FROM buyers WHERE customer=?',(customer,)).fetchone()
            if p is not None:
                if p!=(customer,1): raise Denied()
            elif alt is not None or db.execute('SELECT count(*) FROM buyers').fetchone()[0]>=LIMIT:
                raise Denied()
            else:
                db.execute('INSERT INTO buyers VALUES(?,?,1)',(principal,customer))
        return AuthenticatedBuyer(principal,customer)

    def resolve(self, identity):
        principal=self.principal(identity)
        with self._tx() as db:
            row=db.execute('SELECT customer,enabled FROM buyers WHERE principal=?',(principal,)).fetchone()
        if row is None or row[1]!=1 or not valid(row[0],r'cus_[A-Za-z0-9]{1,120}'):
            raise Denied()
        return AuthenticatedBuyer(principal,row[0])

    def disable(self,identity):
        principal=self.principal(identity)
        with self._tx(write=True) as db:
            return db.execute('UPDATE buyers SET enabled=0 WHERE principal=? AND enabled=1',(principal,)).rowcount==1

    def recheck_buyer(self, buyer):
        """Revalidate the exact principal/customer pair from a server session."""
        if (type(buyer) is not AuthenticatedBuyer
                or not valid(buyer.principal,r'[0-9a-f]{64}')
                or not valid(buyer.customer,r'cus_[A-Za-z0-9]{1,120}')):
            return False
        with self._tx() as db:
            row=db.execute('SELECT customer,enabled FROM buyers WHERE principal=?',
                           (buyer.principal,)).fetchone()
        return row==(buyer.customer,1)
