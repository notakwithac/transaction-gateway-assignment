from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.domain.gateway_model import GatewayStatus


@dataclass
class GatewayHealthState:
    gateway: str
    status: str = GatewayStatus.HEALTHY
    unhealthy_until: str | None = None
    events: list[dict[str, Any]] = field(default_factory=list)
