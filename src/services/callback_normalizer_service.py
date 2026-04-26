from src.errors.http_error import HttpError


class RazorpayCallbackMapper:
    def supports(self, payload: dict) -> bool:
        return payload.get("gateway") == "razorpay" or bool(payload.get("razorpay_signature"))

    def normalize(self, payload: dict) -> dict:
        return {
            "gateway": "razorpay",
            "order_id": payload.get("order_id") or payload.get("orderId"),
            "id": payload.get("id") or payload.get("transaction_id") or payload.get("transactionId"),
            "status": payload.get("status"),
            "reason": payload.get("reason"),
        }


class PayuCallbackMapper:
    def supports(self, payload: dict) -> bool:
        return payload.get("gateway") == "payu" or bool(payload.get("txnid")) or bool(payload.get("hash"))

    def normalize(self, payload: dict) -> dict:
        status = payload.get("status")
        if status not in ("success", "failure") and isinstance(status, str):
            status = status.lower()
        return {
            "gateway": "payu",
            "order_id": payload.get("order_id") or payload.get("txnid") or payload.get("orderId"),
            "id": payload.get("id") or payload.get("transaction_id") or payload.get("transactionId"),
            "status": status,
            "reason": payload.get("reason") or payload.get("error_Message"),
        }


class CashfreeCallbackMapper:
    def supports(self, payload: dict) -> bool:
        return (
            payload.get("gateway") == "cashfree"
            or bool(payload.get("cf_payment_id"))
            or bool(payload.get("payment_status"))
        )

    def normalize(self, payload: dict) -> dict:
        status = payload.get("status")
        if status is None:
            status = "success" if payload.get("payment_status") == "SUCCESS" else "failure"
        return {
            "gateway": "cashfree",
            "order_id": payload.get("order_id") or payload.get("orderId"),
            "id": payload.get("id") or payload.get("transaction_id") or payload.get("transactionId"),
            "status": status.lower() if isinstance(status, str) else status,
            "reason": payload.get("reason") or payload.get("payment_message"),
        }


class CallbackNormalizerService:
    def __init__(self) -> None:
        self.mappers = [RazorpayCallbackMapper(), PayuCallbackMapper(), CashfreeCallbackMapper()]

    def normalize(self, payload: dict) -> dict:
        mapper = next((item for item in self.mappers if item.supports(payload)), None)
        if mapper is None:
            raise HttpError(400, "Unknown gateway callback payload")

        normalized = mapper.normalize(payload)
        if (
            not normalized.get("gateway")
            or not normalized.get("status")
            or (not normalized.get("order_id") and not normalized.get("id"))
        ):
            raise HttpError(400, "Invalid callback payload")

        if normalized["status"] not in ["success", "failure"]:
            raise HttpError(400, "Callback status must be success or failure")
        return normalized
