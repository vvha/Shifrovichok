import aiogram
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import BufferedInputFile
from fastapi import APIRouter, Request, HTTPException, Form, File, UploadFile
from fastapi.responses import JSONResponse
import logging
from bot.api.BaseModels import Client, IncreaseNotificationPayload, AdminNotifyPayload, ExpiringNotificationPayload, \
    TrafficResetRequest
from bot.bot_manager import BotManager
from bot.keyboards import KeyboardManager as KBM

logger = logging.getLogger("BOT API")
logger.setLevel(logging.INFO)

router = APIRouter()

def get_bot(request):
    return request.app.state.bot

@router.post("/increase_notify")
async def increase_notify(data: IncreaseNotificationPayload, request:Request):
    try:
        bot: BotManager = get_bot(request)
        message = (f"🎉 Трафик пополнен!\n\n"
                   f"Теперь у вас: 📊 {data.totalGB}\n")
        await bot.send_message(tg_id=data.tgId, text=message)

        admin_text = (f"Трафик пользователя {data.tgId} увеличен\n\n"
                      f"Остаток трафика: {data.totalGB}\n\n")
        await bot.send_message_to_admin(text=admin_text)
        return JSONResponse(status_code=200, content="Ok")
    except Exception as e:
        logger.error(f"Increase error {e}")
        raise HTTPException(status_code=400, detail="Increase error")

@router.post("/traffic_reset")
async def increase_notify(data: TrafficResetRequest, request:Request):
    try:
        bot: BotManager = get_bot(request)
        message = f"🎉 Ура\n\nТрафик сброшен!\n\n"
        await bot.send_message(tg_id=data.tgId, text=message)

        admin_text = f"Трафик пользователя {data.tgId} Сброшен\n\n"
        await bot.send_message_to_admin(text=admin_text)
        return JSONResponse(status_code=200, content="Ok")
    except Exception as e:
        logger.error(f"Increase error {e}")
        raise HTTPException(status_code=400, detail="Increase error")

@router.post("/increase_notify/error")
async def increase_notify_error(data: Client, request:Request):
    try:
        bot: BotManager = get_bot(request)
        admin_text = f"Ошибка увеличения трафика пользователя {data.tgId}\n"
        await bot.send_message_to_admin(text=admin_text)
        return JSONResponse(status_code=200, content="Ok")
    except Exception as e:
        logger.error(f"Increase error {e}")
        raise HTTPException(status_code=400, detail="Increase error")


@router.post("/admin_notify")
async def admin_notify(payload: AdminNotifyPayload, request:Request):
    try:
        bot: BotManager = get_bot(request)
        await bot.send_message_to_admin(text=payload.message)
        return JSONResponse(status_code=200, content="Ok")
    except Exception as e:
        logger.error(f"Increase error {e}")
        raise HTTPException(status_code=400, detail="Increase error")

@router.post("/db_dump")
async def db_dump(request: Request, tg_id: int = Form(...), file: UploadFile = File(...)):
    try:
        bot: BotManager = get_bot(request)
        content = await file.read()
        await bot.get_bot().send_document(
            chat_id=tg_id,
            document=BufferedInputFile(content, filename=file.filename or "dump.sql.gz"),
            caption="🗄 Дамп БД",
        )
        return JSONResponse(status_code=200, content="Ok")
    except Exception as e:
        logger.error(f"DB dump send error: {e}")
        raise HTTPException(status_code=500, detail="DB dump send error")


async def _send_to_clients(request: Request, name: str, clients: list[Client], make_message, keyboard) -> dict:
    """Рассылает уведомление. Отказ по одному клиенту не мешает остальным, причина пишется в лог."""
    bot: BotManager = get_bot(request)
    failed: dict[int, str] = {}
    for client in clients:
        try:
            await bot.send_message(tg_id=client.tgId, text=make_message(client), buttons=keyboard)
            logger.info(f"{name}: sent to {client.tgId}")
        except TelegramForbiddenError as e:
            # Клиент заблокировал бота: обычное дело, админа не беспокоим
            logger.warning(f"{name}: not sent to {client.tgId}: {e}")
        except Exception as e:
            logger.error(f"{name}: not sent to {client.tgId}: {e}")
            failed[client.tgId] = str(e)

    if failed:
        reasons = "\n".join(f"{tg_id}: {reason}" for tg_id, reason in list(failed.items())[:10])
        await bot.send_message_to_admin(
            text=f"Ошибка отправки сообщения пользователям ({len(failed)}):\n{reasons}"[:4000])
    return {"status": "ok"}


def _days_left(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return f"остался {n} день"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"осталось {n} дня"
    return f"осталось {n} дней"


def _expires_text(client: Client) -> str:
    days = client.days_remaining()
    if days == 0:
        return ("⏳ Подписка заканчивается сегодня\n\n"
                "Сегодня истекает срок действия вашей подписки.\n"
                "Продлите её, чтобы не потерять доступ к серверам Шифровочка.\n\n"
                "🛜 Продлить подписку можно прямо сейчас!")
    return ("📳 Напоминаем о подписке\n\n"
            f"До окончания вашей подписки {_days_left(days)}.\n"
            "Продлите подписку заранее, чтобы пользоваться Шифровочком без перерывов.\n\n"
            "🛜 Не забудьте продлить доступ!")


@router.post("/expires")
async def send_expires(data: ExpiringNotificationPayload, request: Request):
    return await _send_to_clients(request, "expires", data.clients, _expires_text, KBM.profile())


@router.post("/expired")
async def send_notify(data: ExpiringNotificationPayload, request: Request):
    message = ("🔒 Срок действия подписки истёк\n\n"
               "Ваша подписка закончилась, и доступ к сервису приостановлен.\n"
               "Продлите подписку, чтобы восстановить доступ и продолжить пользоваться Шифровочком.\n\n"
               "🛜 Будем рады видеть вас снова!")
    return await _send_to_clients(request, "expired", data.clients, lambda _: message, KBM.notice_keyboard())


@router.post("/limited")
async def send_limited(data: ExpiringNotificationPayload, request: Request):
    message = ("📊 Трафик закончился\n\n"
               "Вы израсходовали весь трафик подписки, поэтому VPN временно не работает.\n"
               "Сбросьте трафик, чтобы продолжить пользоваться сервисом прямо сейчас.")
    return await _send_to_clients(request, "limited", data.clients, lambda _: message,
                                  KBM.notice_keyboard(reset_traffic=True))


@router.post("/issued_sub")
async def issued_sub(data: Client, request: Request):
    try:
        bot: BotManager = get_bot(request)
        expiry_date = data.expireAt.strftime("%d.%m.%Y %H:%M")
        message = (f"Подписка успешно оформлена до {expiry_date}\n\n"
                   f"Спасибо, что выбрали меня!😊")
        await bot.send_message(tg_id=data.tgId, text=message)
        admin_text = f"Подписка пользователя {data.tgId} оформлена до {expiry_date}"
        await bot.send_message_to_admin(text=admin_text)
    except Exception as e:
        logger.error(f"Renew error: {e}")
        raise HTTPException(status_code=500, detail=f"BOT API ERROR: {e}")


@router.post("/renew")
async def renewed_sub(data: Client, request: Request):
    try:
        bot: BotManager = get_bot(request)
        expiry_date = data.expireAt.strftime("%d.%m.%Y %H:%M")
        message = (f"Подписка успешно продлена до {expiry_date}\n\n"
                   f"Спасибо, что выбрали меня!😊")
        await bot.send_message(tg_id=data.tgId, text=message)
        admin_text = f"Подписка пользователя {data.tgId} продлена до {expiry_date}"
        await bot.send_message_to_admin(text=admin_text)
        return {"status": "success"}
    except Exception as e:
        logger.error(f"Renew error: {e}")
        raise HTTPException(status_code=500, detail=f"BOT API ERROR: {e}")
