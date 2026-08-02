from typing import List, Optional
import logging
import datetime
from backend.services.interfaces import (
    ISubscriptionManager, IServerPool,
    Subscription, SubscriptionPeriod
)


class SubscriptionManager(ISubscriptionManager):
    """Менеджер подписок с балансировкой по серверам"""

    def __init__(self, server_pool: IServerPool):
        self.server_pool = server_pool

        self.logger = logging.getLogger("SubscriptionManager")
        self.logger.setLevel(logging.INFO)

    async def create_subscription(self, user_id: str, sub_id: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None) -> Subscription | None:
        """Создать подписку на оптимальном сервере"""
        # Создаем подписку на сервере
        subscription = await self.server_pool.create_subscription(user_id=user_id, subId=sub_id,
                                                                  expires_at=expires_at, plan=plan)
        self.logger.info(f"Created subscription {sub_id} user id: {user_id}")

        return subscription

    async def renew_subscription(self, subscription_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> bool:
        """Продлить подписку"""
        check = await self.server_pool.renew_subscription(subId=subscription_id, expires_at=expires_at, plan=plan)

        if check:
            if plan:
                self.logger.info(f"Подписка {subscription_id} обновлена на {plan.days} дней")
            else:
                self.logger.info(f"Подписка {subscription_id} обновлена до {expires_at}")
        else:
            self.logger.error(f"Ошибка обновления подписки {subscription_id}")
            return False
        return check

    async def remove_subscription(self, subscription_id: str) -> bool:
        try:
            uid = await self.server_pool.get_subscription(sub_id=subscription_id)
            uid = uid.id
            """Удалить подписку"""
            status = await self.server_pool.remove_subscription(uid=uid)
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

    
    async def attach(self, uid: str, inbounds: list[int], server_name: str) -> bool:
        server = self.server_pool.get_server(server_name)
        if server:
            status = await server.attach(uid=uid, inbounds=inbounds)
            if status:
                return True
            else:
                return False
        else:
            self.logger.error(f"Attaching {uid} to {inbounds} on {server_name} failed!")
            return False
    
    async def attach_bulk(self, uidAr: list[str], inbounds: list[int], server_name: str) -> bool:
        server = self.server_pool.get_server(server_name)
        if server:
            status = await server.attach_bulk(uidAr=uidAr, inbounds=inbounds)
            if status:
                return True
            else:
                return False
        else:
            self.logger.error(f"Attaching {uidAr} to {inbounds} on {server_name} failed!")
            return False

    
    async def detach(self, uid: str, inbounds: list[int], server_name: str) -> bool:
        server = self.server_pool.get_server(server_name)
        if server:
            status = await server.detach(uid=uid, inbounds=inbounds)
            if status:
                return True
            else:
                return False
        else:
            self.logger.error(f"Detaching {uid} to {inbounds} on {server_name} failed!")
            return False

    
    async def detach_bulk(self, uidAr: list[str], inbounds: list[int], server_name: str) -> bool:
        server = self.server_pool.get_server(server_name)
        if server:
            status = await server.detach_bulk(uidAr=uidAr, inbounds=inbounds)
            if status:
                return True
            else:
                return False
        else:
            self.logger.error(f"Detaching {uidAr} to {inbounds} on {server_name} failed!")
            return False
