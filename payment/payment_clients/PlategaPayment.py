from httpx import HTTPStatusError

from .IPayment import IPayment
from payment.utils import HTTPClient
import httpx
import logging

logger = logging.getLogger(__name__)


class PlategaPayment(IPayment):
    payment_system = "platega"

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
            if response is not None and response.status_code == 200:
                self.logger.info(f"Create subscription success.")
                return response.json()
            else:
                self.logger.error("Create subscription error.")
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

    # ---------- по client_id: у клиента может не быть Telegram ----------

    async def grant_subscription(self, client_id: int, plan: str) -> dict:
        async with self.client as client:
            response = await client.post(
                url=f"{self.backend_url}/subscriptions",
                json={"period": plan, "client_id": client_id, "auto_renew": False},
            )
            if response is not None and response.status_code == 200:
                return response.json()
            self.logger.error(f"Create subscription error: client_id={client_id}")
            return {}

    async def reset_client_traffic(self, client_id: int) -> bool:
        async with self.client as client:
            response = await client.post(url=f"{self.backend_url}/accounts/{client_id}/reset-traffic")
            return response is not None and response.status_code == 200
