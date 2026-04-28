from __future__ import annotations

import uuid

from src.api.dto.callback_request_dto import validate_callback_request
from src.api.dto.initiate_request_dto import validate_initiate_request
from src.errors.http_error import HttpError
from src.utils.logger import logger


class TransactionsController:
    def __init__(self, transaction_service) -> None:
        self.transaction_service = transaction_service

    def initiate(
        self,
        payload: dict,
        request_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> tuple[int, dict]:
        request_id = request_id or str(uuid.uuid4())
        try:
            validate_initiate_request(payload)
            result = self.transaction_service.initiate(payload, idempotency_key)
            logger.info(
                "initiate_request_processed",
                {
                    "request_id": request_id,
                    "idempotency_key": idempotency_key,
                    "order_id": payload["order_id"],
                    "transaction_id": result["transaction"]["transaction_id"],
                    "gateway": result["transaction"]["gateway"],
                },
            )
            return 201, result
        except Exception as error:
            return self.handle_error(error, request_id)

    def callback(
        self,
        payload: dict,
        request_id: str | None = None,
        callback_signature: str | None = None,
    ) -> tuple[int, dict]:
        request_id = request_id or str(uuid.uuid4())
        try:
            validate_callback_request(payload)
            result = self.transaction_service.process_callback(payload, callback_signature)
            logger.info(
                "callback_request_processed",
                {
                    "request_id": request_id,
                    "transaction_id": result["transaction"]["transaction_id"],
                    "gateway": result["transaction"]["gateway"],
                    "status": result["transaction"]["status"],
                },
            )
            return 200, result
        except Exception as error:
            return self.handle_error(error, request_id)

    def health(self) -> dict:
        return {"status": "ok"}

    def handle_error(self, error: Exception, request_id: str) -> tuple[int, dict]:
        logger.error("request_failed", {"request_id": request_id, "error": str(error)})
        if isinstance(error, HttpError):
            return error.status_code, {"error": str(error), "details": error.details}
        return 500, {"error": "Internal server error"}
