import pytest

from src.errors.http_error import HttpError
from src.services.callback_authenticator_service import (
    CallbackAuthenticatorService,
    compute_callback_signature,
)


def test_authenticator_accepts_valid_header_signature() -> None:
    payload = {"transaction_id": "txn-1", "gateway": "razorpay", "status": "success"}
    secret = "razorpay-secret"
    signature = compute_callback_signature(payload, secret)
    service = CallbackAuthenticatorService({"razorpay": secret})

    service.verify("razorpay", payload, signature)


def test_authenticator_rejects_missing_signature() -> None:
    payload = {"transaction_id": "txn-1", "gateway": "razorpay", "status": "success"}
    service = CallbackAuthenticatorService({"razorpay": "razorpay-secret"})

    with pytest.raises(HttpError) as error:
        service.verify("razorpay", payload)

    assert error.value.status_code == 401
    assert str(error.value) == "Missing callback signature"


def test_authenticator_rejects_invalid_signature() -> None:
    payload = {"transaction_id": "txn-1", "gateway": "razorpay", "status": "success"}
    service = CallbackAuthenticatorService({"razorpay": "razorpay-secret"})

    with pytest.raises(HttpError) as error:
        service.verify("razorpay", payload, "invalid")

    assert error.value.status_code == 401
    assert str(error.value) == "Invalid callback signature"


def test_authenticator_accepts_valid_payu_hash_field() -> None:
    payload = {"txnid": "ORD-1", "status": "SUCCESS"}
    secret = "payu-secret"
    payload["hash"] = compute_callback_signature(payload, secret)
    service = CallbackAuthenticatorService({"payu": secret})

    service.verify("payu", payload)


def test_authenticator_accepts_generic_callback_signature_field() -> None:
    payload = {"transaction_id": "txn-1", "gateway": "razorpay", "status": "success"}
    secret = "razorpay-secret"
    payload["callback_signature"] = compute_callback_signature(payload, secret)
    service = CallbackAuthenticatorService({"razorpay": secret})

    service.verify("razorpay", payload)
