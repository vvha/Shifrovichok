import aiogram
from aiogram.exceptions import TelegramBadRequest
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


@router.post("/expires")
async def send_expires(data: ExpiringNotificationPayload, request: Request):
    bot: BotManager = get_bot(request)
    failed_tgIds = []
    for client in data.clients:
        message = ""
        match client.days_remaining():
            case 0:
                message = (f"📳 ОСТАЛСЯ ОДИН ДЕНЬ\n\nСегодня ваша подписка закончится!!!\n\n"
                           f"Продлите подписку, чтобы сохранить доступ к сервису!🛜\n\n")
            case _:
                message = (f"📳 ВНИМАНИЕ!\n\nОсталось дней до конца подписки: {client.days_remaining()}.\n\n"
                           f"Продлите подписку заранее, чтобы сохранить доступ к сервису!🛜\n\n")

        logger.info(client.tgId)
        try:
            status = await bot.send_message(tg_id=client.tgId, text=message, buttons=KBM.profile())
        except TelegramBadRequest:
            failed_tgIds.append(client.tgId)

    if failed_tgIds:
        logger.warning(f"Messages didnt sent to users: {failed_tgIds}")
        await bot.send_message_to_admin(text=f"Ошибка отправки сообщения пользователям: {failed_tgIds}")

    return {"status": "ok"}


@router.post("/expired")
async def send_notify(data: ExpiringNotificationPayload, request: Request):
    bot: BotManager = get_bot(request)
    err_id = list()
    for client in data.clients:
        message = (f"‼️БЕДА \nСрок действия подписки закончился🥲\n"
                   f"Продлите подписку, чтобы сохранить доступ к сервису!🛜\n\n"
                   f"Для этого перейдите в пункт \"Моя подписка\" и следуйте инструкции")
        try:
            await bot.send_message(tg_id=client.tgId, text=message)
        except Exception as e:
            err_id.append(client.tgId)
    if err_id:
        logger.warning(f"Messages didnt sent to users: {err_id}")
        raise HTTPException(status_code=500, detail=f"Messages didn`t sent to users: {err_id}")
    return {"status": "ok"}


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
