# services/server_client.py
import uuid
from csv import excel
from datetime import datetime, timedelta
import time
from dataclasses import dataclass, asdict
import requests
import json
import logging
import httpx

from backend.Config import Config
from backend.services.interfaces import (
    IServerClient, ServerInfo, Subscription,
    ServerStatus, SubscriptionPeriod, SubscriptionUpdate,
    TrafficInfo
)

from backend.utils import merge_subscription, calcNewExpiry, GB_toBytes, ceil_to_month


@dataclass
class XUIServerClient(IServerClient):
    """Конкретная реализация клиента для 3x-ui API"""

    def __init__(self, name: str, url: str, bearer: str):
        self.name = name
        self.base_url = url
        self.session = httpx.AsyncClient()
        self.logger = logging.getLogger(f"XUIServerClient.{name}")
        self._token_lifetime: int = 60*60*2
        self.__api_secret = bearer
        self.logger.setLevel(logging.INFO)

    async def _get_inbounds(self) -> list | None:
        url = f"/panel/api/inbounds/options"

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


    async def _request(self, method, url, **kwargs):

        headers = {
            "Authorization": f"Bearer {self.__api_secret}",
            "Accept": "application/json"
        }
        # Merge headers with any headers passed in kwargs
        if "headers" in kwargs:
            headers.update(kwargs["headers"])
        kwargs["headers"] = headers
        url = self.base_url + url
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
        response = await self._request("GET", f"/panel/api/inbounds/options")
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

    async def create_subscription(self, uid: str, sub_id: str, expiry_time: int, totalGB: int, user_tg_id: str = "",
                                  protocol: str = "vless", remark: str = "") -> Subscription | None:
        exclude_inbounds_mixed_vps_names = ["Russia 2"]

        """Создать подписку на сервере"""
        flow_map = {
            "vless": "",
            "vmess": "",
            "trojan": ""
        }

        config = Config()

        totalGB = totalGB if self.name in config.SERVERS_WITH_LIMIT_LIST else 0

        inbound_ids = await self._get_inbounds()

        client_data = Subscription(
            flow=flow_map.get(protocol, "vless"),
            email=f"{sub_id}",
            subId=str(sub_id),
            limitIp=0,
            totalGB=totalGB,
            expiryTime=expiry_time,
            tgId=int(user_tg_id),
            comment= "",
            enable=True,
            reset=0
        )

        create_url = f"/panel/api/clients/add"

        payload = {
            "client": client_data.to_xui(),
            "inboundIds": inbound_ids
        }
        try:
            response = await self._request(method="POST", url=create_url, json=payload)
            response.raise_for_status()
            if response.json().get("success") == True or not response.text:
                client_data.createdAt = self._get_current_date_ts()
                client_data.updatedAt = self._get_current_date_ts()

                self.logger.info(f"{self.name} - subsciption is created")
                return client_data
            else:
                raise Exception(response.json())

        except requests.exceptions.RequestException as e:
            self.logger.critical(f"Ошибка при создании подписки: {e}")
            return None
        # except Exception as e:
        #     self.logger.error(f"{self.name}: {e}")

    async def get_subscription(self, subscription_id: str = "", tg_id=0) -> Subscription | None:
        """Получить подписку по tg_id or email"""
        if not (subscription_id or tg_id):
            raise Exception("subscription_id or tg_id should be identified")

        url = f"/panel/api/clients/get/{f"tgId/{tg_id}" if tg_id else subscription_id}"
        try:
            response = await self._request(method="GET", url=url)
            if response.json().get("success"):
                payload = response.json()['obj']
                return Subscription.from_xui(payload)
            else:
                self.logger.error(f"error of getting subscription on {self.name}: client {subscription_id} {tg_id}")
                return None
        except Exception as e:
            self.logger.error(f"error of getting subscription on {self.name}: {e}")
            return None


    async def update_subscription(self, url: str, new_subscription: Subscription | SubscriptionUpdate, patch: bool = False) -> bool:
        """
        Обновить подписку
        param: url: добавочный роут к base_url
        """
        try:
            if patch:
                current_subscription = await self.get_subscription(subscription_id=new_subscription.email)
                if current_subscription is None:
                    raise Exception("Original is None")
                new_subscription = merge_subscription(subscription=current_subscription, update=new_subscription)
            elif not isinstance(new_subscription, Subscription):
                raise Exception("in \"PUT\" mode you should send \"Subscription\" type data")
            response = await self._request(method="POST", url=url, json=new_subscription.to_xui())
            if not response.json().get("success"):
                raise Exception(response.json())
            return True
        except Exception as e:
            self.logger.error(f"error of updating subscription on {self.name}: {e}")
            return False

    async def renew_subscription(self, subscription_id: str, traffic_by_sub: int = 0, traffic_extended: int = 0,  expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> TrafficInfo | bool:
        """Продлить подписку"""

        config = Config()

        client: Subscription = await self.get_subscription(subscription_id)
        # traffic_by_sub НЕ ДОЛЖЕН БРАТЬСЯ ИЗ БД!!!!
        # ТАМ ХРАНИТСЯ ОБЩЕЕ КОЛИЧЕСТВО!!!

        traffic_by_sub = GB_toBytes(20)
        new_traffic_by_sub = 0
        if self.name in config.SERVERS_WITH_LIMIT_LIST:
            self.logger.debug(f"before plan check")
            multiply = 1
            match plan:
                case None:
                    pass
                case plan.MONTH_1:
                    multiply = 1
                case plan.MONTH_3:
                    multiply = 3
                case plan.MONTH_6:
                    multiply = 6
                case _:
                    pass


            if expires_at:
                multiply = ceil_to_month(old_expires_at=client.expiryTime,
                                         new_expires_at=int(expires_at.timestamp() * 1000))
            traffic_by_sub = traffic_by_sub * multiply
            self.logger.debug(f"traffic_by_sub {traffic_by_sub}, months amount {multiply}")
            # traffic calc
            if client.totalGB > client.usedTraffic:
                self.logger.debug(f"client {client.expiryTime} now: {int(datetime.now().timestamp() * 1000)}")
                if client.expiryTime > datetime.now().timestamp() * 1000:
                    self.logger.debug(f"here 1")
                    new_traffic_by_sub = client.totalGB - client.usedTraffic + traffic_by_sub
                    client.totalGB = int(new_traffic_by_sub)
                else:
                    self.logger.debug(f"here 2")
                    new_traffic_by_sub = traffic_by_sub
                    client.totalGB = int(traffic_extended + new_traffic_by_sub)
            else:
                self.logger.debug(f"here 3")
                traffic_extended = max(client.totalGB - client.usedTraffic, 0)
                client.totalGB = int(traffic_extended + traffic_by_sub)
                new_traffic_by_sub = traffic_by_sub
            self.logger.debug(f"new total GB: {client.totalGB}")

        # expiryTime calc
        self.logger.debug(f"expiryTime on server: {client.expiryTime}")
        self.logger.debug(f"plan: {plan}")
        self.logger.debug(calcNewExpiry(current=client.expiryTime, plan=plan, expires_at=expires_at))
        client.expiryTime = calcNewExpiry(current=client.expiryTime, plan=plan, expires_at=expires_at)
        client.enable = True
        self.logger.debug(f"client: {client}")

        try:
            await self._request(method="POST", url=f"/panel/api/clients/resetTraffic/{subscription_id}")
            renew_response = await self.update_subscription(
                new_subscription=client,
                url=f"/panel/api/clients/update/{client.email}"
            )

            return TrafficInfo(traffic_by_sub=new_traffic_by_sub, traffic_extended=traffic_extended) if self.name in config.SERVERS_WITH_LIMIT_LIST else True

        except Exception as e:
            self.logger.error(f"Renew sub {client.subId} of {client.tgId} error in {self.name}: \"{e}\"")
            return False

    async def change_traffic(self, uid: str, add_gb: int) -> bool:
        sub = SubscriptionUpdate(email=uid, totalGB=GB_toBytes(add_gb))
        extend_response = await self.update_subscription(
            new_subscription=sub,
            url=f"/panel/api/clients/update/{uid}",
            patch=True
        )
        return True if extend_response else False


    async def disable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        client = await self.get_subscription(subscription_id)
        client.enable = False

        try:
            return await self.update_subscription(
                new_subscription=client,
                url=f"/panel/api/clients/update/{client.email}"
            )

        except Exception as e:
            self.logger.error(f"Renew sub {client.subId} of {client.tgId} error in {self.name} {e}")
            return False

    async def enable_subscription(self, subscription_id: str) -> bool:
        """Включить подписку"""

        client = await self.get_subscription(subscription_id)
        client.enable = True

        try:
            return await self.update_subscription(
                url=f"/panel/api/clients/update/{subscription_id}",
                new_subscription=client
            )

        except Exception as e:
            self.logger.error(f"Enable sub {subscription_id} of {client.tgId} error in {self.name}: \"{e.args[0].get('msg')}\"")
            return False

    async def delete_subscription(self, subscription_id: str) -> bool:
        try:
            url = f"/panel/api/clients/del/{subscription_id}"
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
            payload = SubscriptionUpdate(email=uid, inboundIds=inbounds)
            return await self.update_subscription(url=url, new_subscription=payload, patch=True)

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
            return (await self._request(url=url, json=payload, method="POST")).json()["success"]

        except Exception as e:
            self.logger.error(f"Error attaching clients on {inbounds} in {self.name} \"{e.args}\"")
            return False
    
    async def detach(self, uid: str, inbounds: list[int] = None) -> bool:
        try:
            url = f"/panel/api/clients/{uid}/detach"
            if not inbounds:
                inbounds = self._get_inbounds()
            payload = SubscriptionUpdate(email=uid, inboundIds=inbounds)
            return await self.update_subscription(url=url, new_subscription=payload, patch=True)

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
            return (await self._request(url=url, json=payload, method="POST")).json()["success"]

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


    async def reset_traffic(self, email:str) -> bool:
        try:
            await self._request(method="POST", url=f"/panel/api/clients/resetTraffic/{email}")
            return True
        except Exception as e:
            self.logger.error(msg=f"{self.name} ------ Error reseting client traffic: \"{e.args[0].get('msg')}\"")
            return False

    async def increase_traffic(self, email: str, extended_bytes: int) -> int | None:
        try:
            sub = await self.get_subscription(subscription_id=email)
            if sub:
                sub.totalGB = sub.totalGB + extended_bytes
                update_status = await self.update_subscription(
                    url=f"/panel/api/clients/update/{email}",
                    new_subscription=sub
                )
                if update_status:
                    return sub.totalGB
                raise Exception(f"increase: {update_status}")
            else:
                raise Exception(f"User not found")
        except Exception as e:
            self.logger.error(msg=f"{self.name} ------- Error increasing traffic on {email}:  \"{e.args[0].get('msg')}\"")
            return None

    async def set_traffic(self, email: str, total_bytes: int) -> bool:
        """

        :param email:
        :param total_bytes:
        :return: bool success
        """
        try:
            sub = await self.get_subscription(subscription_id=email)
            if sub:
                sub.totalGB = total_bytes
                update_status = await self.update_subscription(
                    url=f"/panel/api/clients/update/{email}",
                    new_subscription=sub
                )
                if update_status:
                    return True
                raise Exception(f"increase: {update_status}")
            else:
                raise Exception(f"User not found")
        except Exception as e:
            self.logger.error(msg=f"{self.name} ------- Error increasing traffic on {email}:  \"{e.args[0].get('msg')}\"")
            return False
