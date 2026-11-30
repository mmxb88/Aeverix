"""Operator-only Stripe HTTPS authorization smoke; no payments or records."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from .live_render_runtime import SERVICE
from .live_transport import _NoRedirect
from .stripe_checkout import API, API_VERSION

PATHS = ('/v1/checkout/sessions', '/v1/subscriptions', '/v1/invoices',
         '/v1/invoice_payments', '/v1/payment_intents', '/v1/charges')
QUERY = urllib.parse.urlencode({'created[gte]': 1, 'created[lte]': 1, 'limit': 1})
KEY = 'AEVRIX_LIVE_STRIPE_READ_KEY'
BODY_MAX = 4096


def run(env, *, _opener=None):
    key=env.get(KEY,'')
    if (env.get('RENDER')!='true' or env.get('RENDER_SERVICE_TYPE')!='pserv'
            or env.get('RENDER_SERVICE_ID')!=SERVICE
            or env.get('AEVRIX_PRIVATE_MODE')!='live-read-probe'
            or not re.fullmatch(r'rk_live_[A-Za-z0-9_]{24,}$',key)
            or any(value for name,value in env.items() if name.startswith(
                ('AEVRIX_SANDBOX_', 'STRIPE_', 'GOOGLE_')))
            or any(value for name,value in env.items()
                   if name.startswith('AEVRIX_LIVE_') and name != KEY)):
        raise ValueError('refused outside dedicated Live read probe')
    opener=_opener if _opener is not None else urllib.request.build_opener(
        urllib.request.ProxyHandler({}),_NoRedirect())
    end=time.monotonic()+18
    statuses={}
    for path in PATHS:
        remaining=end-time.monotonic()
        if remaining<=0:
            statuses[path]='timeout'
            continue
        req=urllib.request.Request(f'{API}{path}?{QUERY}',method='GET',headers={
            'Authorization':'Bearer '+key,'Stripe-Version':API_VERSION,'Accept':'application/json'})
        try:
            with opener.open(req,timeout=min(3,remaining)) as response:
                if response.status != 200:
                    statuses[path]='unexpected_http'
                    continue
                raw=response.read(BODY_MAX+1)
            if len(raw)>BODY_MAX or time.monotonic()>end:
                statuses[path]='bounded_response_refused'
                continue
            parsed=json.loads(raw)
            if (type(parsed) is not dict or parsed.get('object')!='list'
                    or parsed.get('url')!=path or type(parsed.get('data')) is not list
                    or parsed['data'] or parsed.get('has_more') is not False):
                statuses[path]='nonempty_or_unexpected_response'
                continue
            statuses[path]=200
        except urllib.error.HTTPError as exc:
            statuses[path]=exc.code
            exc.close()
        except (ValueError, TypeError, OSError, RuntimeError):
            statuses[path]='request_refused'
    return {'all_six_read_routes_authorized': all(x==200 for x in statuses.values()),
            'record_bodies_exported':0,'stripe_writes':0,'routes':statuses}


def main():
    try:
        result=run(os.environ)
    except (ValueError, TypeError, OSError, RuntimeError):
        print('Live read probe refused without making a request.')
        return 3
    print(json.dumps(result,sort_keys=True))
    return 0 if result['all_six_read_routes_authorized'] else 3


if __name__=='__main__':
    raise SystemExit(main())
