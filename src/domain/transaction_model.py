from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

# pending -> sucess/cancelled/decline/failed -> settled/refunded
class TransactionStatus:
    PENDING = "pending"
    SUCCESS = "success"
    SETTLED = "settled"
    FAILURE = "failure"
    DECLINED = "declined"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


def utc_now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass
class Transaction:
    id: str
    order_id: str
    amount: float
    payment_instrument: dict[str, Any]
    gateway: str
    gateway_reference: str | None = None
    status: str = TransactionStatus.PENDING
    failure_reason: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "transaction_id": self.id,
            "order_id": self.order_id,
            "amount": self.amount,
            "payment_instrument": self.payment_instrument,
            "gateway": self.gateway,
            "gateway_reference": self.gateway_reference,
            "status": self.status,
            "failure_reason": self.failure_reason,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
