"""Ввод промокода клиентом. Проверки и текст ответа даёт backend."""
from html import escape

from aiogram import F, Router, types
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import bot.texts as text
from bot.keyboards import KeyboardManager as KBM
from bot.utils import HTTPClient

router = Router()


class PromoInput(StatesGroup):
    waiting_code = State()


@router.callback_query(F.data == "promo")
async def ask_code(callback_query: types.CallbackQuery, state: FSMContext):
    await state.set_state(PromoInput.waiting_code)
    await callback_query.message.edit_text(text.TEXT_PROMO_ASK, reply_markup=KBM.promo_keyboard(), parse_mode="HTML")
    await callback_query.answer()


# Команды («/...») сюда не попадают и работают как обычно
@router.message(StateFilter(PromoInput.waiting_code), F.text, ~F.text.startswith("/"))
async def redeem_code(message: types.Message, state: FSMContext, backend_client: HTTPClient):
    code = message.text.strip()
    if len(code) > 64:
        await message.answer("⚠️ Такого промокода нет", reply_markup=KBM.promo_keyboard())
        return
    response = await backend_client.post(url="/promo/redeem", json={"tg_id": message.from_user.id, "code": code})
    if response is not None and response.status_code == 200:
        await state.clear()
        await message.answer(f"✅ {escape(response.json()['message'])}", reply_markup=KBM.promo_done_keyboard(),
                             parse_mode="HTML")
        return
    if response is not None and response.status_code in (403, 404, 409, 429):
        reason = f"⚠️ {response.json()['detail']}"
    else:
        reason = "❌ Не удалось проверить промокод. Попробуйте позже."
    # Остаёмся в ожидании кода: можно сразу прислать другой
    await message.answer(reason, reply_markup=KBM.promo_keyboard())
