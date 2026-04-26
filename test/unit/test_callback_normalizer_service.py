from src.services.callback_normalizer_service import CallbackNormalizerService


def test_normalizer_supports_gateway_agnostic_payload() -> None:
    normalizer = CallbackNormalizerService()
    out = normalizer.normalize(
        {
            "gateway": "razorpay",
            "order_id": "ORD123",
            "status": "success",
        }
    )
    assert out["gateway"] == "razorpay"
    assert out["status"] == "success"


def test_normalizer_maps_cashfree_format() -> None:
    normalizer = CallbackNormalizerService()
    out = normalizer.normalize(
        {
            "cf_payment_id": "cf_1",
            "orderId": "ORD7",
            "payment_status": "FAILED",
            "payment_message": "Customer Cancelled",
        }
    )
    assert out["gateway"] == "cashfree"
    assert out["order_id"] == "ORD7"
    assert out["status"] == "failure"
