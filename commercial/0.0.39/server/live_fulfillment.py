"""Operator-approved Live invoice fulfilment; never a public claim endpoint."""
from contextlib import closing

from license_guard import ref
from .beta import Denied
from .live_license import LiveIssuer, verify_live
from .live_webhooks import LiveInbox, valid


def issue_from_receipt(inbox, issuer, *, invoice, customer, subscription, ownership_confirmed):
    """Trusted operator must independently authenticate the buyer before calling.

    Return an in-memory licence and trust bundle for private handoff only.
    The receipt is a trigger, not payment or ownership proof. Each retry reads
    current payment evidence and may issue a new token; no delivery state is kept.
    """
    if (type(inbox) is not LiveInbox or type(issuer) is not LiveIssuer
            or inbox.price != issuer.price or ownership_confirmed is not True
            or not valid(invoice, r'in_[A-Za-z0-9]{1,120}')
            or not ref(customer, 'cus_') or not ref(subscription, 'sub_')):
        raise Denied()
    with closing(inbox._connect()) as db:
        inbox._schema(db)
        if not db.execute('SELECT 1 FROM receipts WHERE kind=? AND object_id=?',
                          ('invoice.paid', invoice)).fetchone():
            raise Denied()
    # The invoice comparison takes place inside the same fresh evidence check
    # that precedes signing, not in a separate, potentially stale lookup.
    token = issuer.issue_for_invoice(customer, subscription, invoice)
    trust = issuer.trust(customer, subscription)
    verify_live(token, trust)
    return {'license': token, 'trust': trust}
