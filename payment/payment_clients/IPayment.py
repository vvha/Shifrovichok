from abc import ABC, abstractmethod


class IPayment(ABC):

    @abstractmethod
    async def pend_new_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> dict:
        pass

    @abstractmethod
    async def pend_update_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> dict:
        pass

    @abstractmethod
    async def pend_cancel(self, tg_id: int) -> bool:
        pass

    @abstractmethod
    async def pend_trial(self, tg_id: int, expires_at: str = None, plan: str = None) -> bool:
        pass

    @abstractmethod
    async def pend_adding_traffic(self, tg_id: int, total_gb: int) -> dict:
        pass

    @abstractmethod
    async def pend_reset_traffic(self, tg_id: int) -> bool:
        pass
