import httpx
from aiogram import Router, types
from bot.keyboards import KeyboardManager as KBM
import bot.texts as text
from bot.config import Config
from datetime import datetime
import time

router = Router()


@router.callback_query(lambda c: c.data == "my_subscription")
async def profile(callback_query: types.CallbackQuery, backend_url: str):
    tg_id = callback_query.from_user.id

    async with (httpx.AsyncClient() as client):
        try:
            response = await client.get(url=f"{backend_url}/subscriptions/{tg_id}")
            sub = response.json()
            if "status_code" in sub:
                raise Exception("Subscription not found")
            expiry_date = datetime.fromisoformat(
                sub["expires_at"].replace('Z', '+00:00')
            ).strftime("%Y.%m.%d")

            sub_url = f"{Config.SUB_CONV_URL}{sub['sub_id']}"
            await callback_query.message.delete()
            await callback_query.message.answer(
                text=text.get_profile_text(sub_url, expiry_date),
                reply_markup=KBM.profile(), parse_mode="HTML"
            )
        except Exception as e:
            print(str(e))
            await pay_for_sub(callback_query)


@router.callback_query(lambda c: c.data == "subscribe")
async def pay_for_sub(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(
        text=text.TEXT_SUBSCRIBE, reply_markup=KBM.payment_tribute(), parse_mode="HTML"
    )
    await callback_query.answer()

