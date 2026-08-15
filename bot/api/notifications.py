from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import JSONResponse
from datetime import datetime
import logging
from bot.api.BaseModels import ExpiringNotificationPayload, Client, IncreaseNotificationPayload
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
        message = (f"Трафик успешно увеличен\n\n"
                   f"Ваш остаток по трафику: {data.totalBG} ГБ\n")
        await bot.send_message(tg_id=data.client_id, text=message)
        admin_text = (f"Трафик пользователя {data.client_id} увеличен\n"
                      f"Остаток трафика: {data.totalBG}\n")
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
