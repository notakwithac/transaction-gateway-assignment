import pytest

from src.errors.http_error import HttpError
from src.repositories.inmemory_repository import InMemoryRepository
from src.services.transaction_service import TransactionService


class StaticRoutingService:
    def pick_gateway(self, *_, **__) -> str:
        return "razorpay"


class NoopHealthService:
    def record_callback_result(self, *_, **__):
        return None


class NoopCallbackNormalizer:
    pass


class NoopCallbackAuthenticator:
    pass


class CountingGatewayAdapter:
    def __init__(self) -> None:
        self.calls = 0

    def initiate_payment(self, transaction) -> dict:
        self.calls += 1
        return {
            "acknowledged": True,
            "gateway": "razorpay",
            "gateway_reference": f"razorpay_{transaction.id}",
            "status": "accepted",
        }


def test_initiate_replays_response_for_same_idempotency_key() -> None:
    repository = InMemoryRepository([{"name": "razorpay", "weight": 100, "enabled": True}])
    adapter = CountingGatewayAdapter()
    service = TransactionService(
        repository,
        StaticRoutingService(),
        NoopHealthService(),
        NoopCallbackNormalizer(),
        NoopCallbackAuthenticator(),
        {"razorpay": adapter},
    )
    payload = {
        "order_id": "ORD-IDEMP",
        "amount": 499,
        "payment_instrument": {"type": "card", "card_number": "****"},
    }

    first = service.initiate(payload, "idem-key-1")
    second = service.initiate(payload, "idem-key-1")

    assert first["idempotent_replay"] is False
    assert second["idempotent_replay"] is True
    assert first["transaction"]["transaction_id"] == second["transaction"]["transaction_id"]
    assert adapter.calls == 1


def test_initiate_rejects_reused_key_with_different_payload() -> None:
    repository = InMemoryRepository([{"name": "razorpay", "weight": 100, "enabled": True}])
    adapter = CountingGatewayAdapter()
    service = TransactionService(
        repository,
        StaticRoutingService(),
        NoopHealthService(),
        NoopCallbackNormalizer(),
        NoopCallbackAuthenticator(),
        {"razorpay": adapter},
    )

    service.initiate(
        {
            "order_id": "ORD-IDEMP",
            "amount": 499,
            "payment_instrument": {"type": "card", "card_number": "****"},
        },
        "idem-key-2",
    )

    with pytest.raises(HttpError) as error:
        service.initiate(
            {
                "order_id": "ORD-IDEMP",
                "amount": 999,
                "payment_instrument": {"type": "card", "card_number": "****"},
            },
            "idem-key-2",
        )

    assert error.value.status_code == 409
    assert str(error.value) == "Idempotency key already used with different payload"
