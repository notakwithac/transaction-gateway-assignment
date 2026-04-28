from src.errors.http_error import HttpError

SUPPORTED_GATEWAYS = {"razorpay", "payu", "cashfree"}
GATEWAY_DISCRIMINATORS = {"razorpay_signature", "txnid", "hash", "cf_payment_id", "payment_status"}
IDENTIFIER_FIELDS = {"id", "transaction_id", "transactionId", "order_id", "orderId", "txnid"}
STATUS_FIELDS = {"status", "payment_status"}


def validate_callback_request(payload: dict) -> None:
    if not payload or not isinstance(payload, dict):
        raise HttpError(400, "Payload must be a valid JSON object")

    gateway = payload.get("gateway")
    has_known_discriminator = any(payload.get(field) for field in GATEWAY_DISCRIMINATORS)
    if gateway:
        if not isinstance(gateway, str) or gateway.lower() not in SUPPORTED_GATEWAYS:
            raise HttpError(400, "Unsupported gateway in callback payload")
    elif not has_known_discriminator:
        raise HttpError(400, "Unknown gateway callback payload")

    if not any(payload.get(field) for field in IDENTIFIER_FIELDS):
        raise HttpError(400, "Callback must include order_id or transaction_id")

    status_value = None
    for field in STATUS_FIELDS:
        if payload.get(field) is not None:
            status_value = payload.get(field)
            break
    if status_value is None or not isinstance(status_value, str):
        raise HttpError(400, "Callback must include a valid status")
