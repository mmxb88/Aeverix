"""Isolated read-only Live diagnostic; never imported by the Sandbox gateway."""
import json
import re
import urllib.parse
import urllib.request


class LiveUnavailable(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise LiveUnavailable('Live Stripe redirect refused')


class StripeLiveGET:
    """Explicit restricted Live credential, fixed HTTPS origin, five GET routes."""

    def __init__(self, key, version):
        if type(key) is not str or not re.fullmatch(r'rk_live_[A-Za-z0-9_]+', key):
            raise ValueError('restricted Live credential required')
        if type(version) is not str or not re.fullmatch(r'20[0-9]{2}-[0-9]{2}-[0-9]{2}\.[a-z]+', version):
            raise ValueError('explicit API version required')
        self._key = key
        self.version = version
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def __call__(self, path, query, timeout):
        if type(path) is not str or type(query) is not dict:
            raise LiveUnavailable('Live Stripe route refused')
        if path == '/v1/invoice_payments':
            valid = (set(query) == {'invoice', 'limit'} and type(query['invoice']) is str
                     and re.fullmatch(r'in_[A-Za-z0-9]+', query['invoice'])
                     and type(query['limit']) is int and query['limit'] == 2)
        else:
            valid = not query and re.fullmatch(r'/v1/(?:subscriptions/sub_[A-Za-z0-9]+|invoices/in_[A-Za-z0-9]+|payment_intents/pi_[A-Za-z0-9]+|charges/ch_[A-Za-z0-9]+)', path)
        if not valid or type(timeout) not in (int, float) or not 0 < timeout <= 2:
            raise LiveUnavailable('Live Stripe route refused')
        url = 'https://api.stripe.com' + path
        if query:
            url += '?' + urllib.parse.urlencode(query)
        request = urllib.request.Request(url, headers={
            'Authorization': 'Bearer ' + self._key, 'Stripe-Version': self.version,
            'Accept': 'application/json'}, method='GET')
        try:
            with self._opener.open(request, timeout=timeout) as response:
                if response.status != 200:
                    raise LiveUnavailable()
                raw = response.read(1024 * 1024 + 1)
                if len(raw) > 1024 * 1024:
                    raise LiveUnavailable()
                result = json.loads(raw)
                if type(result) is not dict:
                    raise LiveUnavailable()
                return result
        except Exception:
            raise LiveUnavailable('Live Stripe lookup failed') from None


def review_live(*, key, version, price, product, customer, subscription):
    """Operator-only diagnostic; return status, never Evidence or a licence."""
    from .stripe_lookup import StripeLookup
    transport = StripeLiveGET(key, version)
    policy = StripeLookup(transport, price, product)
    policy._evaluate(customer, subscription, live_mode=True)
    return 'live_https_review_passed'
