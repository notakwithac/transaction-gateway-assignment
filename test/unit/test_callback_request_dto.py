import pytest

from src.api.dto.callback_request_dto import validate_callback_request
from src.errors.http_error import HttpError


def test_callback_validation_accepts_gateway_payload() -> None:
    validate_callback_request(
        {"transaction_id": "txn-1", "gateway": "razorpay", "status": "success"}
    )


def test_callback_validation_accepts_gateway_specific_payload_shape() -> None:
    validate_callback_request({"txnid": "ORD-1", "hash": "abc", "status": "SUCCESS"})


def test_callback_validation_rejects_unknown_gateway() -> None:
    with pytest.raises(HttpError) as error:
        validate_callback_request(
            {"transaction_id": "txn-1", "gateway": "unknown", "status": "success"}
        )

    assert error.value.status_code == 400
    assert str(error.value) == "Unsupported gateway in callback payload"


def test_callback_validation_rejects_missing_identifiers() -> None:
    with pytest.raises(HttpError) as error:
        validate_callback_request({"gateway": "razorpay", "status": "success"})

    assert error.value.status_code == 400
    assert str(error.value) == "Callback must include order_id or transaction_id"


def test_callback_validation_rejects_missing_status() -> None:
    with pytest.raises(HttpError) as error:
        validate_callback_request({"gateway": "razorpay", "transaction_id": "txn-1"})

    assert error.value.status_code == 400
    assert str(error.value) == "Callback must include a valid status"
