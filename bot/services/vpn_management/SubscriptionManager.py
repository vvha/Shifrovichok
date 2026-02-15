from typing import List, Optional
import logging
import datetime
from bot.services.vpn_management.interfaces import (
    ISubscriptionManager, IServerPool,
    Subscription, SubscriptionPeriod
)


class SubscriptionManager(ISubscriptionManager):
    """Менеджер подписок с балансировкой по серверам"""

    def __init__(self, server_pool: IServerPool):
        self.server_pool = server_pool

        self.logger = logging.getLogger("SubscriptionManager")

    async def create_subscription(self, user_id: str, sub_id: str, plan: SubscriptionPeriod) -> dict:
        """Создать подписку на оптимальном сервере"""
        # Создаем подписку на сервере
        subscription = await self.server_pool.create_subscription(user_id, sub_id, plan)
        self.logger.info(f"Created subscription {sub_id} user id: {user_id}")
        result = {
            "subId": subscription.subId,
            "uid": subscription.id,
            "tg_id": subscription.tgId,
            "expires_at": datetime.datetime.fromtimestamp(subscription.expiryTime/1000)
        }
        return result

    async def renew_subscription(self, subscription_id: str, plan: SubscriptionPeriod) -> bool:
        """Продлить подписку"""

        status = await self.server_pool.renew_subscription(subId=subscription_id, plan=plan)
        self.logger.info(f"Подписка {subscription_id} обновлена на {plan.days} дней")
        if status:
            print(f"Подписка {subscription_id} обновлена на {plan.days} дней")
        else:
            print("ошибка")
        return status

    async def remove_subscription(self, subscription_id: str) -> bool:
        try:
            uid = await self.server_pool.get_subscription(sub_id=subscription_id)
            uid = uid[0].id
            """Удалить подписку"""
            status = await self.server_pool.remove_subscription(uid=uid)
            return status
        except Exception as e:
            self.logger.error(str(e))
            return False

    async def disable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        return True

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
