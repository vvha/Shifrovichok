# services/server_client.py
import uuid
from datetime import datetime, timedelta
import time
from dataclasses import dataclass
import requests
import json
import logging
import httpx

from backend.services.interfaces import (
    IServerClient, ServerInfo, Subscription,
    ServerStatus, SubscriptionPeriod
)


@dataclass
class XUIServerClient(IServerClient):
    """Конкретная реализация клиента для 3x-ui API"""

    def __init__(self, name: str, url: str, bearer: str):
        self.name = name
        self.base_url = url
        self.session = httpx.AsyncClient()
        self.logger = logging.getLogger(f"XUIServerClient.{name}")
        self.logger.setLevel(logging.INFO)
        self._token_lifetime: int = 60*60*2
        self.__api_secret = bearer

    async def _get_inbounds(self) -> list | None:
        url = f"{self.base_url}/panel/api/inbounds/options"

        try:

            # response = await self.session.get(url)
            response = await self._request(method="GET", url=url)
            response.raise_for_status()
            if response.status_code == 200:
                inbound_ids = [inbound["id"] for inbound in response.json()["obj"]]

                return inbound_ids
            else:
                self.logger.error(f"нет ответа от сервера {self.name}")
                pass
        except Exception as e:
            print(e)
            return None

    def _calculate_expiry_date(self, period_days: int, sub_expiry_time: int = 0) -> int:
        """Расчёт даты окончания подписки"""
        dt_exp = datetime.fromtimestamp(sub_expiry_time / 1000)
        base_date = max(dt_exp, datetime.now())
        expiry_date = base_date + timedelta(days=period_days)
        return int(expiry_date.timestamp()*1000)

    def _get_current_date_ts(self) -> int:
        """Получение текущей даты в формате YYYY-MM-DD"""
        return int(datetime.now().timestamp() * 1000)

    def _is_session_valid(self):
        if not self._connected:
            self.logger.error(f"{self.name} - No connection")
            return False

        if not self._last_login:
            self.logger.error(f" {self.name} - No last Login")
            return False

        session_status = (time.time() - self._last_login) < self._token_lifetime
        self.logger.info(f"{self.name} - Session status: {'Active' if session_status else 'Expired'}")
        return session_status

    async def ensure_connection(self):
        if not self._is_session_valid():
            await self.connect()

    async def connect(self) -> bool:
        url = f"{self.base_url}/login"

        payload = {
            "username": self._login,
            "password": self._password,
            "twoFactorCode": ""
        }

        response = await self.session.post(url, json=payload)

        if response.status_code == 200:
            self.logger.info("Авторизация успешна")
            self._connected = True
            self._last_login = time.time()
            return True

        self.logger.error("Ошибка авторизации")
        return False

    async def disconnect(self):
        """Закрыть соединение"""
        if self.session:
            await self.session.aclose()

    async def _request(self, method, url, **kwargs):

        headers = {
            "Authorization": f"Bearer {self.__api_secret}",
            "Accept": "application/json"
        }
        # Merge headers with any headers passed in kwargs
        if "headers" in kwargs:
            headers.update(kwargs["headers"])
        kwargs["headers"] = headers
        # Retry once on auth failure (with same headers)
        response = await self.session.request(method, url,  **kwargs)
        if response.status_code in (401, 403):
            # Close the previous response
            response.close()
            # Retry with the same kwargs (which now include headers)
            response = await self.session.request(method, url, **kwargs)
        return response

    async def get_server_info(self) -> ServerInfo:
        """Получить информацию о сервере"""
        # TODO: Реализовать запрос к 3x-ui API
        # Примерная структура:
        # async with self.session.get("/api/server/status") as response:
        #     data = await response.json()
        response = await self._request("GET", f"{self.base_url}/panel/api/inbounds/options")
        # Заглушка для примепа
        return ServerInfo(
            name=self.name,
            url=self.base_url,
            status=ServerStatus.ONLINE,
            uptime=99.9,
            load=0.3,
            clients_count=150,
            last_check=datetime.now()
        )

    async def create_subscription(self, uid: str, sub_id: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None, user_tg_id: str = "",
                                  protocol: str = "vless", remark: str = "") -> Subscription | None:
        exclude_inbounds_mixed_vps_names = {
            # "Russia LTE VK": 7,
            "Russia 2": []
        }

        """Создать подписку на сервере"""
        flow_map = {
            "vless": "",
            "vmess": "",
            "trojan": ""
        }

        inbounds_map = {
            "vless": 1,
            "vmess": 2,
            "trojan": 3
        }

        expiry_date = 0

        if expires_at is None:
            expiry_date = self._calculate_expiry_date(plan.days)
        else:
            expiry_date = int(expires_at.timestamp()*1000)
        tenGB = 10737418240
        traffic_limit = 0

        inbound_ids = await self._get_inbounds()
        # если сервера с прокси, то убираем id инбаунда с ним
        if self.name in exclude_inbounds_mixed_vps_names.keys():
            traffic_limit = tenGB
            for inboundId in exclude_inbounds_mixed_vps_names[self.name]:
                inbound_ids.pop(inbound_ids.index(inboundId))

        client_data = {
            "id": str(sub_id),
            "flow": flow_map.get(protocol, "vless"),
            "email": f"{sub_id}",
            "subId": str(sub_id),
            "limitIp": 0,
            "totalGB": traffic_limit,  # Конвертируем в ГБ
            "expiryTime": expiry_date,
            "tgId": int(user_tg_id),
            "comment": "",
            "enable": True,
            "reset": 0,
        }
        create_url = f"{self.base_url}/panel/api/clients/add"

        payload = {
            "client": client_data,
            "inboundIds": inbound_ids
        }
        try:
            response = await self._request(method="POST", url=create_url, json=payload)
            response.raise_for_status()
            if not response.text:
                sub = Subscription(
                    comment=client_data["comment"], created_at=self._get_current_date_ts(),
                    email=client_data["email"], enable=client_data["enable"], expiryTime=client_data["expiryTime"],
                    flow=client_data["flow"], id=client_data["id"], limitIp=client_data["limitIp"],
                    reset=client_data["reset"],
                    subId=client_data["subId"], tgId=int(client_data["tgId"]), totalGB=client_data["totalGB"],
                    updated_at=self._get_current_date_ts()
                )

                self.logger.info(f"{self.name} - subsciption is created")
                return sub
            elif response.json().get("success") == True:
                sub = Subscription(
                    comment=client_data["comment"], created_at=self._get_current_date_ts(),
                    email=client_data["email"], enable=client_data["enable"], expiryTime=client_data["expiryTime"],
                    flow=client_data["flow"], id=client_data["id"], limitIp=client_data["limitIp"],
                    reset=client_data["reset"],
                    subId=client_data["subId"], tgId=int(client_data["tgId"]), totalGB=client_data["totalGB"],
                    updated_at=self._get_current_date_ts()
                )

                self.logger.info(f"{self.name} - subsciption is created")
                return sub
            else:
                raise Exception(response.json())

        except requests.exceptions.RequestException as e:
            self.logger.critical(f"Ошибка при создании подписки: {e}")
        # except Exception as e:
        #     self.logger.error(f"{self.name}: {e}")



    async def get_subscription(self, subscription_id: str) -> Subscription | None:
        """Получить подписку по ID"""
        url = f"{self.base_url}/panel/api/clients/get/{subscription_id}"
        try:
            response = await self._request(method="GET", url=url)
            if response.json().get("success") == True:
                payload = response.json()['obj']['client']
                sub = Subscription(
                    created_at=payload["createdAt"],
                    expiryTime=payload["expiryTime"],
                    id=payload["id"],
                    limitIp=payload["limitIp"],
                    reset=payload["reset"],
                    subId=payload["subId"],
                    tgId=payload["tgId"],
                    email=payload["email"],
                    enable=payload["enable"],
                    flow=payload["flow"],
                    totalGB=payload["totalGB"],
                    updated_at=payload["updatedAt"],
                    comment=payload["comment"],
                )
                return sub
            else:
                return None
        except Exception as e:
            self.logger.error(f"error of getting subscription on {self.name}: {e}")


    async def update_subscription(self, payload: dict, url: str, client: Subscription = None) -> bool:
        """
        Обновить подписку
        param: url: добавочный роут к base_url
        """

        url = f"{self.base_url}{url}"
        # response = await self.session.post(url=url, json=payload)
        response = await self._request(method="POST", url=url, json=payload)
        if response.json().get("success") == False:
            raise Exception(response.json())
        return True

    async def __attach_to_inbounds(self, email:str, inbounds:list[int], url):
        pass

    async def renew_subscription(self, subscription_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> bool:
        """Продлить подписку"""


        client: Subscription = await self.get_subscription(subscription_id)
        
        newExpiry_time: int = 0

        if expires_at is None:
            newExpiry_time = self._calculate_expiry_date(plan.days, int(client.expiryTime))
        else:
            newExpiry_time = int(expires_at.timestamp() * 1000)
        payload = {
            "id": client.subId,
            "flow": client.flow,
            "email": client.email,
            "limitIp": client.limitIp,
            "totalGB": client.totalGB,
            "expiryTime": newExpiry_time,
            "enable": True,
            "tgId": client.tgId,
            "subId": client.subId,
            "reset": 1,
            "comment": client.comment
        }

        try:
            renew_response = await self.update_subscription(client=client, payload=payload,
                                                  url=f"/panel/api/clients/update/{client.email}")
            await self.update_subscription(payload=payload, url=f"/panel/api/clients/resetTraffic/{client.email}")
            return renew_response

        except Exception as e:
            self.logger.error(f"Renew sub {client.subId} of {client.tgId} error in {self.name}: \"{e}\"")
            return False

    async def disable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        client = await self.get_subscription(subscription_id)

        payload = {
            "id": client.subId,
            "flow": client.flow,
            "email": client.email,
            "limitIp": client.limitIp,
            "totalGB": client.totalGB,
            "expiryTime": client.expiryTime,
            "enable": False,
            "tgId": client.tgId,
            "subId": client.subId,
            "reset": client.reset
        }

        try:
            return await self.update_subscription(client=client, payload=payload,
                                                  url=f"/panel/api/clients/update/{client.email}")

        except Exception as e:
            self.logger.error(f"Renew sub {client.subId} of {client.tgId} error in {self.name} {e}")
            return False

    async def enable_subscription(self, subscription_id: str) -> bool:
        """Включить подписку"""
        client = await self.get_subscription(subscription_id)

        payload = {
            "id": client.subId,
            "flow": client.flow,
            "email": client.email,
            "limitIp": client.limitIp,
            "totalGB": client.totalGB,
            "expiryTime": client.expiryTime,
            "enable": True,
            "tgId": client.tgId,
            "subId": client.subId,
            "reset": client.reset
        }

        try:
            return await self.update_subscription(client=client, payload=payload, url=f"/panel/api/clients/update/{client.email}")

        except Exception as e:
            self.logger.error(f"Enable sub {client.subId} of {client.tgId} error in {self.name}: \"{e.args[0].get('msg')}\"")
            return False

    async def delete_subscription(self, uid: str) -> bool:
        try:
            url = f"{self.base_url}/panel/api/clients/del/{uid}"
                # response = await self.session.post(url)
            response = await self._request(method="POST", url=url)
            response.raise_for_status()
            if response.json().get("success") == False:
                raise Exception(response.json())
            return True
        except Exception as e:
            self.logger.error(f"Ошибка при удалении пользователя на сервере {self.name} \"{e.args[0].get('msg')}\"")
            return False

    
    async def attach(self, uid: str, inbounds: list[int] = None) -> bool:
        try:
            url = f"/panel/api/clients/{uid}/attach"
            if not inbounds:
                inbounds = self._get_inbounds()
            payload = {
                "inboundIds": inbounds
            }
            return await self.update_subscription(url=url, payload=payload)

        except Exception as e:
            self.logger.error(f"Error attaching {uid} on {inbounds} in {self.name} \"{e.args[0].get('msg')}\"")
            return False
    
    async def attach_bulk(self, uidAr: list[str], inbounds: list[int] = None) -> bool:
        try:
            url = f"/panel/api/clients/bulkAttach"
            payload = {
                "emails": uidAr,
                "inboundIds": inbounds
            }
            return await self.update_subscription(url=url, payload=payload)

        except Exception as e:
            self.logger.error(f"Error attaching clients on {inbounds} in {self.name} \"{e.args}\"")
            return False
    
    async def detach(self, uid: str, inbounds: list[int] = None) -> bool:
        try:
            url = f"/panel/api/clients/{uid}/detach"
            if not inbounds:
                inbounds = self._get_inbounds()
            payload = {
                "inboundIds": inbounds
            }
            return await self.update_subscription(url=url, payload=payload)

        except Exception as e:
            self.logger.error(f"Error detaching {uid} on {inbounds} in {self.name} \"{e.args[0].get('msg')}\"")
            return False

    async def detach_bulk(self, uidAr: list[str], inbounds: list[int] = None) -> bool:
        try:
            url = f"/panel/api/clients/bulkDetach"
            if not inbounds:
                inbounds = self._get_inbounds()
            payload = {
                "emails": uidAr,
                "inboundIds": inbounds
            }
            return await self.update_subscription(url=url, payload=payload)

        except Exception as e:
            self.logger.error(f"Error detaching clients on {inbounds} in {self.name} \"{e.args[0].get('msg')}\"")
            return False

# =============== SELF METHOD ======================
    async def get_clients(self):

        url = f"{self.base_url}/panel/api/clients/list"
        response = await self._request(method="GET", url=url)
        if response.json().get("success") == False:
            return response.json().get("msg")
        return response.json().get("obj")
