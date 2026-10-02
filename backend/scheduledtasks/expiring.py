from datetime import timedelta, datetime, UTC

from backend.services.SubscriptionService import SubscriptionService
from backend.services.interfaces import IVPNManager, Subscription
from backend.services.vpn_management.VPNManager import VPNManager
import logging

logger = logging.getLogger("Expiring Handler")


class ExpiringTaskHandler:

    async def check_expiring(days: int):
        # Логируем старт проверки подписок
        logger.info("Started checking")

        # Получаем singleton-экземпляр VPNManager
        sub_service: SubscriptionService = VPNManager.get_instance()

        # Получаем список подписок,
        # истекающих через указанное количество дней
        subs = await sub_service.get_expired_subscriptions(days_threshold=days)
        # Список подписок, по которым нужно отправить уведомление
        subs_to_notify = list()

        # Проходимся по всем найденным подпискам
        for sub in subs:
            # если подписка с автоплатежом, то скипаем оповещения
            if await sub_service.is_autorenew(sub_id=sub["subscription_id"]):
                print(sub["subscription_id"])
                continue
            # Проверяем дату последнего уведомления
            last_notify_date = await sub_service.check_last_notify_date(sub_id=sub["subscription_id"])

            # Если уведомление ещё никогда не отправлялось
            if last_notify_date is None:
                # Создаём или обновляем запись об уведомлении
                await sub_service.add_or_update_notified(sub_id=sub["subscription_id"])
                # Добавляем подписку в список на уведомление
                subs_to_notify.append(sub)
            else:
                # Проверяем:
                # прошло ли больше суток с прошлого уведомления
                if datetime.now(UTC) - last_notify_date > timedelta(days=1):
                    # Обновляем дату последнего уведомления
                    await sub_service.add_or_update_notified(sub_id=sub["subscription_id"])
                    # Добавляем подписку в список на уведомление
                    subs_to_notify.append(sub)
        # Логируем итоговый список подписок для уведомления
        logger.info(f"subscriptions to notify: "f"{subs_to_notify or 'No subscriptions'}")
        # Если есть подписки для уведомления — отправляем уведомления пользователям
        if subs_to_notify:
            await sub_service.notify(data=subs_to_notify)
