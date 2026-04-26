from src.gateways.base_gateway_adapter import BaseMockGatewayAdapter


class PayuMockAdapter(BaseMockGatewayAdapter):
    def __init__(self) -> None:
        super().__init__("payu")
