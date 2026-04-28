from __future__ import annotations

import json
import os

from src.domain.gateway_model import GatewayName


def _parse_gateway_weights(raw: str | None) -> list[dict]:
    if not raw:
        return [
            {"name": GatewayName.RAZORPAY, "weight": 50, "enabled": True},
            {"name": GatewayName.PAYU, "weight": 30, "enabled": True},
            {"name": GatewayName.CASHFREE, "weight": 20, "enabled": True},
        ]
    parsed = json.loads(raw)
    return [
        {"name": name.lower(), "weight": float(weight), "enabled": True}
        for name, weight in parsed.items()
    ]


def get_gateway_config() -> list[dict]:
    return _parse_gateway_weights(os.getenv("GATEWAY_WEIGHTS"))


def get_routing_policy_config() -> dict:
    return {
        "success_threshold": float(os.getenv("SUCCESS_THRESHOLD", "0.9")),
        "health_window_minutes": int(os.getenv("HEALTH_WINDOW_MINUTES", "15")),
        "unhealthy_duration_minutes": int(os.getenv("UNHEALTHY_DURATION_MINUTES", "30")),
        "min_sample_size": int(os.getenv("MIN_SAMPLE_SIZE", "20")),
    }


def get_callback_auth_config() -> dict:
    return {
        GatewayName.RAZORPAY: os.getenv("RAZORPAY_CALLBACK_SECRET", "razorpay-secret"),
        GatewayName.PAYU: os.getenv("PAYU_CALLBACK_SECRET", "payu-secret"),
        GatewayName.CASHFREE: os.getenv("CASHFREE_CALLBACK_SECRET", "cashfree-secret"),
    }


def get_health_check_config() -> dict:
    raw_success_rates = os.getenv("GATEWAY_HEALTH_CHECK_SUCCESS_RATES")
    raw_payment_success_rates = os.getenv("GATEWAY_PAYMENT_SUCCESS_RATES")
    success_rates = {
        GatewayName.RAZORPAY: 1.0,
        GatewayName.PAYU: 1.0,
        GatewayName.CASHFREE: 1.0,
    }
    if raw_success_rates:
        parsed = json.loads(raw_success_rates)
        for key, value in parsed.items():
            success_rates[key.lower()] = float(value)

    payment_success_rates = {
        GatewayName.RAZORPAY: 1.0,
        GatewayName.PAYU: 1.0,
        GatewayName.CASHFREE: 1.0,
    }
    if raw_payment_success_rates:
        parsed = json.loads(raw_payment_success_rates)
        for key, value in parsed.items():
            payment_success_rates[key.lower()] = float(value)

    return {
        "enabled": os.getenv("ENABLE_GATEWAY_HEALTH_CHECKS", "true").lower() == "true",
        "interval_seconds": int(os.getenv("GATEWAY_HEALTH_CHECK_INTERVAL_SECONDS", "30")),
        "success_rates": success_rates,
        "payment_success_rates": payment_success_rates,
    }
