from src.gateways.base_gateway_adapter import BaseMockGatewayAdapter


class RazorpayMockAdapter(BaseMockGatewayAdapter):
    def __init__(self, health_check_success_rate: float = 1.0, random_provider=None) -> None:
        super().__init__("razorpay", health_check_success_rate, random_provider)
