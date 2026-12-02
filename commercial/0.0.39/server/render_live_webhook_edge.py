"""Render public Stripe Live relay. Checkout, login and delivery remain closed."""
from base64 import b64decode
from binascii import Error as Base64Error
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler

from .live_billing_return import respond as billing_return
from .live_google_identity import IdentityEdge, identity_grant, mount
from .live_ingress_rehearsal import _STATUSES
from .live_webhook_http import PATH
from .live_webhook_relay import AUTH, LiveWebhookRelay
from .render_ingress_rehearsal import QuietBoundedServer
from .sandbox_render_edge import handler

_PREFIX = 'AEVRIX_LIVE_EDGE_'
_FIELDS = frozenset(_PREFIX + n for n in ('MODE', 'PUBLIC_ORIGIN', 'CERT_B64', 'CERT_SHA256', 'GRANT'))
_CLOSED = frozenset(('/v1/live/checkout', '/v1/live/license', '/v1/live/download',
    '/v1/stripe/sandbox/webhook', '/v1/signin', '/v1/signin/callback',
    '/v1/signin/session', '/v1/signin/logout'))


HOST = 'aevrix-billing.onrender.com'
SERVICE = 'srv-dc6tl0d9fdbs7399i3gg'

_PUBLIC_PAGES = {
    'checkout-managed': (
        'Abonnement à 19 $ US par mois, plus taxes applicables. Stripe affiche le prix final '
        'et la devise avant confirmation. Offre numérique pour particuliers et entreprises des '
        'pays admissibles. La licence et le logiciel sont accessibles dans votre espace après '
        'confirmation du paiement. Vous pouvez gérer votre abonnement et les paiements via Link.',
        'Se connecter pour s’abonner',
    ),
    'delivery-managed': (
        'Les nouvelles souscriptions sont momentanément fermées. Si vous avez déjà un compte, '
        'connectez-vous pour récupérer votre licence et votre logiciel.',
        'Accéder à mon espace',
    ),
}
_PRIVACY = '/politique-de-confidentialite'
_TERMS = '/conditions-utilisation'
_PUBLIC_NAV = (
    '<nav aria-label="Navigation principale"><a href="/">Accueil</a> · '
    '<a href="/politique-de-confidentialite">Politique de confidentialité</a> · '
    '<a href="/conditions-utilisation">Conditions d’utilisation</a></nav>'
)
_SUPPORT = '<a href="tel:+14389902183">+14389902183</a>'
_ABOUT = (
    'AEVRIX Professional fournit des fonctions d’analyse de capacité et des recommandations à partir '
    'de mesures de performance. Ce service est exploité sous le nom Taskora.'
)
_LEGAL_PAGES = {
    _PRIVACY: ('Politique de confidentialité', """
<p>Dernière mise à jour : 1er décembre 2026 (heure du Québec).</p>
<p>Cette politique décrit le traitement des renseignements personnels sur le site et dans l’espace
AEVRIX Professional, exploités sous le nom Taskora. Elle ne remplace pas les avis de Google, Stripe ou Link
lorsque vous utilisez leurs propres services.</p>
<h2>Connexion avec Google</h2>
<p>La connexion actuelle demande uniquement la portée <code>openid</code>. AEVRIX vérifie l’identité émise par
Google et utilise le sujet du compte (<code>sub</code>) pour créer un identifiant pseudonymisé associé à votre
compte AEVRIX. Nous ne demandons pas le mot de passe Google ni l’accès à Gmail, Drive, vos contacts, votre
profil ou votre adresse courriel via ce parcours. Nous utilisons cet identifiant pour vous reconnecter et
relier votre compte aux droits associés à votre abonnement. Notre utilisation des renseignements ainsi
obtenus est assujettie aux
<a href="https://developers.google.com/terms/api-services-user-data-policy">règles de Google sur les données utilisateur</a>,
y compris les exigences d’utilisation limitée. Nous ne les utilisons pas pour la publicité.</p>
<h2>Abonnement, paiement et livraison</h2>
<p>Lorsque l’achat est disponible, AEVRIX associe votre compte à un identifiant client Stripe et reçoit des
références de commande, d’abonnement, de facture et de paiement, ainsi que les montants, la devise et les
statuts nécessaires à la facturation et à la délivrance de la licence. AEVRIX ne reçoit pas votre numéro
complet de carte ni son code de sécurité. Stripe et Link recueillent directement les coordonnées de
facturation et le moyen de paiement dont ils ont besoin. Leurs pratiques sont décrites dans la
<a href="https://stripe.com/privacy">politique de confidentialité de Stripe</a> et la
<a href="https://link.com/privacy">politique de confidentialité de Link</a>.</p>
<p>Les confirmations de paiement servent à vérifier le droit d’accès, à émettre une licence signée et à
autoriser le téléchargement du logiciel. La licence et le fichier de confiance utilisent des références
Stripe : conservez-les dans un emplacement privé. Les renseignements que vous communiquez au soutien
servent à répondre à votre demande.</p>
<h2>Témoins, hébergement et accès</h2>
<p>Le parcours de connexion utilise deux témoins essentiels : un témoin de connexion d’environ cinq
minutes et un témoin de session d’environ dix minutes. Ces pages n’utilisent pas de témoins publicitaires,
d’outils d’analytique ni de profilage. Les journaux techniques du service et de l’hébergeur peuvent comprendre
l’adresse IP, la date, le chemin demandé et le statut HTTP. Render héberge le service aux États-Unis;
Google et Stripe peuvent aussi traiter des renseignements hors du Québec et du Canada, où les lois
applicables peuvent être différentes.</p>
<p>L’accès est limité aux personnes autorisées qui exploitent le service ou traitent les demandes, et aux
prestataires pour les fonctions décrites. Les associations de comptes et les références de transactions
sont conservées le temps nécessaire pour fournir l’accès, documenter les opérations, résoudre les litiges
et satisfaire aux obligations légales. Les durées dépendent du type de dossier.</p>
<h2>Vos droits et vos questions</h2>
<p>Vous pouvez demander l’accès ou la rectification de vos renseignements, obtenir des précisions sur leur
traitement ou présenter une plainte. Vous pouvez également demander le retrait de votre consentement, la
suppression ou la portabilité de renseignements, selon les conditions et exceptions prévues par la loi.
Le retrait peut empêcher la connexion ou la délivrance de licences sans effacer les dossiers que la loi
nous oblige à conserver.</p>
<p><strong>Responsable de la protection des renseignements personnels d’AEVRIX Professional :</strong>
vous pouvez le joindre au """ + _SUPPORT + """. Au Québec, vous pouvez aussi contacter la
<a href="https://www.cai.gouv.qc.ca/">Commission d’accès à l’information</a>.</p>
"""),
    _TERMS: ('Conditions d’utilisation', """
<p>Dernière mise à jour : 1er décembre 2026 (heure du Québec).</p>
<h2>Le service</h2>
<p>AEVRIX Professional est proposé par Taskora. Il fournit des fonctions d’analyse et des recommandations
fondées sur les mesures que vous fournissez au logiciel. Ces recommandations ne garantissent pas un
niveau de performance ni des économies. Les présentes conditions portent sur les fonctions Professional;
elles ne modifient pas la licence du noyau libre AEVRIX.</p>
<h2>Compte et admissibilité</h2>
<p>Un compte Google est nécessaire pour accéder à l’espace client. Utilisez un compte que vous êtes
autorisé à utiliser et protégez votre accès. L’abonnement est offert aux particuliers et aux entreprises
dans les marchés admissibles; une entreprise doit être représentée par une personne autorisée à engager
celle-ci. La disponibilité dépend du pays et du mode de paiement.</p>
<h2>Prix, renouvellement et annulation</h2>
<p>Le tarif de base est de 19 dollars américains par mois. Le prix total, les taxes et la devise
effectivement facturée sont affichés avant votre confirmation. Lorsque Stripe Managed Payments est
utilisé, le marchand officiel et les conditions de paiement sont indiqués dans Checkout et sur le reçu.
Stripe/Link traite le paiement et fournit les documents de transaction. Taskora fournit le logiciel, la
licence et le soutien technique.</p>
<p>L’abonnement se renouvelle chaque mois jusqu’à son annulation. Utilisez les options de gestion
d’abonnement dans <a href="https://app.link.com/">Link</a> ou le lien indiqué sur votre reçu pour arrêter le
renouvellement. Pour une demande de remboursement ou un problème de facturation, utilisez d’abord les
coordonnées sur votre reçu; pour une difficulté d’accès, communiquez avec nous au """ + _SUPPORT + """. Ces
conditions ne limitent pas vos droits impératifs, notamment les garanties légales, les droits d’annulation
et les recours prévus par les lois de protection du consommateur.</p>
<h2>Licence et livraison numérique</h2>
<p>Après confirmation du paiement, ouvrez votre espace AEVRIX avec le même compte Google. Vous pourrez
y récupérer le logiciel (ZIP), la licence signée et le fichier de confiance. Un retour depuis Stripe ne
prouve pas à lui seul que le paiement est finalisé. Un paiement encore en traitement peut retarder la remise.</p>
<p>La licence donne accès aux fonctions Professional pour l’abonné durant la période payée. Le jeton
signé est temporaire : vous pouvez demander un jeton à jour dans l’espace client tant que la période
payée le permet. Ne revendez pas, ne partagez pas ou ne redistribuez pas la licence, le fichier de
confiance ou les composants Professional sans autorisation. Les droits accordés par la loi et par les
licences des composants libres restent applicables.</p>
<h2>Contact</h2>
<p>Soutien AEVRIX Professional (Taskora) : """ + _SUPPORT + """. Consultez également notre
<a href="/politique-de-confidentialite">politique de confidentialité</a>.</p>
"""),
}


def _public_page(request, host, mode):
    path = request.path
    if mode not in _PUBLIC_PAGES or path not in ('/', *_LEGAL_PAGES):
        return False
    method = request.command.encode('ascii')
    target = path.encode('ascii')
    raw = request.raw_requestline
    if (raw not in (method+b" "+target+b" HTTP/1.0\r\n", method+b" "+target+b" HTTP/1.1\r\n")
            or request.headers.get_all('Host') != [host]
            or any(request.headers.get_all(x) for x in ('Authorization','Transfer-Encoding','Content-Encoding','Range'))
            or request.headers.get_all('Content-Length') not in (None,['0'])):
        request.reply(400)
        return True
    if path == '/':
        title = 'AEVRIX Professional'
        description, label = _PUBLIC_PAGES[mode]
        content = '<p>'+_ABOUT+'</p><p>'+description+'</p><p><a href="/v1/signin">'+label+'</a></p>'
    else:
        title, content = _LEGAL_PAGES[path]
    verification = ('<meta name="google-site-verification" content="cNc23q0Aun1dbi6cfU5NXRTuiA7WVDurKqvCtJdlLVI">' if path == '/' else '')
    body = ('<!doctype html><html lang="fr"><head><meta charset="utf-8">'+verification+
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>'+title+' | AEVRIX Professional</title></head><body>'+_PUBLIC_NAV+
            '<main><h1>'+title+'</h1>'+content+'</main></body></html>').encode('utf-8')
    request.send_response_only(200)
    for name, value in (
        ('Content-Type','text/html; charset=utf-8'),('Content-Length',str(len(body))),
        ('Cache-Control','no-store'),('Referrer-Policy','no-referrer'),
        ('Content-Security-Policy',"default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"),
        ('X-Content-Type-Options','nosniff'),('Connection','close'),
    ):
        request.send_header(name,value)
    request.end_headers()
    request.close_connection = True
    if request.command == 'GET':
        request.wfile.write(body)
    return True


class Closed(BaseHTTPRequestHandler):
    server_version = 'AEVRIX'
    sys_version = ''
    def log_message(self, *_):
        pass
    def route(self):
        if self.headers.get_all('Host') != [HOST] or self.headers.get_all('Transfer-Encoding'):
            status, body = 400, b''
        elif self.path == '/healthz' and self.command in ('GET', 'HEAD'):
            status, body = 200, b'aevrix production gateway: checkout closed\n'
        else:
            status, body = 503, b''
        self.send_response_only(status, HTTPStatus(status).phrase)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.close_connection = True
        if body and self.command != 'HEAD':
            self.wfile.write(body)
    do_GET = do_HEAD = do_POST = route


def verify_env(env):
    if (env.get('RENDER') != 'true' or env.get('RENDER_SERVICE_TYPE') != 'web'
            or env.get('RENDER_SERVICE_ID') != SERVICE or env.get('RENDER_EXTERNAL_HOSTNAME') != HOST
            or env.get('RENDER_EXTERNAL_URL') != 'https://'+HOST):
        raise ValueError('the dedicated Live gateway is required')


def production_host(origin):
    if origin != 'https://'+HOST:
        raise ValueError('canonical dedicated production HTTPS origin required')
    return HOST


def build(env):
    """Link only to the exact private receiver; never load a Stripe API key."""
    verify_env(env)
    n = env.get('PORT', '10000')
    if not re.fullmatch(r'[1-9][0-9]{3,4}', n) or not 1024 <= int(n) <= 65535:
        raise ValueError('wrong Render HTTP port')
    port = int(n)
    names = {k for k in env if k.startswith(('AEVRIX_', 'STRIPE_', 'GOOGLE_'))}
    if names != _FIELDS or env[_PREFIX+'MODE'] not in ('webhook-only','webhook-and-identity','checkout-operator-pilot','delivery-operator-pilot','checkout-managed','delivery-managed'):
        return port, Closed, False
    try:
        host = production_host(env[_PREFIX+'PUBLIC_ORIGIN'])
        encoded = env[_PREFIX+'CERT_B64']
        if not 1 <= len(encoded) <= 21848:
            return port, Closed, False
        relay = LiveWebhookRelay(public_host=host, grant=env[_PREFIX+'GRANT'],
            certificate=b64decode(encoded, validate=True), certificate_sha256=env[_PREFIX+'CERT_SHA256'])
    except (ValueError, OSError, TypeError, Base64Error):
        return port, Closed, False

    def forward(request):
        responses = []
        def start(status, headers):
            responses.append((int(status.split()[0]), dict(headers)))
        body = b''.join(relay(request, start))
        if (body or len(responses) != 1 or responses[0][0] not in _STATUSES
                or responses[0][1].get('Cache-Control') != 'no-store'):
            return 503
        return responses[0][0]

    base = handler(forward, host=host, route=PATH, extra_forbidden=(AUTH.lower(),), label='LIVE')
    class LiveWebhookOnly(base):
        server_version = 'AEVRIX'

        def do_GET(self):
            if _public_page(self,host,env[_PREFIX+'MODE']):
                return
            if env[_PREFIX+'MODE'] in ('checkout-operator-pilot','delivery-operator-pilot','checkout-managed','delivery-managed') and billing_return(self,host):
                return
            if self.valid_metadata() is not None:
                return self.reply(400)
            if self.path == '/healthz':
                # Liveness only. A verified Stripe delivery is a separate gate.
                return self.reply(200, b'aevrix live webhook relay; checkout closed\n')
            return self.reply(503 if self.path in _CLOSED else 404)
        do_HEAD = do_GET

        def do_POST(self):
            if env[_PREFIX+'MODE'] in ('checkout-operator-pilot','delivery-operator-pilot','checkout-managed','delivery-managed') and billing_return(self,host):
                return
            if self.path in _CLOSED:
                return self.reply(503 if self.valid_metadata() is None else 400)
            return super().do_POST()
    if env[_PREFIX+'MODE'] in ('webhook-and-identity','checkout-operator-pilot','delivery-operator-pilot','checkout-managed','delivery-managed'):
        pilot=env[_PREFIX+'MODE']=='checkout-operator-pilot'
        delivery=env[_PREFIX+'MODE']=='delivery-operator-pilot'
        managed=env[_PREFIX+'MODE'] in ('checkout-managed','delivery-managed')
        managed_hold=env[_PREFIX+'MODE']=='delivery-managed'
        identity=IdentityEdge(grant=identity_grant(env[_PREFIX+'GRANT']),
            certificate=b64decode(env[_PREFIX+'CERT_B64'],validate=True).decode('ascii'),form_post=True,checkout=pilot,delivery=delivery,managed=managed)
        return port,mount(identity,base=LiveWebhookOnly,checkout=pilot,delivery=delivery,managed=managed,managed_hold=managed_hold),True
    return port, LiveWebhookOnly, True


def main():
    try:
        port, route, armed = build(os.environ)
        with QuietBoundedServer(('0.0.0.0', port), route) as listener:
            print('AEVRIX edge: ' + ('Live relay configured; checkout closed' if armed else 'closed'), flush=True)
            if armed and os.getenv(_PREFIX+'MODE')=='webhook-and-identity':
                print('AEVRIX edge: Google identity enabled; Checkout closed',flush=True)
            listener.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, TypeError):
        print('AEVRIX edge startup refused.', flush=True)
        return 3
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
