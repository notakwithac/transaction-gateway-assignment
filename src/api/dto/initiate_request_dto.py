from src.errors.http_error import HttpError


def validate_initiate_request(payload: dict) -> None:
    if not payload or not isinstance(payload, dict):
        raise HttpError(400, "Payload must be a valid JSON object")
    if not payload.get("order_id") or not isinstance(payload["order_id"], str):
        raise HttpError(400, "order_id is required")
    if (
        not isinstance(payload.get("amount"), (int, float))
        or payload["amount"] <= 0
    ):
        raise HttpError(400, "amount must be a positive number")
    if not payload.get("payment_instrument") or not isinstance(payload["payment_instrument"], dict):
        raise HttpError(400, "payment_instrument is required")
