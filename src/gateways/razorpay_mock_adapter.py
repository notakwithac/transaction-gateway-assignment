from src.gateways.base_gateway_adapter import BaseMockGatewayAdapter


class RazorpayMockAdapter(BaseMockGatewayAdapter):
    def __init__(self) -> None:
        super().__init__("razorpay")
