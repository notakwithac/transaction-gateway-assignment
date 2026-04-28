from src.domain.transaction_model import Transaction


class BaseMockGatewayAdapter:
    def __init__(
        self,
        name: str,
        health_check_success_rate: float = 1.0,
        payment_success_rate: float = 1.0,
        random_provider=None,
    ) -> None:
        self.name = name
        self.health_check_success_rate = min(1.0, max(0.0, health_check_success_rate))
        self.payment_success_rate = min(1.0, max(0.0, payment_success_rate))
        self.random_provider = random_provider

    def initiate_payment(self, transaction: Transaction) -> dict:
        if not self._is_success(self.payment_success_rate):
            return {
                "acknowledged": False,
                "gateway": self.name,
                "gateway_reference": None,
                "status": "failed",
                "reason": "mock_gateway_payment_failed",
            }
        return {
            "acknowledged": True,
            "gateway": self.name,
            "gateway_reference": f"{self.name}_{transaction.id}",
            "status": "accepted",
        }

    def health_check(self) -> bool:
        return self._is_success(self.health_check_success_rate)

    def _is_success(self, success_rate: float) -> bool:
        if success_rate >= 1.0:
            return True
        if success_rate <= 0.0:
            return False
        if self.random_provider is None:
            return True
        return self.random_provider.next() < success_rate
