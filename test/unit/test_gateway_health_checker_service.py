from datetime import datetime, timedelta, timezone

from src.repositories.inmemory_repository import InMemoryRepository
from src.services.gateway_health_checker_service import GatewayHealthCheckerService
from src.services.health_service import HealthService


class SequenceAdapter:
    def __init__(self, results: list[bool]) -> None:
        self.results = results

    def health_check(self) -> bool:
        return self.results.pop(0)


def test_health_checker_marks_gateway_unhealthy_when_success_rate_drops_below_90() -> None:
    repository = InMemoryRepository([{"name": "razorpay", "weight": 100, "enabled": True}])
    health = HealthService(
        repository,
        {
            "success_threshold": 0.9,
            "health_window_minutes": 15,
            "unhealthy_duration_minutes": 30,
            "min_sample_size": 10,
        },
    )
    checker = GatewayHealthCheckerService(
        repository,
        health,
        {"razorpay": SequenceAdapter([True] * 8 + [False, False])},
        interval_seconds=1,
    )

    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for second in range(10):
        checker.run_cycle(now + timedelta(seconds=second))

    state = repository.get_gateway_health("razorpay")
    assert state is not None
    assert state.status == "unhealthy"
    assert state.unhealthy_until is not None


def test_health_checker_keeps_gateway_healthy_on_failed_probe_before_min_samples() -> None:
    repository = InMemoryRepository(
        [
            {"name": "razorpay", "weight": 50, "enabled": True},
            {"name": "payu", "weight": 50, "enabled": True},
        ]
    )
    health = HealthService(
        repository,
        {
            "success_threshold": 0.9,
            "health_window_minutes": 15,
            "unhealthy_duration_minutes": 30,
            "min_sample_size": 20,
        },
    )
    checker = GatewayHealthCheckerService(
        repository,
        health,
        {"razorpay": SequenceAdapter([False]), "payu": SequenceAdapter([True])},
        interval_seconds=1,
    )

    checker.run_cycle(datetime(2026, 1, 1, tzinfo=timezone.utc))

    razorpay_state = repository.get_gateway_health("razorpay")
    payu_state = repository.get_gateway_health("payu")
    assert razorpay_state is not None
    assert razorpay_state.status == "healthy"
    assert razorpay_state.unhealthy_until is None
    assert payu_state is not None
    assert payu_state.status == "healthy"


def test_health_checker_ignores_disabled_gateways() -> None:
    repository = InMemoryRepository([{"name": "razorpay", "weight": 100, "enabled": False}])
    health = HealthService(
        repository,
        {
            "success_threshold": 0.9,
            "health_window_minutes": 15,
            "unhealthy_duration_minutes": 30,
            "min_sample_size": 1,
        },
    )
    checker = GatewayHealthCheckerService(
        repository,
        health,
        {"razorpay": SequenceAdapter([False])},
        interval_seconds=1,
    )

    checker.run_cycle(datetime(2026, 1, 1, tzinfo=timezone.utc))

    state = repository.get_gateway_health("razorpay")
    assert state is not None
    assert state.events == []
    assert state.status == "healthy"
