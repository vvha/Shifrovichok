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

    @abstractmethod
    async def register_payment(
            self, tg_id: int, transaction_id: str, price: float,
            operation_type: str, operation_data: dict,
    ) -> dict:
        pass

    @abstractmethod
    async def report_payment_status(
            self, transaction_id: str, status: str,
            payload: str | None, raw: dict,
    ) -> dict:
        pass

    @abstractmethod
    async def mark_payment_fulfilled(self, transaction_id: str) -> bool:
        pass
