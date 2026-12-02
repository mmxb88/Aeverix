"""Bounded browser delivery response crossing the authenticated private TLS hop."""
from hashlib import sha256
from http import HTTPStatus
import json
from .live_artifact_pin import CANDIDATE_SHA256
from .live_webhooks import unique, valid

LICENSE = "/v1/live/license"
DOWNLOAD = "/v1/live/download"
PATHS = {LICENSE: "POST", DOWNLOAD: "GET"}
LICENSE_HEADER = "X-Aevrix-License"
ARCHIVE_HEADER = "X-Archive-SHA256"
ARCHIVE_DISPOSITION = 'attachment; filename="aevrix-professional-live.zip"'
ERRORS = frozenset({400,401,403,404,405,429,503})
LIMITS = {LICENSE: 4096, DOWNLOAD: 131072}


def _headers(path, status, length):
    kind = ("application/json" if path == LICENSE else "application/zip") if status == 200 else "text/plain"
    result = [("Content-Type",kind),("Content-Length",str(length)),("Cache-Control","no-store"),
              ("Referrer-Policy","no-referrer"),("X-Content-Type-Options","nosniff")]
    if status == 200 and path == DOWNLOAD:
        result.extend(((ARCHIVE_HEADER,CANDIDATE_SHA256),("Content-Disposition",ARCHIVE_DISPOSITION)))
    return tuple(result)


def validate(path, status, fields, read, *, managed=False):
    if path not in PATHS or status not in ERRORS|{200}:
        raise ValueError("delivery status refused")
    rows=tuple(fields)
    if len(rows)>16 or sum(len(k)+len(v) for k,v in rows)>4096:
        raise ValueError("delivery headers too large")
    headers={}
    for name,value in rows:
        key=name.lower()
        if key in headers or not valid(value,r"[\x20-\x7e]{0,512}"):
            raise ValueError("invalid delivery header")
        headers[key]=value
    if set(headers).intersection({"transfer-encoding","content-encoding","set-cookie","location"}):
        raise ValueError("invalid delivery framing")
    length=headers.get("content-length")
    if not valid(length,r"0|[1-9][0-9]{0,5}") or headers.get("cache-control")!="no-store":
        raise ValueError("delivery header refused")
    n=int(length)
    expected=_headers(path,status,n)
    if not all(headers.get(k.lower())==v for k,v in expected):
        raise ValueError("delivery metadata mismatch")
    if status!=200:
        if n!=0 or read(1):
            raise ValueError("unexpected error body")
        return expected,b""
    if not 0<n<=LIMITS[path]:
        raise ValueError("delivery payload out of bounds")
    body=read(n+1)
    if len(body)!=n:
        raise ValueError("truncated delivery")
    if path==LICENSE:
        data=json.loads(body,object_pairs_hook=unique)
        expected_keys = {"license", "trust"} if managed else {"license"}
        if (type(data) is not dict or set(data)!=expected_keys or
            not valid(data["license"],r"[A-Za-z0-9_-]{1,1900}\.[A-Za-z0-9_-]{1,100}")):
            raise ValueError("invalid license payload")
        if managed:
            trust=data["trust"]
            if (type(trust) is not dict
                    or set(trust)!={"public_key_hex","customer_id","subscription_id","price_id","live_mode"}
                    or trust["live_mode"] is not True
                    or not valid(trust["public_key_hex"],r"[0-9a-f]{64}")
                    or not valid(trust["customer_id"],r"cus_[A-Za-z0-9]{1,120}")
                    or not valid(trust["subscription_id"],r"sub_[A-Za-z0-9]{1,120}")
                    or not valid(trust["price_id"],r"price_[A-Za-z0-9]{1,120}")):
                raise ValueError("invalid Managed trust payload")
    elif sha256(body).hexdigest()!=CANDIDATE_SHA256:
        raise ValueError("invalid archive hash")
    return expected,body


def reply(start,status,fields,body):
    start(f"{status} {HTTPStatus(status).phrase}",list(fields))
    return [body]
