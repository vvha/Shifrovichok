from payment.utils import HTTPClient
from .IPayment import IPayment
import httpx
import logging

logger = logging.getLogger(__name__)


class TributePayment(IPayment):

    def __init__(self, url: str, secret_token: str):
        self.backend_url = url
        self.logger = logging.getLogger("TributePayment")
        self.logger.setLevel(logging.DEBUG)
        self.client = HTTPClient(base_url=self.backend_url, secret_token=secret_token)

    async def pend_new_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> dict:
        async with self.client as client:
            payload = {
                "period": plan,
                "tg_id": tg_id,
                "auto_renew": True,
            }

            self.logger.info(f"Pending new subscription: {payload}")
            response = await client.post(url=f"{self.backend_url}/subscriptions", json=payload)
            if response.status_code == 200:
                self.logger.info(f"Renew subscription success.")
                return response.json()
            else:
                self.logger.error(f"Create subscription error. {response.status_code}")
                return {}

    async def pend_update_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> dict:
        async with self.client as client:
            payload = {
                "period": plan,
                "tg_id": tg_id,
                "auto_renew": True,
            }

            self.logger.info(f"Pending renew subscription: {payload}")
            response = await client.put(url=f"{self.backend_url}/subscriptions", json=payload)
            if response.status_code == 200:
                self.logger.info(f"Renew subscription success.")
                return response.json()
            else:
                self.logger.error(f"Renew subscription error. {response.status_code}")
                return {}


    async def pend_cancel(self, tg_id: int) -> bool:
        async with self.client as client:
            self.logger.info(f"Pending delete subscription: {tg_id}...")
            payload={
                "tg_id": tg_id,
                "auto_renew": False
            }
            response = await client.put(url=f"{self.backend_url}/subscriptions", json=payload)

            if response.status_code == 200:
                self.logger.info(f"Delete subscription success.")
                return True
            else:
                self.logger.error(f"Delete subscription error. {response.status_code}")
                return False

    async def pend_trial(self, tg_id: int, expires_at: str = None, plan: str = None) -> dict:
        async with self.client as client:
            payload = {
                "expires_at": expires_at,
                "tg_id": tg_id,
                "auto_renew": True,
            }

            self.logger.info(f"Pending new subscription: {payload}")
            response = await client.post(url=f"{self.backend_url}/subscriptions", json=payload)
            if response.status_code == 200:
                self.logger.info(f"Renew subscription success.")
                return response.json()
            else:
                self.logger.error(f"Create subscription error. {response.status_code}")
                return {}

    async def pend_adding_traffic(self, tg_id: int, total_gb: int) -> dict:
        pass

    async def pend_reset_traffic(self, tg_id: int) -> bool:
        pass

    async def register_payment(
            self, tg_id: int, transaction_id: str, price: float,
            operation_type: str, operation_data: dict,
    ) -> dict:
        return {}

    async def report_payment_status(
            self, transaction_id: str, status: str,
            payload: str | None, raw: dict,
    ) -> dict:
        return {}

    async def mark_payment_fulfilled(self, transaction_id: str) -> bool:
        return False