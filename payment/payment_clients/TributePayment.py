from .IPayment import IPayment
import httpx
import logging

logger = logging.getLogger(__name__)


class TributePayment(IPayment):

    def __init__(self, url: str):
        self.backend_url = url
        self.logger = logging.getLogger("TributePayment")
        self.logger.setLevel(logging.DEBUG)

    async def pend_new_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> bool:
        async with httpx.AsyncClient() as client:

            payload = {
                "expires_at": expires_at,
                "tg_id": tg_id,
                "auto_renew": True,
            }

            self.logger.info(f"Pending new subscription: {payload}")
            response = await client.post(url=f"{self.backend_url}/subscriptions", json=payload)
            if response.status_code == 200:
                self.logger.info(f"Renew subscription success.")
                return True
            else:
                self.logger.error(f"Create subscription error. {response.status_code}")
                return False

    async def pend_update_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> bool:
        async with httpx.AsyncClient() as client:
            payload = {
                "expires_at": expires_at,
                "tg_id": tg_id,
                "auto_renew": True,
            }

            self.logger.info(f"Pending renew subscription: {payload}")
            response = await client.put(url=f"{self.backend_url}/subscriptions", json=payload)
            if response.status_code == 200:
                self.logger.info(f"Renew subscription success.")
                return True
            else:
                self.logger.error(f"Renew subscription error. {response.status_code}")
                return False

    async def pend_cancel(self, tg_id: int) -> bool:
        async with httpx.AsyncClient() as client:
            self.logger.info(f"Pending delete subscription: {tg_id}...")
            response = await client.put(url=f"{self.backend_url}/subscriptions/{tg_id}/disable")

            if response.status_code == 200:
                self.logger.info(f"Delete subscription success.")
                return True
            else:
                self.logger.error(f"Delete subscription error. {response.status_code}")
                return False

    async def pend_trial(self, tg_id: int, expires_at: str = None, plan: str = None) -> bool:
        return False
