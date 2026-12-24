"""Перевыпуск ссылки подписки: общий код для бота и сайта."""
import logging
import math

from fastapi import HTTPException, Request

from backend.services.SubscriptionService import NoSubscription, SubscriptionDisabled
from backend.services.interfaces import AccountDto

logger = logging.getLogger("Reissue")


async def reissue(request: Request, account: AccountDto, by_admin: bool) -> dict:
    limiter = request.app.state.reissue_limiter
    # Админ не ограничен и не расходует попытки клиента
    wait = 0 if by_admin else limiter.take(account.clientId)
    if wait:
        raise HTTPException(status_code=429, detail=(
            f"Перевыпустить ссылку можно не чаще {limiter.limit} раз в сутки. "
            f"Попробуйте через {math.ceil(wait / 3600)} ч."))
    try:
        sub, devices_cleared = await request.app.state.sub_service.reissue(account.clientId, by_admin)
    except Exception as e:
        if not by_admin:
            limiter.refund(account.clientId)
        if isinstance(e, NoSubscription):
            raise HTTPException(status_code=404, detail="Подписки нет")
        if isinstance(e, SubscriptionDisabled):
            raise HTTPException(status_code=409, detail="Подписка отключена. Напишите в поддержку.")
        logger.exception(f"Ошибка перевыпуска ссылки клиента {account.clientId}")
        raise HTTPException(status_code=502, detail="Не удалось перевыпустить ссылку. Попробуйте позже.")
    return {"url": sub.url, "devicesCleared": devices_cleared}
