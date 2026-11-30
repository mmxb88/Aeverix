"""Inert browser return pages. A return from Stripe is never payment proof."""

from http import HTTPStatus
import re

COMPLETE = "/billing/checkout/complete"
CANCELED = "/billing/checkout/canceled"
PAGES = {
    COMPLETE: (
        "Retour de Stripe",
        "Un retour depuis Stripe ne confirme pas un paiement. "
        "La licence ne peut être remise qu’après vérification du paiement.",
    ),
    CANCELED: (
        "Retour depuis le formulaire",
        "Cette page ne déclenche aucun paiement. Vous pouvez revenir à votre espace.",
    ),
}
_CSP = "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"


def respond(handler, host):
    path = handler.path.partition("?")[0]
    if path not in PAGES:
        return False
    values = tuple(handler.headers.raw_items())
    names = tuple(k.lower() for k, _ in values)
    ok = (
        handler.headers.get_all("Host") == [host]
        and len(names) <= 40 and len(set(names)) == len(names)
        and sum(len(k) + len(v) for k, v in values) <= 8192
        and all(re.fullmatch(r"[\x20-\x7e]*", v) for _, v in values)
        and not set(names).intersection({
            "authorization", "transfer-encoding", "content-encoding", "expect",
            "trailer", "upgrade", "range", "x-aevrix-live-relay",
            "x-aevrix-production-identity",
        })
        and handler.headers.get("Content-Length", "") in ("", "0")
    )
    method = handler.command
    method_bytes = method.encode("ascii")
    target = path.encode("ascii")
    exact = handler.raw_requestline in tuple(
        method_bytes + b" " + target + b" HTTP/1." + v + b"\r\n" for v in (b"0", b"1")
    )
    status = 400 if not ok or not exact else (200 if method in ("GET", "HEAD") else 405)
    body = b""
    if status == 200:
        title, summary = PAGES[path]
        body = (
            '<!doctype html><html lang="fr"><meta charset="utf-8"><title>'
            + title + '</title><main><h1>' + title + '</h1><p>' + summary
            + '</p><p><a href="/v1/signin">Retour à mon espace AEVRIX</a></p></main></html>'
        ).encode("utf-8")
    handler.send_response_only(status, HTTPStatus(status).phrase)
    if status == 405:
        handler.send_header("Allow", "GET, HEAD")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Referrer-Policy", "no-referrer")
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Security-Policy", _CSP)
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Connection", "close")
    handler.end_headers()
    handler.close_connection = True
    if body and method != "HEAD":
        handler.wfile.write(body)
    return True
