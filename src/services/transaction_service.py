from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from src.domain.transaction_model import Transaction, TransactionStatus
from src.errors.http_error import HttpError
from src.utils.logger import logger


def _to_iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _request_hash(payload: dict) -> str:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def _gateway_response_for_replay(transaction: Transaction) -> dict:
    return {
        "acknowledged": True,
        "gateway": transaction.gateway,
        "gateway_reference": transaction.gateway_reference,
        "status": "accepted",
    }


def _is_gateway_response_accepted(response: dict) -> bool:
    return response.get("acknowledged") is True and response.get("status") in {
        "accepted",
        "pending",
        "success",
    }


def _gateway_failure_reason(response: dict | None = None, error: Exception | None = None) -> str:
    if error is not None:
        return str(error)
    if response is None:
        return "gateway_adapter_missing"
    return response.get("reason") or response.get("error") or "gateway_payment_failed"


class TransactionService:
    def __init__(
        self,
        repository,
        routing_service,
        health_service,
        callback_normalizer,
        callback_authenticator,
        gateway_adapters,
    ) -> None:
        self.repository = repository
        self.routing_service = routing_service
        self.health_service = health_service
        self.callback_normalizer = callback_normalizer
        self.callback_authenticator = callback_authenticator
        self.gateway_adapters = gateway_adapters

    def initiate(self, payload: dict, idempotency_key: str | None = None) -> dict:
        if idempotency_key:
            existing = self.repository.find_idempotency_record(idempotency_key)
            if existing:
                if existing["request_hash"] != _request_hash(payload):
                    raise HttpError(409, "Idempotency key already used with different payload")
                existing_transaction = self.repository.find_transaction_by_id(
                    existing["transaction_id"]
                )
                if existing_transaction is None:
                    raise HttpError(500, "Idempotency record is in inconsistent state")
                return {
                    "transaction": existing_transaction.to_dict(),
                    "gateway_response": _gateway_response_for_replay(existing_transaction),
                    "idempotent_replay": True,
                }

        attempted_gateways: set[str] = set()
        failed_attempts: list[dict] = []

        while True:
            try:
                gateway = self.routing_service.pick_gateway(excluded_gateways=attempted_gateways)
            except HttpError as error:
                if failed_attempts and error.status_code == 503:
                    raise HttpError(
                        503,
                        "No payment gateway accepted the transaction",
                        {"failed_attempts": failed_attempts},
                    ) from error
                raise

            attempted_gateways.add(gateway)
            transaction = Transaction(
                id=str(uuid.uuid4()),
                order_id=payload["order_id"],
                amount=payload["amount"],
                payment_instrument=payload["payment_instrument"],
                gateway=gateway,
                status=TransactionStatus.PENDING,
            )

            self.repository.create_transaction(transaction)
            adapter = self.gateway_adapters.get(gateway)
            adapter_response = None
            error = None
            if adapter is None:
                is_accepted = False
            else:
                try:
                    adapter_response = adapter.initiate_payment(transaction)
                    is_accepted = _is_gateway_response_accepted(adapter_response)
                except Exception as caught_error:  # pylint: disable=broad-exception-caught
                    error = caught_error
                    is_accepted = False

            if not is_accepted:
                failure_reason = _gateway_failure_reason(adapter_response, error)
                transaction.status = TransactionStatus.FAILURE
                transaction.failure_reason = failure_reason
                transaction.updated_at = _to_iso(datetime.now(tz=timezone.utc))
                self.repository.update_transaction(transaction)
                self.health_service.record_callback_result(gateway, False)
                failed_attempts.append(
                    {
                        "gateway": gateway,
                        "transaction_id": transaction.id,
                        "reason": failure_reason,
                    }
                )
                logger.warn(
                    "gateway_initiation_failed",
                    {
                        "order_id": transaction.order_id,
                        "transaction_id": transaction.id,
                        "gateway": gateway,
                        "reason": failure_reason,
                    },
                )
                continue

            transaction.gateway_reference = adapter_response.get("gateway_reference")
            if idempotency_key:
                self.repository.create_idempotency_record(
                    idempotency_key, transaction.id, _request_hash(payload)
                )

            logger.info(
                "transaction_initiated",
                {
                    "order_id": transaction.order_id,
                    "transaction_id": transaction.id,
                    "gateway": gateway,
                    "gateway_reference": transaction.gateway_reference,
                    "status": transaction.status,
                },
            )

            return {
                "transaction": transaction.to_dict(),
                "gateway_response": adapter_response,
                "idempotent_replay": False,
                "failed_attempts": failed_attempts,
            }

    def process_callback(self, payload: dict, callback_signature: str | None = None) -> dict:
        normalized = self.callback_normalizer.normalize(payload)
        self.callback_authenticator.verify(normalized["gateway"], payload, callback_signature)
        logger.info(
            "callback_normalized",
            {
                "gateway": normalized["gateway"],
                "order_id": normalized.get("order_id"),
                "transaction_id": normalized.get("id"),
                "status": normalized["status"],
            },
        )

        target_transaction = None
        if normalized.get("id"):
            target_transaction = self.repository.find_transaction_by_id(normalized["id"])
        if target_transaction is None and normalized.get("order_id"):
            target_transaction = self.repository.find_latest_pending_by_order_and_gateway(
                normalized["order_id"], normalized["gateway"]
            )

        if target_transaction is None:
            raise HttpError(404, "No matching transaction found for callback")

        if target_transaction.status != TransactionStatus.PENDING:
            logger.warn(
                "callback_deduplicated",
                {
                    "transaction_id": target_transaction.id,
                    "current_status": target_transaction.status,
                },
            )
            return {"transaction": target_transaction.to_dict(), "deduplicated": True}

        target_transaction.status = (
            TransactionStatus.SUCCESS
            if normalized["status"] == "success"
            else TransactionStatus.FAILURE
        )
        target_transaction.failure_reason = normalized.get("reason")
        target_transaction.updated_at = _to_iso(datetime.now(tz=timezone.utc))
        self.repository.update_transaction(target_transaction)

        health = self.health_service.record_callback_result(
            normalized["gateway"], normalized["status"] == "success"
        )
        logger.info(
            "transaction_updated_from_callback",
            {
                "transaction_id": target_transaction.id,
                "order_id": target_transaction.order_id,
                "gateway": target_transaction.gateway,
                "status": target_transaction.status,
                "health_status": health.get("status") if health else None,
            },
        )

        return {
            "transaction": target_transaction.to_dict(),
            "gateway_health": health,
            "deduplicated": False,
        }
