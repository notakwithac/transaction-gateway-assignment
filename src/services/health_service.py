from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.domain.gateway_model import GatewayStatus
from src.utils.logger import logger
from src.utils.time_window import minutes_ago


def _from_iso(date_str: str) -> datetime:
    return datetime.fromisoformat(date_str.replace("Z", "+00:00"))


def _to_iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class HealthService:
    def __init__(self, repository, policy_config: dict) -> None:
        self.repository = repository
        self.policy = policy_config

    def is_gateway_healthy(self, gateway: str, now: datetime | None = None) -> bool:
        now = now or datetime.now(tz=timezone.utc)
        state = self.repository.get_gateway_health(gateway)
        if state is None:
            return False

        if state.status == GatewayStatus.UNHEALTHY and state.unhealthy_until:
            is_recovered = _from_iso(state.unhealthy_until) <= now
            if is_recovered:
                state.status = GatewayStatus.HEALTHY
                state.unhealthy_until = None
                self.repository.update_gateway_health(gateway, state)
                logger.info("gateway_auto_recovered", {"gateway": gateway})

        return state.status == GatewayStatus.HEALTHY

    def record_callback_result(
        self, gateway: str, is_success: bool, now: datetime | None = None
    ) -> dict | None:
        return self._record_health_sample(
            gateway, is_success, now, self.policy["min_sample_size"]
        )

    def record_health_probe(
        self, gateway: str, is_success: bool, now: datetime | None = None
    ) -> dict | None:
        return self._record_health_sample(
            gateway, is_success, now, self.policy["min_sample_size"]
        )

    def _record_health_sample(
        self,
        gateway: str,
        is_success: bool,
        now: datetime | None,
        min_sample_size: int,
    ) -> dict | None:
        now = now or datetime.now(tz=timezone.utc)
        state = self.repository.get_gateway_health(gateway)
        if state is None:
            return None

        previous_status = state.status
        cutoff = minutes_ago(now, self.policy["health_window_minutes"])
        next_events = [
            event for event in state.events if _from_iso(event["timestamp"]) >= cutoff
        ] + [{"timestamp": _to_iso(now), "success": is_success}]

        state.events = next_events
        total_count = len(next_events)
        success_count = len([event for event in next_events if event["success"]])
        failure_count = total_count - success_count
        success_rate = 1 if total_count == 0 else success_count / total_count

        if (
            total_count >= min_sample_size
            and success_rate < self.policy["success_threshold"]
        ):
            state.status = GatewayStatus.UNHEALTHY
            state.unhealthy_until = _to_iso(
                now + timedelta(minutes=self.policy["unhealthy_duration_minutes"])
            )
            if previous_status != GatewayStatus.UNHEALTHY:
                logger.warn(
                    "gateway_circuit_breaker_opened",
                    {
                        "gateway": gateway,
                        "success_rate": success_rate,
                        "success_threshold": self.policy["success_threshold"],
                        "total_count": total_count,
                        "success_count": success_count,
                        "failure_count": failure_count,
                        "min_sample_size": min_sample_size,
                        "unhealthy_until": state.unhealthy_until,
                    },
                )

        log_context = {
            "gateway": gateway,
            "probe_result": "up" if is_success else "down",
            "status": state.status,
            "success_rate": success_rate,
            "success_count": success_count,
            "failure_count": failure_count,
            "total_count": total_count,
            "success_threshold": self.policy["success_threshold"],
            "min_sample_size": min_sample_size,
            "unhealthy_until": state.unhealthy_until,
        }
        if is_success:
            logger.info("gateway_health_sample_recorded", log_context)
        else:
            logger.warn("gateway_health_sample_recorded", log_context)

        self.repository.update_gateway_health(gateway, state)
        return {
            "gateway": gateway,
            "status": state.status,
            "unhealthy_until": state.unhealthy_until,
            "success_rate": success_rate,
            "total_count": total_count,
            "success_count": success_count,
            "failure_count": failure_count,
        }
