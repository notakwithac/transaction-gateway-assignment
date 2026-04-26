from src.domain.transaction_model import Transaction


class BaseMockGatewayAdapter:
    def __init__(self, name: str) -> None:
        self.name = name

    def initiate_payment(self, transaction: Transaction) -> dict:
        return {
            "acknowledged": True,
            "gateway": self.name,
            "gateway_reference": f"{self.name}_{transaction.id}",
            "status": "accepted",
        }
