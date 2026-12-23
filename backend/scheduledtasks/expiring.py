from datetime import timedelta, datetime, UTC
from typing import List

from backend.services.SubscriptionService import SubscriptionService
from backend.services.interfaces import ExpiringSubscriptionDto
import logging

logger = logging.getLogger("Expiring Handler")
logger.setLevel(logging.INFO)


class ExpiringTaskHandler:

    @staticmethod
    async def check_expiring(days: int, sub_service: SubscriptionService) -> None:
        logger.info("Started checking")

        subs: list[ExpiringSubscriptionDto] = await sub_service.get_expired_subscriptions(
            days_threshold=days
        )

        now = datetime.now(UTC)
        threshold = now - timedelta(days=1)
        subs_to_notify: list[ExpiringSubscriptionDto] = []
        subs_to_block: list[ExpiringSubscriptionDto] = []

        for sub in subs:
            if sub.autoRenew:
                logger.debug("sub %s has auto-renewing payment system", sub.subId)
                continue
            if (sub.lastNotify is None or sub.lastNotify < threshold) and sub.isActive:
                if sub.expireAt < now:
                    subs_to_block.append(sub)
                else:
                    subs_to_notify.append(sub)


        if not subs_to_notify:
            logger.info("subscriptions to notify: No subscriptions")
            return

        logger.info(
            "subscriptions to notify: %s",
            [s.subId for s in subs_to_notify],
        )

        try:
            status: bool = await sub_service.notify_many(subs=subs_to_notify)
            if not status:
                raise
        except Exception:
            logger.exception("notify failed")
            return

        # Обновляем last_notify ТОЛЬКО после успешной отправки,
        # одним batch-UPDATE.
        try:
            updated = await sub_service.mark_notified_many(
                sub_ids=[s.subId for s in subs_to_notify],
                when=now,
            )
            logger.info("marked notified: %s/%s", updated, len(subs_to_notify))
        except Exception:
            logger.exception("mark_notified_many failed")
