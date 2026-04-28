from __future__ import annotations

from json import JSONDecodeError

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.api.transactions_controller import TransactionsController
from src.config.gateway_config import (
    get_callback_auth_config,
    get_gateway_config,
    get_routing_policy_config,
)
from src.gateways.cashfree_mock_adapter import CashfreeMockAdapter
from src.gateways.payu_mock_adapter import PayuMockAdapter
from src.gateways.razorpay_mock_adapter import RazorpayMockAdapter
from src.repositories.inmemory_repository import InMemoryRepository
from src.services.callback_authenticator_service import CallbackAuthenticatorService
from src.services.callback_normalizer_service import CallbackNormalizerService
from src.services.health_service import HealthService
from src.services.routing_service import RoutingService
from src.services.transaction_service import TransactionService
from src.utils.random import RandomProvider


def create_app(dependencies: dict | None = None) -> FastAPI:
    dependencies = dependencies or {}
    gateway_config = dependencies.get("gateway_config") or get_gateway_config()
    repository = dependencies.get("repository") or InMemoryRepository(gateway_config)
    health_service = dependencies.get("health_service") or HealthService(
        repository, get_routing_policy_config()
    )
    random_provider = dependencies.get("random_provider") or RandomProvider()
    routing_service = dependencies.get("routing_service") or RoutingService(
        repository, health_service, random_provider
    )
    callback_normalizer = dependencies.get("callback_normalizer") or CallbackNormalizerService()
    callback_authenticator = dependencies.get("callback_authenticator") or CallbackAuthenticatorService(
        get_callback_auth_config()
    )

    gateway_adapters = dependencies.get("gateway_adapters") or {
        "razorpay": RazorpayMockAdapter(),
        "payu": PayuMockAdapter(),
        "cashfree": CashfreeMockAdapter(),
    }

    transaction_service = dependencies.get("transaction_service") or TransactionService(
        repository,
        routing_service,
        health_service,
        callback_normalizer,
        callback_authenticator,
        gateway_adapters,
    )
    controller = dependencies.get("controller") or TransactionsController(transaction_service)

    app = FastAPI()

    @app.post("/transactions/initiate")
    async def initiate(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except JSONDecodeError:
            return JSONResponse(status_code=400, content={"error": "Invalid JSON payload"})
        request_id = request.headers.get("x-request-id")
        idempotency_key = request.headers.get("x-idempotency-key")
        status_code, body = controller.initiate(payload, request_id, idempotency_key)
        return JSONResponse(status_code=status_code, content=body)

    @app.post("/transactions/callback")
    async def callback(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except JSONDecodeError:
            return JSONResponse(status_code=400, content={"error": "Invalid JSON payload"})
        request_id = request.headers.get("x-request-id")
        callback_signature = request.headers.get("x-callback-signature")
        status_code, body = controller.callback(payload, request_id, callback_signature)
        return JSONResponse(status_code=status_code, content=body)

    @app.get("/health")
    def health() -> JSONResponse:
        return JSONResponse(status_code=200, content=controller.health())

    @app.get("/{_:path}")
    def fallback() -> JSONResponse:
        return JSONResponse(status_code=404, content={"error": "Route not found"})

    return app
