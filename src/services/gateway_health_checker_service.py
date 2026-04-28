from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from src.utils.logger import logger


class GatewayHealthCheckerService:
    def __init__(
        self,
        repository,
        health_service,
        gateway_adapters: dict[str, object],
        interval_seconds: int = 30,
    ) -> None:
        self.repository = repository
        self.health_service = health_service
        self.gateway_adapters = gateway_adapters
        self.interval_seconds = max(1, interval_seconds)
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    def run_cycle(self, now: datetime | None = None) -> None:
        check_time = now or datetime.now(tz=timezone.utc)
        gateways = self.repository.get_gateway_configs()
        logger.info(
            "gateway_health_check_cycle_started",
            {
                "checked_at": check_time.isoformat().replace("+00:00", "Z"),
                "enabled_gateways": [
                    gateway["name"] for gateway in gateways if gateway.get("enabled")
                ],
            },
        )
        for gateway in gateways:
            if not gateway.get("enabled"):
                continue
            gateway_name = gateway["name"]
            adapter = self.gateway_adapters.get(gateway_name)
            if adapter is None:
                logger.warn(
                    "gateway_health_probe_missing_adapter",
                    {"gateway": gateway_name},
                )
                self.health_service.record_callback_result(gateway_name, False, check_time)
                continue

            is_healthy = False
            try:
                is_healthy = bool(adapter.health_check())
            except Exception as error:  # pylint: disable=broad-exception-caught
                logger.warn(
                    "gateway_health_probe_failed",
                    {"gateway": gateway_name, "error": str(error)},
                )

            if is_healthy:
                logger.info(
                    "gateway_health_probe_completed",
                    {"gateway": gateway_name, "probe_result": "up"},
                )
            else:
                logger.warn(
                    "gateway_health_probe_down",
                    {"gateway": gateway_name, "probe_result": "down"},
                )
            self.health_service.record_callback_result(gateway_name, is_healthy, check_time)

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._run_loop())
        logger.info(
            "gateway_health_checker_started",
            {"interval_seconds": self.interval_seconds},
        )

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            await self._task
            self._task = None
            logger.info("gateway_health_checker_stopped")

    async def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self.run_cycle()
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=self.interval_seconds)
            except asyncio.TimeoutError:
                continue
