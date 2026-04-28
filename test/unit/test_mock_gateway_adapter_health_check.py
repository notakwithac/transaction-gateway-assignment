from src.config.gateway_config import get_health_check_config
from src.gateways.razorpay_mock_adapter import RazorpayMockAdapter


class StaticRandom:
    def __init__(self, value: float) -> None:
        self.value = value

    def next(self) -> float:
        return self.value


def test_health_check_fails_when_random_exceeds_success_rate() -> None:
    adapter = RazorpayMockAdapter(health_check_success_rate=0.2, random_provider=StaticRandom(0.8))

    assert adapter.health_check() is False


def test_health_check_config_parses_gateway_success_rates(monkeypatch) -> None:
    monkeypatch.setenv("GATEWAY_HEALTH_CHECK_SUCCESS_RATES", '{"razorpay": 0.5, "payu": 1.0}')

    config = get_health_check_config()

    assert config["success_rates"]["razorpay"] == 0.5
    assert config["success_rates"]["payu"] == 1.0
    assert config["success_rates"]["cashfree"] == 1.0


def test_payment_call_fails_when_random_exceeds_success_rate() -> None:
    adapter = RazorpayMockAdapter(
        payment_success_rate=0.2,
        random_provider=StaticRandom(0.8),
    )

    response = adapter.initiate_payment(type("Transaction", (), {"id": "txn-1"})())

    assert response["acknowledged"] is False
    assert response["status"] == "failed"


def test_health_check_config_parses_gateway_payment_success_rates(monkeypatch) -> None:
    monkeypatch.setenv(
        "GATEWAY_PAYMENT_SUCCESS_RATES", '{"razorpay": 0.0, "payu": 0.8}'
    )

    config = get_health_check_config()

    assert config["payment_success_rates"]["razorpay"] == 0.0
    assert config["payment_success_rates"]["payu"] == 0.8
    assert config["payment_success_rates"]["cashfree"] == 1.0
