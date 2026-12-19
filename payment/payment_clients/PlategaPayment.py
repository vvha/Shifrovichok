from httpx import HTTPStatusError

from .IPayment import IPayment
from payment.utils import HTTPClient
import httpx
import logging

logger = logging.getLogger(__name__)


class PlategaPayment(IPayment):

    def __init__(self, url: str, secret_token: str, ):
        self.backend_url = url
        self.logger = logging.getLogger("PlategaPayment")
        self.logger.setLevel(logging.DEBUG)
        self.client = HTTPClient(base_url=self.backend_url, secret_token=secret_token)

    async def pend_new_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> dict:
        async with self.client as client:
            payload = {
                "period": plan,
                "tg_id": tg_id,
                "auto_renew": False,
            }

            self.logger.info(f"Pending new subscription: {payload}")
            response = await client.post(url=f"{self.backend_url}/subscriptions", json=payload)
            if response.status_code == 200:
                self.logger.info(f"Create subscription success.")
                return response.json()
            else:
                self.logger.error(f"Create subscription error. {response.status_code}")
                return {}

    async def pend_update_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> dict:
        async with self.client as client:
            payload = {
                "period": plan,
                "tg_id": tg_id,
                "auto_renew": False,
            }

            self.logger.info(f"Pending renew subscription: {payload}")
            response = await client.put(url=f"{self.backend_url}/subscriptions", json=payload)
            if response.status_code == 200:
                self.logger.info(f"Renew subscription success.")
                return response.json()
            else:
                self.logger.error(f"Renew subscription error. {response.status_code}")
                return response.json()

    async def pend_cancel(self, tg_id: int) -> bool:
        async with self.client as client:
            self.logger.info(f"Pending disable subscription: {tg_id}...")
            # response = await client.put(url=f"{self.backend_url}/subscriptions/{tg_id}/disable")
            return True
            # if response.status_code == 200:
            #     self.logger.info(f"Disable subscription success.")
            #     return True
            # else:
            #     self.logger.error(f"Disable subscription error. {response.status_code}")
            #     return False


    async def pend_trial(self, tg_id: int, period: str = None, plan: str = None) -> bool:
        return False

    async def pend_adding_traffic(self, tg_id: int, totalGB: int) -> dict:

        async with self.client as client:
            payload = {
                "tg_id": tg_id,
                "trafficAmount": totalGB,
            }
            self.logger.info(f"Pending increasing traffic: {payload}")
            response = await client.patch(url=f"{self.backend_url}/subscriptions/traffic", json=payload)
            if response.status_code == 200:
                self.logger.info(f"Increase traffic success.")
                return response.json()
            else:
                self.logger.error(f"Increase traffic error. {response.status_code}")
                return response.json()

    async def pend_reset_traffic(self, tg_id: int) -> bool:
        try:
            async with self.client as client:
                self.logger.info(f"Pending reset traffic on {tg_id}")
                response = await client.post(url=f"{self.backend_url}/subscriptions/{tg_id}/resetTraffic")
                response.raise_for_status()
                self.logger.info(f"Reset traffic success.")
                return response.json()
        except HTTPStatusError as e:
            self.logger.error(f"Reset traffic error. {response.status_code}\n{e}")
            return response.json()

    async def register_payment(
            self, tg_id: int, transaction_id: str, price: float,
            operation_type: str, operation_data: dict,
    ) -> dict:
        async with self.client as client:
            payload = {
                "tg_id": tg_id,
                "payment_system": "platega",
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