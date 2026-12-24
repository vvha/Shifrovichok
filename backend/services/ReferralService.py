import asyncio
import logging
import math
from collections import defaultdict

from backend.services.SubscriptionService import SubscriptionService
from backend.services.interfaces import IDBManager

# Пригласившему: дней подписки за каждый оплаченный рефералом месяц
REWARD_DAYS_PER_MONTH = 4
# Приглашённому: скидка на первую оплату подписки, %
REFERRAL_DISCOUNT_PERCENT = 15


def discounted_price(price: float, percent: int) -> float:
    """Округляем вниз до рубля: скидка получается не меньше обещанной."""
    return min(price, max(1.0, float(math.floor(price * (100 - percent) / 100 + 1e-9))))


class ReferralService:
    def __init__(self, db: IDBManager, sub_service: SubscriptionService) -> None:
        self._db = db
        self._sub_service = sub_service
        # Чтобы два начисления одному человеку не посчитали срок от одной и той же даты
        self._locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.logger = logging.getLogger("ReferralService")

    async def reward_for_payment(self, transaction_id: str) -> None:
        referrer_id = await self._db.add_referral_reward(transaction_id, REWARD_DAYS_PER_MONTH)
        if referrer_id is not None:
            await self.apply_pending(referrer_id)

    async def apply_pending(self, referrer_id: int) -> None:
        """Начисляет все ожидающие бонусы. Неудачные остаются ждать следующего раза."""
        async with self._locks[referrer_id]:
            reward_ids, days = await self._db.claim_pending_rewards(referrer_id)
            if not days:
                return
            try:
                granted = await self._sub_service.grant_bonus_days(referrer_id, days)
            except Exception:
                self.logger.exception(f"Не удалось начислить {days} дн. client_id={referrer_id}")
                granted = False
            if not granted:
                await self._db.release_rewards(reward_ids)

    async def discount_for(self, client_id: int) -> int:
        """Скидка клиента на следующую оплату подписки, %. 0 - скидки нет."""
        return REFERRAL_DISCOUNT_PERCENT if await self._db.has_referral_discount(client_id) else 0

    async def get_stats(self, client_id: int) -> dict:
        try:
            await self.apply_pending(client_id)
        except Exception:
            self.logger.exception(f"Ошибка начисления бонусов client_id={client_id}")
        return {
            **await self._db.get_referral_stats(client_id),
            # Условия программы: тексты в боте и на сайте берут числа отсюда
            "days_per_month": REWARD_DAYS_PER_MONTH,
            "discount_percent": REFERRAL_DISCOUNT_PERCENT,
            "my_discount": await self.discount_for(client_id),
        }
