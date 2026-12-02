"""Opt-in private Managed archive response; not registered on an HTTP route."""
from hashlib import sha256
from hmac import compare_digest

from .beta import Denied
from .live_artifact_pin import CANDIDATE_SHA256
from .live_delivery_response import DOWNLOAD, LIMITS, _headers
from .live_managed_current_delivery import ManagedCurrentDelivery


class ManagedArchive:
    def __init__(self, *, delivery, archive, enabled=False):
        if enabled is not True or type(delivery) is not ManagedCurrentDelivery:
            raise ValueError("explicit isolated Managed archive policy required")
        if (type(archive) is not bytes or not 0 < len(archive) <= LIMITS[DOWNLOAD]
                or not compare_digest(sha256(archive).hexdigest(), CANDIDATE_SHA256)):
            raise ValueError("archive does not match the pinned build")
        self._delivery = delivery
        self._archive = archive

    def download(self, token):
        """Return private attachment bytes after committed current-cycle proof."""
        delivery = self._delivery
        gate = delivery._gate
        buyer, bound = gate._bound()
        if delivery._admit(buyer) is not True:
            raise Denied()
        delivery.verify_download_token(token)
        if gate._bound(buyer) != (buyer, bound) or delivery._admit(buyer) is not True:
            raise Denied()
        archive = self._archive
        if not compare_digest(sha256(archive).hexdigest(), CANDIDATE_SHA256):
            raise Denied()
        fields = _headers(DOWNLOAD, 200, len(archive))
        if dict(fields).get("X-Archive-SHA256") != CANDIDATE_SHA256:
            raise Denied()
        return fields, archive
