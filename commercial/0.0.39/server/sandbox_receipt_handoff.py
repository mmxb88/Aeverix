"""Private push-only Sandbox receipt relay; no listener, provider or Live setup."""
import argparse
import hmac
import json
import re
import ssl
import sys
import urllib.request
from urllib.parse import urlsplit

from license_guard import unique
from remote_client import NoRedirect, origin, private_path
from .audit_ops import read_private
from .beta import Denied
from .gateway import Gateway
from .invitations import digest
from .live_webhooks import valid
from .sandbox_acceptance import PilotAcceptance, prompt_hidden
from .webhooks import MAX_BODY, Rejected

ROUTE='/v1/private/sandbox-receipt'
TTL=300


class PrivateReceiptPush:
    """Opt-in scoped WSGI sink, placed behind independently verified direct TLS.

    No read route, raw durable payload or log; only the existing minimal Inbox.
    Existing trusted HTTPS ingress must reject ambiguous target/framing/headers.
    """

    def __init__(self, pilot, *, external_origin, permit_path, webhook_secret, allow=False):
        if allow is not True or type(pilot) is not PilotAcceptance:
            raise Denied()
        permit=json.loads(read_private(permit_path,4096),object_pairs_hook=unique)
        if (type(permit) is not dict or set(permit)!={'session','token_sha256','created','expires'}
                or permit['session']!=pilot._bound()[4]
                or not valid(permit['token_sha256'],r'[0-9a-f]{64}')
                or any(type(permit[k]) is not int for k in ('created','expires'))
                or not 0<permit['created']<permit['expires']<=permit['created']+TTL
                or not valid(webhook_secret,r'whsec_[A-Za-z0-9_]{16,200}')):
            raise Denied()
        self.pilot,self.permit,self._webhook_secret=pilot,permit,webhook_secret
        self.host=urlsplit(origin(external_origin)).netloc.lower()

    def __call__(self, env, start):
        def reply(code):
            return Gateway.reply(start,code)
        if env.get('PATH_INFO')!=ROUTE:
            return reply(404)
        if env.get('wsgi.url_scheme')!='https' or env.get('HTTP_HOST','').lower()!=self.host:
            return reply(400)
        if env.get('REQUEST_METHOD')!='POST':
            return reply(405)
        n=env.get('CONTENT_LENGTH','')
        if (env.get('SCRIPT_NAME') or env.get('QUERY_STRING')
                or not valid(n,r'[1-9][0-9]{0,5}') or int(n)>MAX_BODY
                or env.get('CONTENT_TYPE')!='application/json'
                or any(k in env for k in ('HTTP_ORIGIN','HTTP_COOKIE','HTTP_CONTENT_LENGTH',
                                           'HTTP_TRANSFER_ENCODING','HTTP_CONTENT_ENCODING','HTTP_RANGE'))):
            return reply(400)
        try:
            now=int(self.pilot.clock())
            header=env.get('HTTP_AUTHORIZATION')
            if (not self.permit['created']<=now<self.permit['expires']
                    or not valid(header,r'Bearer [A-Za-z0-9_-]{43}')
                    or not hmac.compare_digest(digest(header[7:]),self.permit['token_sha256'])):
                return reply(401)
            if self.pilot._bound()[4]!=self.permit['session']:
                raise Denied()
            sig=env.get('HTTP_STRIPE_SIGNATURE')
            if not valid(sig,r'[A-Za-z0-9=,]{1,2048}'):
                return reply(400)
            raw=env['wsgi.input'].read(int(n))
            if type(raw) is not bytes or len(raw)!=int(n):
                return reply(400)
            # Recheck grant expiry after reading; acknowledge only after Inbox commit.
            if int(self.pilot.clock())>=self.permit['expires']:
                return reply(401)
            receipt=self.pilot.receipt(raw,sig,self._webhook_secret)
            return reply(204 if receipt in ('queued','duplicate') else 503)
        except (Denied,Rejected,ValueError,TypeError):
            return reply(403)
        except Exception:
            return reply(503)


def relay_files(*, receiver_origin, cafile, body_path, signature_path, credential, allow=False):
    """Send unmodified body and original signature over verified bounded HTTPS."""
    if allow is not True:
        raise Denied()
    raw=read_private(body_path,MAX_BODY)
    signature=read_private(signature_path,2048).decode('ascii').rstrip('\r\n')
    relay_bytes(receiver_origin=receiver_origin,cafile=cafile,raw=raw,
                signature=signature,credential=credential,allow=True)


def relay_bytes(*, receiver_origin, cafile, raw, signature, credential, allow=False):
    """Pass exact request bytes without writing a source-side copy."""
    if (allow is not True or type(raw) is not bytes or not 0<len(raw)<=MAX_BODY
            or not valid(signature,r'[A-Za-z0-9=,]{1,2048}')):
        raise Denied()
    digest(credential)
    receiver=origin(receiver_origin)+ROUTE
    ca=private_path(cafile)
    context=ssl.create_default_context(cafile=str(ca))
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
                                      urllib.request.HTTPSHandler(context=context))
    req=urllib.request.Request(receiver,data=raw,headers={
        'Authorization':'Bearer '+credential,'Content-Type':'application/json',
        'Stripe-Signature':signature,'Accept-Encoding':'identity'},method='POST')
    with opener.open(req,timeout=5) as resp:
        if (resp.status!=204 or resp.geturl()!=receiver
                or resp.headers.get_all('Cache-Control')!=['no-store'] or resp.read(1)):
            raise Denied()


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--receiver-origin',required=True)
    p.add_argument('--ca-file',required=True)
    p.add_argument('--body',required=True)
    p.add_argument('--signature-file',required=True)
    p.add_argument('--allow-private-sandbox-push',action='store_true')
    a=p.parse_args(argv)
    try:
        if not a.allow_private_sandbox_push:
            raise Denied()
        relay_files(receiver_origin=a.receiver_origin,cafile=a.ca_file,body_path=a.body,
                    signature_path=a.signature_file,credential=prompt_hidden('Scoped Sandbox relay credential: '),
                    allow=True)
        print('Private Sandbox receipt acknowledged.')
        return 0
    except Exception:
        print('Private Sandbox receipt relay denied or unavailable.',file=sys.stderr)
        return 3


if __name__=='__main__':sys.exit(main())
