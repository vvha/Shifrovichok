from datetime import timedelta, datetime, UTC
from backend.services.interfaces import IVPNManager
from backend.services.vpn_management.VPNManager import VPNManager
import logging

logger = logging.getLogger("Expiring Handler")


class ExpiringTaskHandler:

    @staticmethod
    async def check_expiring(days: int):
        logger.info("Stared checking")
        vpn_manager: IVPNManager = VPNManager.get_instance()
        subs = await vpn_manager.get_expired_subscriptions(days_threshold=days)
        subs_to_notify = list()
        for sub in subs:
            last_notify_date = await vpn_manager.check_last_notify_date(sub_id=sub["subscription_id"])
            if last_notify_date is None:
                await vpn_manager.add_or_update_notified(sub_id=sub["subscription_id"])
                subs_to_notify.append(sub)
            else:
                if datetime.now(UTC) - last_notify_date > timedelta(days=days):
                    await vpn_manager.add_or_update_notified(sub_id=sub["subscription_id"])
                    subs_to_notify.append(sub)

        logger.info(f"subscriptions to notify: {subs_to_notify or "No subscriptions"}")
        if subs_to_notify:
            await vpn_manager.notify(data=subs_to_notify)

