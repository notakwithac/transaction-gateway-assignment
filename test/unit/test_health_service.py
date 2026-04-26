from datetime import datetime, timedelta, timezone

from src.repositories.inmemory_repository import InMemoryRepository
from src.services.health_service import HealthService

gateways = [{"name": "razorpay", "weight": 100, "enabled": True}]


def test_health_service_marks_gateway_unhealthy_below_threshold() -> None:
    repository = InMemoryRepository(gateways)
    health = HealthService(
        repository,
        {
            "success_threshold": 0.9,
            "health_window_minutes": 15,
            "unhealthy_duration_minutes": 30,
            "min_sample_size": 3,
        },
    )

    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    health.record_callback_result("razorpay", True, now)
    health.record_callback_result("razorpay", False, now + timedelta(seconds=1))
    state = health.record_callback_result("razorpay", False, now + timedelta(seconds=2))

    assert state["status"] == "unhealthy"
    assert state["unhealthy_until"]


def test_health_service_auto_recovers_after_cooldown() -> None:
    repository = InMemoryRepository(gateways)
    health = HealthService(
        repository,
        {
            "success_threshold": 0.95,
            "health_window_minutes": 15,
            "unhealthy_duration_minutes": 30,
            "min_sample_size": 2,
        },
    )

    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    health.record_callback_result("razorpay", False, now)
    health.record_callback_result("razorpay", False, now + timedelta(seconds=1))

    assert health.is_gateway_healthy("razorpay", now + timedelta(minutes=5)) is False
    assert health.is_gateway_healthy("razorpay", now + timedelta(minutes=31)) is True
