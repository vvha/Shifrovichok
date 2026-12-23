import logging

from aiogram import Router, types, F

import bot.texts as text
from bot.config import Config
from bot.utils import HTTPClient

config = Config()
router = Router()
logger = logging.getLogger(__name__)


@router.callback_query(F.data == "cabinet")
async def open_cabinet(callback: types.CallbackQuery, backend_client: HTTPClient):
    # Ссылка даёт вход в аккаунт, поэтому только в личном чате
    if callback.message.chat.type != "private":
        await callback.answer("Откройте личный чат с ботом", show_alert=True)
        return
    async with backend_client:
        response = await backend_client.post(url="/auth/bot-link", json={"tg_id": callback.from_user.id})
    if response is None or response.status_code != 200:
        await callback.answer("Кабинет временно недоступен. Попробуйте позже.", show_alert=True)
        return
    url = f"{config.WEB_URL}/enter#token={response.json()['token']}"
    await callback.message.answer(
        text.TEXT_CABINET,
        reply_markup=types.InlineKeyboardMarkup(
            inline_keyboard=[[types.InlineKeyboardButton(text=text.BUTTON_OPEN_CABINET, url=url)]]),
    )
    await callback.answer()
