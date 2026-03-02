from fastapi import APIRouter, Request, HTTPException
from datetime import datetime
import logging
from bot.api.Expired import ExpiringNotificationPayload, Client
from bot.bot_manager import BotManager

logger = logging.getLogger("BOT API")
logger.setLevel(logging.INFO)

router = APIRouter(prefix="/bot/api")

def get_bot(request):
    return request.app.state.bot


@router.post("/expires")
async def send_expires(data: ExpiringNotificationPayload, request: Request):
    bot: BotManager = get_bot(request)
    for client in data.clients:
        message = (f"📳\nОсталось {client.days_remaining} дня до конца подписки.\n\n"
                   f"Продлите подписку заранее, чтобы сохранить доступ к сервису!🛜\n\n"
                   f"Для этого перейдите в пункт \"Оформить подписку\" и следуйте инструкции")
        await bot.send_message(tg_id=client.client_id, text=message)
    return {"stastus": "ok"}


@router.post("/expired")
async def send_notify(data: ExpiringNotificationPayload, request: Request):
    bot: BotManager = get_bot(request)
    err_id = list()
    for client in data.clients:
        message = (f"‼️\nСрок действия подписки закончился🥲\n"
                   f"Продлите подписку, чтобы сохранить доступ к сервису!🛜\n\n"
                   f"Для этого перейдите в пункт \"Оформить подписку\" и следуйте инструкции")
        try:
            await bot.send_message(tg_id=client.client_id, text=message)
        except:
            err_id.append(client.client_id)
    if err_id:
        logger.warning(f"Messages didnt sent to users: {err_id}")
        raise HTTPException(status_code=500, detail=f"Messages didnt sent to users: {err_id}")
    return {"status": "ok"}


@router.post("/issued_sub")
async def issued_sub(data: Client, request: Request):
    bot: BotManager = get_bot(request)
    #TODO
    expiry_date = "N"
    message = (f"\nПодписка успешно оформлена до {expiry_date}\n\n"
               f"Спасибо, что выбрали меня!😊")
    await bot.send_message(tg_id=data.client_id, text=message)


@router.post("/renew")
async def renewed_sub(data: Client, request: Request):
    bot: BotManager = get_bot(request)

    message = (f"\nПодписка успешно продлена до {5}\n\n"
               f"Спасибо, что выбрали меня!😊")
    await bot.send_message(tg_id=data.client_id, text=message)


