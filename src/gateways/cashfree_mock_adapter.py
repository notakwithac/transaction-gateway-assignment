from src.gateways.base_gateway_adapter import BaseMockGatewayAdapter


class CashfreeMockAdapter(BaseMockGatewayAdapter):
    def __init__(
        self,
        health_check_success_rate: float = 1.0,
        random_provider=None,
        payment_success_rate: float = 1.0,
    ) -> None:
        super().__init__(
            "cashfree", health_check_success_rate, payment_success_rate, random_provider
        )
