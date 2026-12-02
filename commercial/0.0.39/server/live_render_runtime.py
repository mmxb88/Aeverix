"""Build the closed AEVRIX Live app against pre-provisioned private state.

No module import or constructor can create Checkout, create a customer, fetch
keys, publish an endpoint or initialize a database. A trusted ingress must
supply verified transport metadata and enforce launch limits.
"""
from pathlib import Path
import os
import sqlite3
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from remote_client import origin
from .checkout_binding import AuthenticatedBuyer, CheckoutBinding
from .google_sandbox_login import AUTHORIZE, ISSUER, TOKEN, GoogleKeyVerifier
from .live_browser_checkout import BrowserCheckout
from .live_browser_delivery import BrowserDelivery
from .live_buyer_identity import LiveBuyerDirectory
from .live_customer_enrollment import CustomerEnrollment, PilotGoogleIdentity, StripeLiveCustomerEnrollment
from .live_cutover_router import ClosedCutover
from .live_delivery import LiveDelivery
from .live_license import LiveIssuer
from .live_oidc_exchange import OidcCodeExchange
from .live_oidc_flow import LiveOidcFlow
from .live_oidc_http import BuyerSessions, START, RETURN, STATUS, LOGOUT
from .live_webhook_http import LiveWebhookEndpoint
from .live_webhooks import LiveInbox, valid
from .stripe_checkout import API_VERSION, StripeLiveCheckoutRead
from .stripe_live_create import StripeLiveCheckoutCreate
from .live_cohort import LiveCohort
from .live_managed_public import PublicManagedAdmission
from .live_google_identity import AUTH_ENV, MANAGED_CHECKOUT, identity_grant
from .gateway import Gateway
from .live_managed_browser_checkout import ManagedBrowserCheckout
from .live_managed_download_composition import build_managed_download
from .live_managed_fulfilment import ManagedFulfilment
from .live_managed_private_bundle import build_private_bundle
from .live_managed_return_http import ManagedReturnHttp
from .stripe_managed_checkout_create import StripeManagedCheckoutCreate

STATE = Path('/var/data/aevrix-live-v1')
SERVICE = 'srv-dc69lbh5efls73avjf50'
OWNED_EDGE = 'https://aevrix-webhook-sandbox-preflight.onrender.com'
PRICE = 'price_1UgicRLjwDmmb2WnfcZQZGiT'
PRODUCT = 'prod_aevrix_professional'
STORES = ('receipts.sqlite', 'buyers.sqlite', 'checkout.sqlite', 'delivery.sqlite')
CFG = frozenset(('ORIGIN', 'GOOGLE_CLIENT', 'GOOGLE_SECRET', 'SANDBOX_GOOGLE_CLIENT',
    'STRIPE_READ_KEY', 'WEBHOOK_SECRET', 'SANDBOX_WEBHOOK_SHA256',
    'SIGNER_SEED_HEX', 'SANDBOX_SIGNER_PUBLIC_HEX', 'BUYERS_KEY_HEX'))
REUSE = 'REUSE_CLOSED_PAID_EDGE'
PREFIX = 'AEVRIX_LIVE_'
PILOT_CORE = frozenset(('CHECKOUT_PILOT', 'STRIPE_CHECKOUT_WRITE_KEY'))
PILOT_SELECTORS = frozenset(('CHECKOUT_PILOT_PRINCIPAL', 'CHECKOUT_PILOT_GOOGLE_EMAIL'))
PILOT = PILOT_CORE | PILOT_SELECTORS
MANAGED_CORE = frozenset(('MANAGED', 'MANAGED_WRITE_KEY', 'MANAGED_HOLD'))
MANAGED_COHORT = MANAGED_CORE | {'MANAGED_COHORT_JSON'}
MANAGED_PUBLIC = MANAGED_CORE | {'MANAGED_PUBLIC', 'MANAGED_CUSTOMER_WRITE_KEY'}
MANAGED = MANAGED_COHORT | MANAGED_PUBLIC
PILOT_ORIGIN = 'https://aevrix-billing.onrender.com'

def _checkout_pilot(env, external, directory):
    principal = env.get(PREFIX+'CHECKOUT_PILOT_PRINCIPAL')
    email = env.get(PREFIX+'CHECKOUT_PILOT_GOOGLE_EMAIL')
    if (external != PILOT_ORIGIN or env.get(PREFIX+'CHECKOUT_PILOT') != '1'
            or (email is None and not valid(principal, r'[0-9a-f]{64}'))):
        raise CutoverNotReady('one explicitly admitted pilot buyer required')
    provider = StripeLiveCustomerEnrollment(read_key=env[PREFIX+'STRIPE_READ_KEY'],
        write_key=env[PREFIX+'STRIPE_CHECKOUT_WRITE_KEY'], enabled=True)
    email_gate = PilotGoogleIdentity(directory, email) if email is not None else None
    if email_gate:
        email_gate.verify_schema()
    allows = email_gate.allows if email_gate else lambda p: p == principal
    enrollment = CustomerEnrollment(directory, permit=allows)
    enrollment.verify_schema()

    class PilotDirectory:
        issuer, audience = directory.issuer, directory.audience
        def resolve(self, identity):
            if email_gate:
                email_gate.pin(identity)
            return enrollment.enroll(identity,create_customer=provider.create,
                                     read_customer=provider.retrieve)

    def checkout_permit(intent):
        with directory._tx() as db:
            row = db.execute("SELECT principal FROM buyers WHERE customer=? AND enabled=1", (intent.customer,)).fetchone()
        return row is not None and allows(row[0]) and directory.recheck_buyer(AuthenticatedBuyer(row[0],intent.customer))

    writer = StripeLiveCheckoutCreate(key=env[PREFIX+'STRIPE_CHECKOUT_WRITE_KEY'],
        return_origin=external, enabled=True,
        permit=checkout_permit)
    return PilotDirectory(), writer, email_gate is not None


class CutoverNotReady(ValueError):
    """Unready without leaking environment values, paths or provider details."""


def public_origin(value, *, reuse=False):
    result = origin(value)
    if result == OWNED_EDGE and reuse is True:
        return result
    net = urlsplit(result)
    if (net.netloc != net.hostname or net.port is not None
            or not valid(net.hostname, r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}')
            or any(x in net.hostname.split('.')[0] for x in ('sandbox', 'preflight', 'localhost'))):
        raise CutoverNotReady('separate production HTTPS origin required')
    return result


def seed(value):
    if not valid(value, r'[0-9a-f]{64}') or value == '0'*64:
        raise CutoverNotReady('private 32-byte key required')
    return bytes.fromhex(value)


def compose(env, *, source, state=STATE):
    """Bind the real adapters to existing private stores; no provider calls."""
    if (env.get('RENDER') != 'true' or env.get('RENDER_SERVICE_TYPE') != 'pserv'
            or env.get('RENDER_SERVICE_ID') != SERVICE):
        raise CutoverNotReady('exact private Render service required')
    active = {k[len(PREFIX):] for k in env if k.startswith(PREFIX)}
    reuse = env.get(PREFIX+REUSE)
    pilot = active & PILOT
    managed = active & MANAGED
    if ((managed and (managed not in (MANAGED_COHORT, MANAGED_PUBLIC) or pilot or env[PREFIX+'MANAGED'] != '1'
                         or env[PREFIX+'MANAGED_HOLD'] not in ('0','1')))
            or (pilot and (pilot & PILOT_CORE != PILOT_CORE or len(pilot & PILOT_SELECTORS) != 1))
            or reuse not in (None,'1')
            or active != (CFG | pilot | managed | ({REUSE} if reuse=='1' else set())) or any(env.get(k) for k in env if k.startswith('AEVRIX_SANDBOX_')
                           or k.startswith('STRIPE_') or k.startswith('GOOGLE_'))):
        raise CutoverNotReady('Live-only configuration required')
    e = {k: env[PREFIX+k] for k in CFG}
    try:
        external = public_origin(e['ORIGIN'], reuse=reuse=='1')
        if reuse=='1' and external!=OWNED_EDGE:
            raise CutoverNotReady('reuse requires the exact paid edge origin')
        if managed and external != PILOT_ORIGIN:
            raise CutoverNotReady('exact existing AEVRIX public origin required')
        client = e['GOOGLE_CLIENT']
        pattern = r'[0-9]{6,20}-[a-z0-9]{16,64}\.apps\.googleusercontent\.com'
        if not (valid(client, pattern) and valid(e['SANDBOX_GOOGLE_CLIENT'], pattern)
                and client != e['SANDBOX_GOOGLE_CLIENT']):
            raise CutoverNotReady('distinct Google client required')
        signing_seed, buyers_key = seed(e['SIGNER_SEED_HEX']), seed(e['BUYERS_KEY_HEX'])
        if signing_seed == buyers_key:
            raise CutoverNotReady('distinct identity and signing keys required')
        paths = [Path(state).absolute()/name for name in STORES]
        state_path = Path(state).absolute()
        if (state_path.resolve(strict=True) != state_path
                or (state_path == STATE and not STATE.parent.is_mount())):
            raise CutoverNotReady('private mounted production storage required')
        if state_path == STATE:
            ready = state_path/'.initialized-v1'
            LiveInbox._private(ready)
            with ready.open('rb') as stream:
                valid_marker = stream.read(64) == b'aevrix-live-state-v1\n'
            if not valid_marker or os.path.lexists(state_path/'.bootstrap-in-progress-v1'):
                raise CutoverNotReady('production initialization incomplete')
        handles = [p.stat(follow_symlinks=False) for p in paths]
        if len({(h.st_dev,h.st_ino) for h in handles}) != len(paths):
            raise CutoverNotReady('separate stores required')
        inbox = LiveInbox(paths[0], price=PRICE, secret=e['WEBHOOK_SECRET'],
                          sandbox_secret_sha256=e['SANDBOX_WEBHOOK_SHA256'])
        directory = LiveBuyerDirectory(paths[1], issuer=ISSUER, audience=client, key=buyers_key)
        issuer = LiveIssuer(signing_key=Ed25519PrivateKey.from_private_bytes(signing_seed),
            sandbox_public_key_hex=e['SANDBOX_SIGNER_PUBLIC_HEX'], stripe_key=e['STRIPE_READ_KEY'],
            stripe_version=API_VERSION, price=PRICE, product=PRODUCT)
        checkout = StripeLiveCheckoutRead(key=e['STRIPE_READ_KEY'], price=PRICE, product=PRODUCT)
        # Re-open both stores here to fail before exposing any route on a bad schema.
        CheckoutBinding(paths[2],authenticate=lambda:None,price=PRICE,product=PRODUCT)
        LiveDelivery(paths[3],issuer=issuer,authorize_buyer=lambda *args:None)
        exchange = OidcCodeExchange(token_endpoint=TOKEN,client_id=client,
            client_secret=e['GOOGLE_SECRET'],redirect_uri=external+RETURN)
        flow_directory, writer, pilot_email = _checkout_pilot(env, external, directory) if pilot else (directory,None,False)
        if managed:
            if managed == MANAGED_PUBLIC:
                if env[PREFIX+'MANAGED_PUBLIC'] != '1':
                    raise CutoverNotReady('explicit public admission required')
                cohort = PublicManagedAdmission(directory=directory, read_key=e['STRIPE_READ_KEY'],
                    customer_write_key=env[PREFIX+'MANAGED_CUSTOMER_WRITE_KEY'],
                    checkout_write_key=env[PREFIX+'MANAGED_WRITE_KEY'],
                    hold=env[PREFIX+'MANAGED_HOLD']=='1')
            else:
                cohort = LiveCohort.from_json(directory=directory, raw=env[PREFIX+'MANAGED_COHORT_JSON'])
            flow_directory = cohort
        sessions = BuyerSessions(recheck=cohort.admit if managed else directory.recheck_buyer)
        flow = LiveOidcFlow(token_verifier=GoogleKeyVerifier(client,pilot_email=pilot_email), directory=flow_directory,
            authorize_url=AUTHORIZE,redirect_uri=external+RETURN,exchange_code=exchange,form_post=True,pilot_email=pilot_email)
        browser = BrowserDelivery(external_origin=external,flow=flow,
            sessions=sessions, source=source,
            paths=(paths[2], paths[3]),issuer=issuer,inbox=inbox,
            checkout_get=checkout.read,items_get=checkout.line_items)
        route = BrowserCheckout(public_origin=external,sessions=sessions,path=paths[2],writer=writer) if writer else None
        app = ClosedCutover(browser,LiveWebhookEndpoint(inbox,browser.host),checkout=route)
        if managed:
            binding_path = state_path/'managed-checkout.sqlite'
            delivery_path = state_path/'managed-initial-delivery.db'
            for p in (binding_path,delivery_path):
                LiveInbox._private(p)
            inode_rows = [p.stat(follow_symlinks=False) for p in (*paths,binding_path,delivery_path)]
            if (len({(h.st_dev,h.st_ino) for h in inode_rows})!=len(inode_rows)
                    or any(h.st_nlink!=1 for h in inode_rows)):
                raise CutoverNotReady('Managed stores must be physical and separate')
            CheckoutBinding(binding_path,authenticate=lambda:None,price=PRICE,product=PRODUCT)
            LiveDelivery(delivery_path,issuer=issuer,authorize_buyer=lambda *args:None)

            def permit(intent):
                with directory._tx() as db:
                    row=db.execute("SELECT principal FROM buyers WHERE customer=? AND enabled=1",
                                   (intent.customer,)).fetchone()
                return row is not None and cohort.admit(AuthenticatedBuyer(row[0],intent.customer))

            managed_writer = StripeManagedCheckoutCreate(write_key=env[PREFIX+'MANAGED_WRITE_KEY'],
                read_key=e['STRIPE_READ_KEY'],return_origin=external,permit=permit,enabled=True)
            checkout_http = ManagedBrowserCheckout(public_origin=external,sessions=sessions,path=binding_path,
                legacy_path=paths[2],writer=managed_writer,enabled=True)
            common=dict(sessions=sessions,delivery_path=delivery_path,inbox=inbox,
                signing_key=Ed25519PrivateKey.from_private_bytes(signing_seed),
                sandbox_public_key_hex=e['SANDBOX_SIGNER_PUBLIC_HEX'],stripe_version=API_VERSION,
                admit=cohort.admit,archive=browser.delivery.archive,enabled=True)
            worker=ManagedFulfilment(checkout_path=binding_path,legacy_checkout_path=paths[2],
                                    key=e['STRIPE_READ_KEY'],**common)
            completion=ManagedReturnHttp(public_origin=external,fulfilment=worker,enabled=True)
            download=build_managed_download(external_origin=external,binding_path=binding_path,
                                            stripe_key=e['STRIPE_READ_KEY'],**common)
            grant=identity_grant(env['AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT'])
            managed_bundle=build_private_bundle(sessions=sessions,checkout=checkout_http,
                                              completion=completion,download=download,grant=grant,enabled=True)

            managed_hold = env[PREFIX+'MANAGED_HOLD']=='1'

            def managed_identity(env,start):
                if env.get('PATH_INFO') in (START,RETURN,STATUS,LOGOUT):
                    return browser.signin(env,start)
                if env.get('PATH_INFO')==MANAGED_CHECKOUT and managed_hold:
                    return Gateway.reply(start,503)
                return managed_bundle({**env, AUTH_ENV:grant},start)
            app.managed_identity=managed_identity
        return app
    except CutoverNotReady:
        raise
    except (ValueError, TypeError, OSError, RuntimeError, sqlite3.Error):
        raise CutoverNotReady('production configuration or state failed validation') from None
