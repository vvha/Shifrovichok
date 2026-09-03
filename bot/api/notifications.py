from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import JSONResponse
from datetime import datetime
import logging
from bot.api.BaseModels import ExpiringNotificationPayload, Client, IncreaseNotificationPayload, AdminNotifyPayload
from bot.bot_manager import BotManager
import bot.utils.dt as dt_formatter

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
        await bot.send_message(tg_id=data.client_id, text=message)

        admin_text = (f"Трафик пользователя {data.client_id} увеличен\n\n"
                      f"Остаток трафика: {data.totalGB}\n\n")
        await bot.send_message_to_admin(text=admin_text)
        return JSONResponse(status_code=200, content="Ok")
    except Exception as e:
        logger.error(f"Increase error {e}")
        raise HTTPException(status_code=400, detail="Increase error")

@router.post("/increase_notify/error")
async def increase_notify_error(data: Client, request:Request):
    try:
        bot: BotManager = get_bot(request)
        admin_text = (f"Ошибка увеличения трафика пользователя {data.client_id}\n")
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
