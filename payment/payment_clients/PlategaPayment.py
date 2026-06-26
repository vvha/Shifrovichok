from .IPayment import IPayment
import httpx
import logging

logger = logging.getLogger(__name__)


class PlategaPayment(IPayment):

    def __init__(self, url: str):
        self.backend_url = url
        self.logger = logging.getLogger("PlategaPayment")
        self.logger.setLevel(logging.DEBUG)

    async def pend_new_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> bool:
        async with httpx.AsyncClient() as client:
            payload = {
                "period": plan,
                "tg_id": tg_id,
                "auto_renew": False,
            }

            self.logger.info(f"Pending new subscription: {payload}")
            response = await client.post(url=f"{self.backend_url}/subscriptions", json=payload)
            if response.status_code == 200:
                self.logger.info(f"Create subscription success.")
                return True
            else:
                self.logger.error(f"Create subscription error. {response.status_code}")
                return False

    async def pend_update_sub(self, tg_id: int, expires_at: str = None, plan: str = None) -> bool:
        async with httpx.AsyncClient() as client:
            payload = {
                "period": plan,
                "tg_id": tg_id,
                "auto_renew": False,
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
