from datetime import datetime, timedelta, timezone

import pytest

from src.errors.http_error import HttpError
from src.repositories.inmemory_repository import InMemoryRepository
from src.services.health_service import HealthService
from src.services.routing_service import RoutingService


class StaticRandom:
    def __init__(self, value: float) -> None:
        self.value = value

    def next(self) -> float:
        return self.value


gateways = [
    {"name": "razorpay", "weight": 50, "enabled": True},
    {"name": "payu", "weight": 30, "enabled": True},
    {"name": "cashfree", "weight": 20, "enabled": True},
]

policy = {
    "success_threshold": 0.9,
    "health_window_minutes": 15,
    "unhealthy_duration_minutes": 30,
    "min_sample_size": 2,
}


def test_routing_picks_gateway_by_weighted_random_cursor() -> None:
    repository = InMemoryRepository(gateways)
    health = HealthService(repository, policy)
    routing_a = RoutingService(repository, health, StaticRandom(0.1))
    routing_b = RoutingService(repository, health, StaticRandom(0.7))
    routing_c = RoutingService(repository, health, StaticRandom(0.95))

    assert routing_a.pick_gateway() == "razorpay"
    assert routing_b.pick_gateway() == "payu"
    assert routing_c.pick_gateway() == "cashfree"


def test_routing_excludes_unhealthy_gateways() -> None:
    repository = InMemoryRepository(gateways)
    health = HealthService(repository, policy)
    routing = RoutingService(repository, health, StaticRandom(0.95))

    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    health.record_callback_result("cashfree", False, now)
    health.record_callback_result("cashfree", False, now + timedelta(seconds=1))

    assert routing.pick_gateway(now + timedelta(seconds=2)) == "payu"


def test_routing_fails_when_all_gateways_are_unhealthy() -> None:
    repository = InMemoryRepository(gateways)
    health = HealthService(repository, policy)
    routing = RoutingService(repository, health, StaticRandom(0.1))

    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for gateway in gateways:
        health.record_callback_result(gateway["name"], False, now)
        health.record_callback_result(gateway["name"], False, now + timedelta(seconds=1))

    with pytest.raises(HttpError) as error:
        routing.pick_gateway(now + timedelta(seconds=2))

    assert error.value.status_code == 503
    assert str(error.value) == "No eligible payment gateway available"
