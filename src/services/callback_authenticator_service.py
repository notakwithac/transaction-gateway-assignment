from __future__ import annotations

import hashlib
import hmac
import json

from src.errors.http_error import HttpError

AUTH_FIELDS = {
    "razorpay_signature",
    "hash",
    "cf_signature",
    "signature",
    "callback_signature",
    "callbackSignature",
}


def _payload_for_signing(payload: dict) -> dict:
    return {key: value for key, value in payload.items() if key not in AUTH_FIELDS}


def compute_callback_signature(payload: dict, secret: str) -> str:
    canonical = json.dumps(_payload_for_signing(payload), separators=(",", ":"), sort_keys=True)
    return hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()


class CallbackAuthenticatorService:
    def __init__(self, secret_by_gateway: dict[str, str]) -> None:
        self.secret_by_gateway = secret_by_gateway

    def verify(self, gateway: str, payload: dict, header_signature: str | None = None) -> None:
        provided = self._get_provided_signature(gateway, payload, header_signature)
        if not provided:
            raise HttpError(401, "Missing callback signature")

        secret = self.secret_by_gateway.get(gateway)
        if not secret:
            raise HttpError(400, "No callback secret configured for gateway")

        expected = compute_callback_signature(payload, secret)
        if not hmac.compare_digest(provided, expected):
            raise HttpError(401, "Invalid callback signature")

    def _get_provided_signature(
        self, gateway: str, payload: dict, header_signature: str | None
    ) -> str | None:
        if header_signature:
            return header_signature
        generic = (
            payload.get("signature")
            or payload.get("callback_signature")
            or payload.get("callbackSignature")
        )
        if gateway == "razorpay":
            return payload.get("razorpay_signature") or generic
        if gateway == "payu":
            return payload.get("hash") or generic
        if gateway == "cashfree":
            return payload.get("cf_signature") or generic
        return generic
