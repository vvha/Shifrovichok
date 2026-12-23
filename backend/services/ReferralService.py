import asyncio
import logging
from collections import defaultdict

from backend.services.SubscriptionService import SubscriptionService
from backend.services.interfaces import IDBManager

# 1 неделя за каждый оплаченный рефералом месяц
REWARD_DAYS_PER_MONTH = 7


class ReferralService:
    def __init__(self, db: IDBManager, sub_service: SubscriptionService) -> None:
        self._db = db
        self._sub_service = sub_service
        # Чтобы два начисления одному человеку не посчитали срок от одной и той же даты
        self._locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.logger = logging.getLogger("ReferralService")

    async def reward_for_payment(self, transaction_id: str) -> None:
        referrer_tg_id = await self._db.add_referral_reward(transaction_id, REWARD_DAYS_PER_MONTH)
        if referrer_tg_id is not None:
            await self.apply_pending(referrer_tg_id)

    async def apply_pending(self, referrer_tg_id: int) -> None:
        """Начисляет все ожидающие бонусы. Неудачные остаются ждать следующего раза."""
        async with self._locks[referrer_tg_id]:
            reward_ids, days = await self._db.claim_pending_rewards(referrer_tg_id)
            if not days:
                return
            try:
                granted = await self._sub_service.grant_bonus_days(referrer_tg_id, days)
            except Exception:
                self.logger.exception(f"Не удалось начислить {days} дн. tg_id={referrer_tg_id}")
                granted = False
            if not granted:
                await self._db.release_rewards(reward_ids)

    async def get_stats(self, tg_id: int) -> dict:
        try:
            await self.apply_pending(tg_id)
        except Exception:
            self.logger.exception(f"Ошибка начисления бонусов tg_id={tg_id}")
        return await self._db.get_referral_stats(tg_id)
