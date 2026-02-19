from abc import ABC, abstractmethod


class IPayment(ABC):

    @abstractmethod
    async def new_sub(self):
        pass