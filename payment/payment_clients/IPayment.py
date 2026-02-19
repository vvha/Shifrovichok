from abc import ABC, abstractmethod

class IPayment(ABC):

    @abstractmethod
    async def hello(self):
        pass