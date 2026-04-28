from __future__ import annotations

from datetime import datetime, timezone

from src.errors.http_error import HttpError
from src.utils.logger import logger


class RoutingService:
    def __init__(self, repository, health_service, random_provider) -> None:
        self.repository = repository
        self.health_service = health_service
        self.random_provider = random_provider

    def pick_gateway(
        self,
        now: datetime | None = None,
        excluded_gateways: set[str] | None = None,
    ) -> str:
        now = now or datetime.now(tz=timezone.utc)
        excluded_gateways = excluded_gateways or set()
        gateways = []
        for gateway in self.repository.get_gateway_configs():
            if not gateway["enabled"]:
                continue
            if gateway["name"] in excluded_gateways:
                continue
            if self.health_service.is_gateway_healthy(gateway["name"], now):
                gateways.append(gateway)
                continue

            health = self.repository.get_gateway_health(gateway["name"])
            logger.warn(
                "gateway_excluded_from_routing",
                {
                    "gateway": gateway["name"],
                    "health_status": health.status if health else None,
                    "unhealthy_until": health.unhealthy_until if health else None,
                    "reason": "circuit_breaker_open",
                },
            )

        if not gateways:
            logger.warn("gateway_selection_failed", {"reason": "no_eligible_gateway"})
            raise HttpError(503, "No eligible payment gateway available")

        total_weight = sum(gateway["weight"] for gateway in gateways)
        cursor = self.random_provider.next() * total_weight

        for gateway in gateways:
            cursor -= gateway["weight"]
            if cursor <= 0:
                logger.info(
                    "gateway_selected",
                    {
                        "gateway": gateway["name"],
                        "decision_reason": "weighted_random",
                        "eligible_gateways": [item["name"] for item in gateways],
                    },
                )
                return gateway["name"]

        fallback = gateways[-1]["name"]
        logger.warn("gateway_selected_fallback", {"gateway": fallback})
        return fallback
