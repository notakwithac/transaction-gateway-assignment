from __future__ import annotations

from datetime import datetime

from src.domain.gateway_health_model import GatewayHealthState
from src.domain.gateway_model import GatewayStatus
from src.domain.transaction_model import Transaction


class InMemoryRepository:
    def __init__(self, gateway_configs: list[dict]) -> None:
        self.transactions: list[Transaction] = []
        self.gateway_configs = gateway_configs
        self.idempotency_records: dict[str, dict] = {}
        self.gateway_health: dict[str, GatewayHealthState] = {}
        for gateway in gateway_configs:
            self.gateway_health[gateway["name"]] = GatewayHealthState(
                gateway=gateway["name"], status=GatewayStatus.HEALTHY, events=[]
            )

    def create_transaction(self, transaction: Transaction) -> Transaction:
        self.transactions.append(transaction)
        return transaction

    def update_transaction(self, updated: Transaction) -> Transaction | None:
        for index, tx in enumerate(self.transactions):
            if tx.id == updated.id:
                self.transactions[index] = updated
                return updated
        return None

    def find_transaction_by_id(self, transaction_id: str) -> Transaction | None:
        for tx in self.transactions:
            if tx.id == transaction_id:
                return tx
        return None

    def find_idempotency_record(self, key: str) -> dict | None:
        return self.idempotency_records.get(key)

    def create_idempotency_record(self, key: str, transaction_id: str, request_hash: str) -> dict:
        record = {
            "key": key,
            "transaction_id": transaction_id,
            "request_hash": request_hash,
        }
        self.idempotency_records[key] = record
        return record

    def find_latest_pending_by_order_and_gateway(
        self, order_id: str, gateway: str
    ) -> Transaction | None:
        candidates = [
            tx
            for tx in self.transactions
            if tx.order_id == order_id and tx.gateway == gateway and tx.status == "pending"
        ]
        candidates.sort(key=lambda item: datetime.fromisoformat(item.created_at.replace("Z", "+00:00")), reverse=True)
        return candidates[0] if candidates else None

    def get_gateway_configs(self) -> list[dict]:
        return self.gateway_configs

    def get_gateway_health(self, gateway: str) -> GatewayHealthState | None:
        return self.gateway_health.get(gateway)

    def update_gateway_health(self, gateway: str, state: GatewayHealthState) -> GatewayHealthState:
        self.gateway_health[gateway] = state
        return state
