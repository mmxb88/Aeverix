"""Fixed HTTPS OIDC code exchange for a preconfigured confidential client."""
import base64
import http.client
import json
import ssl
from urllib.parse import quote_plus, urlencode, urlsplit

from .beta import Denied
from .live_buyer_identity import _issuer
from .live_oidc import _pairs, _reject_constant
from .live_webhooks import valid

MAX_RESPONSE = 32768


class OidcCodeExchange:
    """Returns only the ID token. Its signature and claims still need verification."""

    def __init__(self, *, token_endpoint, client_id, client_secret, redirect_uri,
                 ca_file=None):
        endpoint = urlsplit(_issuer(token_endpoint))
        if not endpoint.path or endpoint.path == '/' or '..' in endpoint.path.split('/'):
            raise ValueError('exact HTTPS token endpoint required')
        if not valid(client_id, r'[A-Za-z0-9._-]{3,255}') or not valid(client_secret, r'[\x21-\x7e]{16,512}'):
            raise ValueError('confidential client configuration required')
        self._endpoint = endpoint
        self._client_id = client_id
        self._redirect_uri = _issuer(redirect_uri)
        basic = (quote_plus(client_id) + ':' + quote_plus(client_secret)).encode('ascii')
        self._auth = 'Basic ' + base64.b64encode(basic).decode('ascii')
        self._tls = ssl.create_default_context(cafile=ca_file)
        self._tls.minimum_version = ssl.TLSVersion.TLSv1_2

    def __call__(self, *, code, code_verifier, client_id, redirect_uri):
        if (client_id != self._client_id or redirect_uri != self._redirect_uri
                or not valid(code, r'[\x21-\x7e]{1,2048}')
                or not valid(code_verifier, r'[A-Za-z0-9_-]{43}')):
            raise Denied()
        form = urlencode(dict(grant_type='authorization_code', code=code,
                              code_verifier=code_verifier, redirect_uri=redirect_uri)).encode('ascii')
        endpoint = self._endpoint
        try:
            with _connection(endpoint, self._tls) as con:
                con.request('POST', endpoint.path, body=form, headers={
                    'Authorization': self._auth,
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'Accept': 'application/json',
                    'Accept-Encoding': 'identity',
                    'Cache-Control': 'no-store',
                })
                response = con.getresponse()
                if response.status != 200 or response.headers.get_all('Location'):
                    raise Denied()
                types = response.headers.get_all('Content-Type', [])
                if len(types) != 1 or not valid(
                        types[0].lower().strip(), r'application/json(?:[ ]*;[ ]*charset[ ]*=[ ]*(?:utf-8|"utf-8"))?'):
                    raise Denied()
                enc = response.headers.get_all('Content-Encoding', [])
                if enc not in ([], ['identity']):
                    raise Denied()
                lengths = response.headers.get_all('Content-Length', [])
                chunks = response.headers.get_all('Transfer-Encoding', [])
                if lengths:
                    if len(lengths) != 1 or chunks or not valid(lengths[0], r'[0-9]{1,5}'):
                        raise Denied()
                    count = int(lengths[0])
                    if not 1 <= count <= MAX_RESPONSE:
                        raise Denied()
                elif chunks == ['chunked']:
                    count = None
                else:
                    raise Denied()
                payload = response.read(MAX_RESPONSE+1)
                if len(payload) > MAX_RESPONSE or count is not None and len(payload) != count:
                    raise Denied()
            obj = json.loads(payload.decode('utf-8'), object_pairs_hook=_pairs,
                             parse_constant=_reject_constant)
            if (type(obj) is not dict or 'error' in obj
                    or not valid(obj.get('id_token'), r'[A-Za-z0-9_.-]{16,16384}')
                    or not valid(obj.get('access_token'), r'[\x21-\x7e]{1,8192}')
                    or type(obj.get('token_type')) is not str
                    or obj['token_type'].lower() != 'bearer'):
                raise Denied()
            return obj['id_token']
        except (OSError, http.client.HTTPException, ValueError, RecursionError):
            raise Denied() from None


class _connection(http.client.HTTPSConnection):
    def __init__(self, endpoint, tls):
        super().__init__(endpoint.hostname, port=endpoint.port, timeout=3, context=tls)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
