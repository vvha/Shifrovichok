from typing import List, Optional
import logging
from datetime import datetime
from backend.services.interfaces import (
    ISubscriptionManager, IServerPool,
    Subscription, SubscriptionPeriod, TrafficInfo
)
from backend.utils import calcNewExpiry, calcTraffic, ceil_to_month, GB_toBytes


class SubscriptionManager(ISubscriptionManager):
    """Менеджер подписок с балансировкой по серверам"""

    def __init__(self, server_pool: IServerPool):
        self.server_pool = server_pool

        self.logger = logging.getLogger("SubscriptionManager")
        self.logger.setLevel(logging.INFO)

    async def create_subscription(self, user_id: str, sub_id: str, totalGB: int, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None) -> tuple[Subscription, int] | None:
        """Создать подписку на оптимальном сервере"""
        # Создаем подписку на сервере
        new_expiry_time = calcNewExpiry(plan=plan, expires_at=expires_at)

        match plan:
            case plan.DAYS_3:
                totalGB = GB_toBytes(5)
            case plan.WEEKS_2:
                totalGB = GB_toBytes(10)
            case plan.WEEKS_3:
                totalGB = GB_toBytes(10)
            case plan.MONTH_3:
                totalGB = totalGB * 3
            case plan.MONTH_6:
                totalGB = totalGB * 6
            case _:
                pass

        if expires_at:
            multiply = ceil_to_month(old_expires_at=int(datetime.now().timestamp() * 1000),
                                     new_expires_at=int(expires_at.timestamp() * 1000))
            totalGB = int(totalGB * multiply)

        subscription = await self.server_pool.create_subscription(user_id=user_id, subId=sub_id,
                                                                  expiry_time=new_expiry_time, totalGB=totalGB)
        self.logger.info(f"Created subscription {sub_id} user id: {user_id}")

        return subscription, totalGB

    async def renew_subscription(self, subscription_id: str, traffic_by_sub: int, traffic_extended: int, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> TrafficInfo | bool:
        """Продлить подписку"""

        traffic_info = await self.server_pool.renew_subscription(subId=subscription_id, traffic_by_sub=traffic_by_sub, traffic_extended=traffic_extended, expires_at=expires_at, plan=plan)

        if not traffic_info:
            self.logger.error(f"Ошибка обновления подписки {subscription_id}")
            return False

        self.logger.info(f"Подписка {subscription_id} обновлена {f"на {plan.days} дней" if plan else f"до {expires_at}"}")
        return traffic_info

    async def remove_subscription(self, subscription_id: str) -> bool:
        try:
            """Удалить подписку"""
            status = await self.server_pool.remove_subscription(uid=subscription_id)
            return status
        except Exception as e:
            self.logger.error(str(e))
            return False

    async def disable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        try:
            status = await self.server_pool.disable_subscription(sub_id=subscription_id)
            self.logger.info(f"Подписка: \"{subscription_id}\" отключена")
            return status
        except Exception as e:
            self.logger.error(f"Ошибка блокировки подписки: {str(e)}")
            return False

    async def enable_subscription(self, subscription_id: str) -> bool:
        """Включить подписку"""
        try:

            status = await self.server_pool.enable_subscription(sub_id=subscription_id)

            self.logger.info(f"Подписка: \"{subscription_id}\" включена")
            return status
        except Exception as e:
            self.logger.error(f"Ошибка активации подписки: {str(e)}")
            return False

    async def get_user_subscriptions(self, user_id: int) -> List[Subscription]:
        # """Получить все подписки пользователя со всех серверов"""
        # all_subscriptions = []
        #
        # for server in await self.server_pool.get_all_servers():
        #     try:
        #         subscriptions = await server.list_subscriptions(user_id)
        #         all_subscriptions.extend(subscriptions)
        #     except Exception as e:
        #         self.logger.error(f"Error getting subscriptions from {server.name}: {e}")
        #
        # return all_subscriptions
        pass

    async def get_subscription(self, subscription_id: str) -> Optional[Subscription]:
        """Получить подписку по ID (ищет на всех серверах)"""
        # for server in await self.server_pool.get_all_servers():
        #     try:
        #         subscription = await server.get_subscription(subscription_id)
        #         if subscription:
        #             return subscription
        #     except Exception as e:
        #         self.logger.error(f"Error searching subscription on {server.name}: {e}")

        pass

    async def change_traffic(self, uid: str, add_gb: int) -> bool:
        return False

    async def attach(self, uid: str, inbounds: list[int], server_name: str) -> bool:
        server = self.server_pool.get_server(server_name)
        if server:
            return await server.attach(uid=uid, inbounds=inbounds)
        else:
            self.logger.error(f"Attaching {uid} to {inbounds} on {server_name} failed!")
            return False
    
    async def attach_bulk(self, uidAr: list[str], inbounds: list[int], server_name: str) -> bool:
        server = self.server_pool.get_server(server_name)
        if server:
            return await server.attach_bulk(uidAr=uidAr, inbounds=inbounds)
        else:
            self.logger.error(f"Attaching {uidAr} to {inbounds} on {server_name} failed!")
            return False

    
    async def detach(self, uid: str, inbounds: list[int], server_name: str) -> bool:
        server = self.server_pool.get_server(server_name)
        if server:
            return await server.detach(uid=uid, inbounds=inbounds)
        else:
            self.logger.error(f"Detaching {uid} to {inbounds} on {server_name} failed!")
            return False

    
    async def detach_bulk(self, uidAr: list[str], inbounds: list[int], server_name: str) -> bool:
        server = self.server_pool.get_server(server_name)
        if server:
            return await server.detach_bulk(uidAr=uidAr, inbounds=inbounds)

        else:
            self.logger.error(f"Detaching {uidAr} to {inbounds} on {server_name} failed!")
            return False

    async def increase_traffic(self, email: str, total: int) -> int | None:
        """
        increasing traffic limit on total bytes
        :param email:
        :param total:
        :return: int(new total_bytes) (in bytes) || None if error
        """
        new_total = await self.server_pool.increase_traffic(email=email, total_bytes=total)
        if new_total:
            self.logger.info(f"Traffic on {email} increased to {new_total} bytes")
            return new_total
        else:
            self.logger.error(f"Increasing traffic limit on {email} failed!")
            return None

    async def set_traffic(self, email: str, total: int) -> bool:
        """
        set traffic limit on total bytes
        :param email:
        :param total:
        :return: int(new totalGB) (in bytes)
        """

        status = await self.server_pool.set_traffic(email=email, total_bytes=total)
        if status:
            self.logger.info(f"Traffic on {email} increased to {total / (1024**3)} bytes")
            return True
        else:
            self.logger.error(f"Increasing traffic limit on {email} failed!")
            return False