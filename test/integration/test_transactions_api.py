from __future__ import annotations

from fastapi.testclient import TestClient

from src.app import create_app
from src.repositories.inmemory_repository import InMemoryRepository
from src.services.callback_authenticator_service import compute_callback_signature


class StaticRandom:
    def __init__(self, value: float) -> None:
        self.value = value

    def next(self) -> float:
        return self.value


def start_client(dependencies: dict | None = None) -> TestClient:
    merged_dependencies = {"health_check_config": {"enabled": False, "interval_seconds": 30}}
    if dependencies:
        merged_dependencies.update(dependencies)
    app = create_app(merged_dependencies)
    return TestClient(app)


def callback_headers(gateway: str, payload: dict) -> dict:
    secrets = {
        "razorpay": "razorpay-secret",
        "payu": "payu-secret",
        "cashfree": "cashfree-secret",
    }
    signature = compute_callback_signature(payload, secrets[gateway])
    return {"x-callback-signature": signature}


def test_initiate_transaction_and_process_success_callback() -> None:
    client = start_client()

    initiate_response = client.post(
        "/transactions/initiate",
        json={
            "order_id": "ORD123",
            "amount": 499,
            "payment_instrument": {"type": "card", "card_number": "****", "expiry": "12/29"},
        },
    )

    assert initiate_response.status_code == 201
    initiated = initiate_response.json()
    assert initiated["transaction"]["status"] == "pending"
    assert (
        initiated["transaction"]["gateway_reference"]
        == initiated["gateway_response"]["gateway_reference"]
    )

    callback_response = client.post(
        "/transactions/callback",
        json={
            "transaction_id": initiated["transaction"]["transaction_id"],
            "gateway": initiated["transaction"]["gateway"],
            "status": "success",
        },
        headers=callback_headers(
            initiated["transaction"]["gateway"],
            {
                "transaction_id": initiated["transaction"]["transaction_id"],
                "gateway": initiated["transaction"]["gateway"],
                "status": "success",
            },
        ),
    )

    assert callback_response.status_code == 200
    callback_data = callback_response.json()
    assert callback_data["transaction"]["status"] == "success"
    assert callback_data["deduplicated"] is False


def test_duplicate_callback_is_idempotently_deduplicated() -> None:
    client = start_client()

    initiate_response = client.post(
        "/transactions/initiate",
        json={
            "order_id": "ORDDUP",
            "amount": 199,
            "payment_instrument": {"type": "card", "card_number": "****", "expiry": "12/29"},
        },
    )
    initiated = initiate_response.json()

    payload = {
        "transaction_id": initiated["transaction"]["transaction_id"],
        "gateway": initiated["transaction"]["gateway"],
        "status": "failure",
        "reason": "Customer Cancelled",
    }

    headers = callback_headers(initiated["transaction"]["gateway"], payload)
    first = client.post("/transactions/callback", json=payload, headers=headers)
    assert first.status_code == 200

    second = client.post("/transactions/callback", json=payload, headers=headers)
    assert second.status_code == 200
    out = second.json()
    assert out["deduplicated"] is True
    assert out["transaction"]["status"] == "failure"


def test_callback_by_order_id_updates_latest_pending_attempt() -> None:
    gateway_config = [{"name": "razorpay", "weight": 100, "enabled": True}]
    repository = InMemoryRepository(gateway_config)
    client = start_client(
        {
            "repository": repository,
            "random_provider": StaticRandom(0.1),
        }
    )

    first = client.post(
        "/transactions/initiate",
        json={
            "order_id": "ORD-RETRY",
            "amount": 499,
            "payment_instrument": {"type": "card", "card_number": "****", "expiry": "12/29"},
        },
    ).json()
    second = client.post(
        "/transactions/initiate",
        json={
            "order_id": "ORD-RETRY",
            "amount": 499,
            "payment_instrument": {"type": "card", "card_number": "****", "expiry": "12/29"},
        },
    ).json()

    callback = client.post(
        "/transactions/callback",
        json={
            "order_id": "ORD-RETRY",
            "gateway": "razorpay",
            "status": "success",
        },
        headers=callback_headers(
            "razorpay",
            {
                "order_id": "ORD-RETRY",
                "gateway": "razorpay",
                "status": "success",
            },
        ),
    )

    assert callback.status_code == 200
    out = callback.json()
    assert out["transaction"]["transaction_id"] == second["transaction"]["transaction_id"]
    assert out["transaction"]["status"] == "success"
    assert repository.find_transaction_by_id(first["transaction"]["transaction_id"]).status == "pending"


def test_supports_payu_callback_payload_shape() -> None:
    gateway_config = [{"name": "payu", "weight": 100, "enabled": True}]
    repository = InMemoryRepository(gateway_config)
    client = start_client({"repository": repository, "random_provider": StaticRandom(0.1)})

    initiated = client.post(
        "/transactions/initiate",
        json={
            "order_id": "ORD-PAYU",
            "amount": 199,
            "payment_instrument": {"type": "upi", "vpa": "u@upi"},
        },
    ).json()

    payu_payload = {
        "txnid": "ORD-PAYU",
        "status": "SUCCESS",
        "error_Message": None,
    }
    payu_payload["hash"] = compute_callback_signature(payu_payload, "payu-secret")

    callback = client.post(
        "/transactions/callback",
        json=payu_payload,
    )

    assert callback.status_code == 200
    out = callback.json()
    assert out["transaction"]["transaction_id"] == initiated["transaction"]["transaction_id"]
    assert out["transaction"]["status"] == "success"


def test_initiate_rejects_invalid_json_payload() -> None:
    client = start_client()

    response = client.post(
        "/transactions/initiate",
        data='{"order_id": "ORD-JSON", "amount": 100',
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 400
    assert response.json() == {"error": "Invalid JSON payload"}


def test_initiate_rejects_missing_required_fields() -> None:
    client = start_client()

    response = client.post(
        "/transactions/initiate",
        json={
            "amount": 499,
            "payment_instrument": {"type": "card", "card_number": "****", "expiry": "12/29"},
        },
    )

    assert response.status_code == 400
    assert response.json() == {"error": "order_id is required", "details": None}


def test_callback_rejects_unknown_payload_shape() -> None:
    client = start_client()

    response = client.post("/transactions/callback", json={"foo": "bar"})

    assert response.status_code == 400
    assert response.json() == {"error": "Unknown gateway callback payload", "details": None}


def test_callback_returns_not_found_when_transaction_missing() -> None:
    client = start_client()

    response = client.post(
        "/transactions/callback",
        json={
            "transaction_id": "txn-missing",
            "gateway": "razorpay",
            "status": "success",
        },
        headers=callback_headers(
            "razorpay",
            {
                "transaction_id": "txn-missing",
                "gateway": "razorpay",
                "status": "success",
            },
        ),
    )

    assert response.status_code == 404
    assert response.json() == {"error": "No matching transaction found for callback", "details": None}


def test_initiate_returns_503_when_no_eligible_gateway_available() -> None:
    client = start_client(
        {
            "gateway_config": [
                {"name": "razorpay", "weight": 100, "enabled": False},
            ]
        }
    )

    response = client.post(
        "/transactions/initiate",
        json={
            "order_id": "ORD-NOGW",
            "amount": 499,
            "payment_instrument": {"type": "card", "card_number": "****", "expiry": "12/29"},
        },
    )

    assert response.status_code == 503
    assert response.json() == {"error": "No eligible payment gateway available", "details": None}


def test_initiate_retries_next_gateway_when_gateway_call_fails() -> None:
    gateway_config = [
        {"name": "razorpay", "weight": 50, "enabled": True},
        {"name": "payu", "weight": 50, "enabled": True},
    ]
    repository = InMemoryRepository(gateway_config)
    client = start_client(
        {
            "gateway_config": gateway_config,
            "repository": repository,
            "random_provider": StaticRandom(0.1),
            "health_check_config": {
                "enabled": False,
                "interval_seconds": 30,
                "payment_success_rates": {"razorpay": 0.0, "payu": 1.0},
            },
        }
    )

    response = client.post(
        "/transactions/initiate",
        json={
            "order_id": "ORD-GW-RETRY",
            "amount": 499,
            "payment_instrument": {"type": "card", "card_number": "****", "expiry": "12/29"},
        },
    )

    body = response.json()
    assert response.status_code == 201
    assert body["transaction"]["gateway"] == "payu"
    assert body["failed_attempts"][0]["gateway"] == "razorpay"
    assert repository.transactions[0].gateway == "razorpay"
    assert repository.transactions[0].status == "failure"
    assert repository.transactions[1].gateway == "payu"
    assert repository.transactions[1].status == "pending"


def test_initiate_returns_503_when_gateway_calls_all_fail() -> None:
    gateway_config = [
        {"name": "razorpay", "weight": 50, "enabled": True},
        {"name": "payu", "weight": 50, "enabled": True},
    ]
    client = start_client(
        {
            "gateway_config": gateway_config,
            "random_provider": StaticRandom(0.1),
            "health_check_config": {
                "enabled": False,
                "interval_seconds": 30,
                "payment_success_rates": {"razorpay": 0.0, "payu": 0.0},
            },
        }
    )

    response = client.post(
        "/transactions/initiate",
        json={
            "order_id": "ORD-GW-FAIL",
            "amount": 499,
            "payment_instrument": {"type": "card", "card_number": "****", "expiry": "12/29"},
        },
    )

    body = response.json()
    assert response.status_code == 503
    assert body["error"] == "No payment gateway accepted the transaction"
    assert [item["gateway"] for item in body["details"]["failed_attempts"]] == [
        "razorpay",
        "payu",
    ]


def test_callback_rejects_missing_signature() -> None:
    client = start_client()

    response = client.post(
        "/transactions/callback",
        json={
            "transaction_id": "txn-missing",
            "gateway": "razorpay",
            "status": "success",
        },
    )

    assert response.status_code == 401
    assert response.json() == {"error": "Missing callback signature", "details": None}


def test_callback_rejects_invalid_signature() -> None:
    client = start_client()

    response = client.post(
        "/transactions/callback",
        json={
            "transaction_id": "txn-missing",
            "gateway": "razorpay",
            "status": "success",
        },
        headers={"x-callback-signature": "invalid"},
    )

    assert response.status_code == 401
    assert response.json() == {"error": "Invalid callback signature", "details": None}


def test_callback_accepts_gateway_specific_signature_header() -> None:
    client = start_client()

    initiated = client.post(
        "/transactions/initiate",
        json={
            "order_id": "ORD-HDR",
            "amount": 499,
            "payment_instrument": {"type": "card", "card_number": "****", "expiry": "12/29"},
        },
    ).json()

    payload = {
        "transaction_id": initiated["transaction"]["transaction_id"],
        "gateway": initiated["transaction"]["gateway"],
        "status": "success",
    }
    secrets = {"razorpay": "razorpay-secret", "payu": "payu-secret", "cashfree": "cashfree-secret"}
    signature = compute_callback_signature(payload, secrets[payload["gateway"]])

    response = client.post(
        "/transactions/callback",
        json=payload,
        headers={"x-razorpay-signature": signature},
    )

    assert response.status_code == 200
    assert response.json()["transaction"]["status"] == "success"
