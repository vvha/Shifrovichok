from abc import ABC, abstractmethod


class IPayment(ABC):
    # Наследники задают self.client, self.backend_url и self.logger
    payment_system: str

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

    # ---------- Учёт платежей в бэкенде (общий для всех платёжных систем) ----------

    async def register_payment(
            self, transaction_id: str, price: float,
            operation_type: str, operation_data: dict,
            tg_id: int | None = None, client_id: int | None = None,
    ) -> dict:
        async with self.client as client:
            payload = {
                "tg_id": tg_id,
                "client_id": client_id,
                "payment_system": self.payment_system,
                "transaction_id": transaction_id,
                "price": price,
                "operation_type": operation_type,
                "operation_data": operation_data,
            }
            self.logger.info(f"Registering payment: transaction_id={transaction_id}")
            response = await client.post(url=f"{self.backend_url}/payments", json=payload)
            if response is not None and response.status_code == 200:
                return response.json()
            self.logger.error(f"Payment registration failed: transaction_id={transaction_id}")
            return {}

    async def report_payment_status(
            self, transaction_id: str, status: str,
            payload: str | None, raw: dict,
    ) -> dict:
        async with self.client as client:
            body = {
                "status": status,
                "payload": payload,
                "raw": raw,
            }
            self.logger.info(f"Reporting payment status: transaction_id={transaction_id} status={status}")
            response = await client.post(url=f"{self.backend_url}/payments/{transaction_id}/status", json=body)
            if response is not None and response.status_code == 200:
                return response.json()
            self.logger.error(f"Payment status report failed: transaction_id={transaction_id}")
            return {}

    async def mark_payment_fulfilled(self, transaction_id: str) -> bool:
        async with self.client as client:
            response = await client.post(url=f"{self.backend_url}/payments/{transaction_id}/fulfilled")
            if response is not None and response.status_code == 200:
                return True
            self.logger.error(f"Payment fulfilled mark failed: transaction_id={transaction_id}")
            return False
