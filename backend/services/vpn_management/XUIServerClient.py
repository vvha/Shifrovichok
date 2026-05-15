# services/server_client.py
import uuid
from datetime import datetime, timedelta
import time
from dataclasses import dataclass
import requests
import json
import logging
import httpx


from backend.api.Router import delete_subscription

from backend.services.interfaces import (
    IServerClient, ServerInfo, Subscription,
    ServerStatus, SubscriptionPeriod
)


@dataclass
class XUIServerClient(IServerClient):
    """Конкретная реализация клиента для 3x-ui API"""

    def __init__(self, name: str, password: str, login: str, url: str,
                 inbound_ids: [int]):
        self.name = name
        self.base_url = url
        self.inbound_ids: [int] = inbound_ids
        self.session = httpx.AsyncClient()
        self.logger = logging.getLogger(f"XUIServerClient.{name}")
        self.logger.setLevel(logging.INFO)
        self._password = password
        self._login = login
        self._connected = False
        self._last_login: time.time = None
        self._token_lifetime: int = 60*60*2

    async def _get_inbound(self, inbound_id) -> dict | None:
        url = f"{self.base_url}/panel/api/inbounds/get/{inbound_id}"

        try:
            # response = await self.session.get(url)
            response = await self._request(method="GET", url=url)
            response.raise_for_status()
            if response.status_code == 200:

                inbound_settings = json.loads(response.json()["obj"]["settings"])

                return inbound_settings
            else:
                self.logger.error(f"нет ответа от сервера {self.name}")
                pass
        except Exception as e:
            print(e)
            return None

    async def _get_clientInfo_by_id(self, param: str = "", uid_mode: bool = True) -> list[Subscription]:
        """ Если uid_mode = True, то выборка происходит по uuid, если uid_mode = False, то по subId"""
        try:
            arr: list[Subscription] = []
            key = "id" if uid_mode else "subId"
            for inbound in self.inbound_ids:
                inbound_data = await self._get_inbound(inbound)
                if inbound_data is None:
                    continue

                all_clients = inbound_data["clients"]
                for client in all_clients:
                    if client[key] == param:
                        arr.append(Subscription(
                                created_at=client["created_at"], email=client["email"], enable=client["enable"],
                                expiryTime=client["expiryTime"], flow=client.get("flow", ""), id=client["id"],
                                limitIp=client["limitIp"], reset=client["reset"], subId=client["subId"],
                                tgId=client["tgId"], totalGB=client["totalGB"], updated_at=client["updated_at"]
                            )
                        )
                        break
            return arr
        except Exception as e:
            print(e)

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

        response = await self.session.post(url, data=payload)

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

        await self.ensure_connection()

        response = await self.session.request(method, url, **kwargs)

        if response.status_code in (401, 403):
            await self.connect()
            response = await self.session.request(method, url, **kwargs)

        response.raise_for_status()

        return response

    async def get_server_info(self) -> ServerInfo:
        """Получить информацию о сервере"""
        # TODO: Реализовать запрос к 3x-ui API
        # Примерная структура:
        # async with self.session.get("/api/server/status") as response:
        #     data = await response.json()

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
                                  protocol: str = "vless", remark: str = "") -> list[Subscription]:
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

        await self.ensure_connection()

        expiry_date = 0

        if expires_at is None:
            expiry_date = self._calculate_expiry_date(plan.days)
        else:
            expiry_date = int(expires_at.timestamp()*1000)

        client_data = {
            "id": str(sub_id),
            "flow": flow_map.get(protocol, "vless"),
            "email": f"{uuid.uuid4()}",
            "limitIp": 0,
            "totalGB": 0,  # Конвертируем в ГБ
            "expiryTime": expiry_date,
            "enable": True,
            "subId": str(sub_id),
            "tgId": user_tg_id,
            "comment": remark,
            "reset": 0
        }
        create_url = f"{self.base_url}/panel/api/inbounds/addClient"
        sub_arr: list[Subscription] = list()
        for inbound in self.inbound_ids:
            client_data["email"] = f"{uuid.uuid4()}"
            payload = {
                "id": str(inbound),
                "settings": (json.dumps({"clients": [client_data]}, ensure_ascii=False))
            }
            try:
                # response = await self.session.post(create_url, data=payload)
                response = await self._request(method="POST", url=create_url, data=payload)
                response.raise_for_status()
                if response.status_code == 200:
                    sub_arr.append(
                        Subscription(
                            comment=client_data["comment"], created_at=self._get_current_date_ts(),
                            email=client_data["email"], enable=client_data["enable"], expiryTime=client_data["expiryTime"],
                            flow=client_data["flow"], id=client_data["id"], limitIp=client_data["limitIp"],
                            reset=client_data["reset"],
                            subId=client_data["subId"], tgId=int(client_data["tgId"]), totalGB=client_data["totalGB"],
                            updated_at=self._get_current_date_ts()
                        )
                    )
                else:
                    pass

            except requests.exceptions.RequestException as e:
                self.logger.critical(f"Ошибка при создании подписки: {e}")

        self.logger.info(f"{self.name} - subsciption is created")
        return sub_arr

    async def update_subscription(self, uid: str, **kwargs):
        """Обновить подписку"""

        pass

    async def renew_subscription(self, subscription_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> list[Subscription]:
        """Продлить подписку"""

        await self.ensure_connection()

        client_keys = await self._get_clientInfo_by_id(param=subscription_id, uid_mode=False)
        key = client_keys
        newExpiry_time: int = 0

        sub_arr: list[Subscription] = []
        for i in range(len(self.inbound_ids)):

            if expires_at is None:
                newExpiry_time = self._calculate_expiry_date(plan.days, int(key[i].expiryTime))
            else:
                newExpiry_time = int(expires_at.timestamp() * 1000)

            client_data = {
                "id": key[i].subId,
                "flow": key[i].flow,
                "email": key[i].email,
                "limitIp": key[i].limitIp,
                "totalGB": key[i].totalGB,
                "expiryTime": newExpiry_time,
                "enable": True,
                "tgId": key[i].tgId,
                "subId": key[i].subId,
                "reset": key[i].reset,
                "comment": ""
            }

            url = f"{self.base_url}/panel/api/inbounds/updateClient/{key[i].id}"
            payload = {
                "id": self.inbound_ids[i],
                "settings": json.dumps(
                    {"clients": [client_data]},
                    ensure_ascii=False
                )
            }
            try:
                # response = await self.session.post(url=url, data=payload)
                response = await self._request(method="POST", url=url, data=payload)
                js_response = response.json()
                if js_response['success'] == False:
                    raise Exception(response.json())

                sub_arr.append(
                    Subscription(
                        comment=client_data["comment"], created_at=self._get_current_date_ts(),
                        email="", enable=client_data["enable"], expiryTime=client_data["expiryTime"],
                        flow=client_data["flow"], id=client_data["id"], limitIp=client_data["limitIp"],
                        reset=client_data["reset"],
                        subId=client_data["subId"], tgId=client_data["tgId"], totalGB=client_data["totalGB"],
                        updated_at=self._get_current_date_ts()
                    )
                )
                key[i].expiryTime = newExpiry_time
            except Exception as e:
                self.logger.error(f"Renew sub {key[i].subId} of {key[i].tgId} error in {self.name}: inbound {self.inbound_ids[i]} -- {e}")
        return sub_arr

    async def get_subscription(self, subscription_id: str) -> list[Subscription]:
        """Получить подписку по ID"""
        return await self._get_clientInfo_by_id(subscription_id, False)

    async def disable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        client_keys = await self._get_clientInfo_by_id(param=subscription_id, uid_mode=False)
        key = client_keys
        check: list[bool] = []
        for i in range(len(self.inbound_ids)):
            client_data = {
                "id": key[i].subId,
                "flow": key[i].flow,
                "email": key[i].email,
                "limitIp": key[i].limitIp,
                "totalGB": key[i].totalGB,
                "expiryTime": key[i].expiryTime,
                "enable": False,
                "tgId": key[i].tgId,
                "subId": key[i].subId,
                "reset": key[i].reset
            }

            url = f"{self.base_url}/panel/api/inbounds/updateClient/{key[i].id}"
            payload = {
                "id": self.inbound_ids[i],
                "settings": json.dumps(
                    {"clients": [client_data]},
                    ensure_ascii=False
                )
            }
            try:
                # response = await self.session.post(url=url, data=payload)
                response = await self._request(method="POST", url=url, data=payload)
                check.append(True)
            except Exception as e:
                check.append(False)
        return True if all(check) else False

    async def enable_subscription(self, subscription_id: str) -> bool:
        """Включить подписку"""
        client_keys = await self._get_clientInfo_by_id(param=subscription_id, uid_mode=False)
        key = client_keys
        print(key)
        check: list[bool] = []
        for i in range(len(self.inbound_ids)):
            client_data = {
                "id": key[i].id,
                "flow": key[i].flow,
                "email": key[i].email,
                "limitIp": key[i].limitIp,
                "totalGB": key[i].totalGB,
                "expiryTime": key[i].expiryTime,
                "enable": True,
                "tgId": key[i].tgId,
                "subId": key[i].subId,
                "reset": key[i].reset
            }

            url = f"{self.base_url}/panel/api/inbounds/updateClient/{key[i].id}"
            payload = {
                "id": self.inbound_ids[i],
                "settings": json.dumps(
                    {"clients": [client_data]},
                    ensure_ascii=False
                )
            }
            try:
                # response = await self.session.post(url=url, data=payload)
                response = await self._request(method="POST", url=url, data=payload)
                response.raise_for_status()
                check.append(True)
            except:
                check.append(False)
        return True if all(check) else False

    async def delete_subscription(self, uid: str) -> bool:
        try:
            for inboundId in self.inbound_ids:
                url = f"{self.base_url}/panel/api/inbounds/{inboundId}/delClient/{uid}"
                # response = await self.session.post(url)
                response = await self._request(method="POST", url=url)
                response.raise_for_status()
            return True
        except Exception as e:
            self.logger.error(f"Ошибка при удалении пользователя на сервере {self.name}{str(e)}")
            return False

