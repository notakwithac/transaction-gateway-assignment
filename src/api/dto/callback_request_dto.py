from src.errors.http_error import HttpError


def validate_callback_request(payload: dict) -> None:
    if not payload or not isinstance(payload, dict):
        raise HttpError(400, "Payload must be a valid JSON object")
