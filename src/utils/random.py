import random


class RandomProvider:
    def next(self) -> float:
        return random.random()
