from aiogram import Bot, Router, types, F

import bot.texts as text
from bot.keyboards import KeyboardManager as KBM
from bot.models import ReferralStats
from bot.utils import HTTPClient

router = Router()

REFERRAL_PREFIX = "ref_"


def parse_referrer(start_args: str | None) -> int | None:
    """tg_id пригласившего из параметра /start ref_<tg_id>."""
    if not start_args or not start_args.startswith(REFERRAL_PREFIX):
        return None
    value = start_args.removeprefix(REFERRAL_PREFIX)
    if not (value.isascii() and value.isdigit() and len(value) <= 18):
        return None
    return int(value)


@router.callback_query(F.data == "referral")
async def referral_menu(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    async with backend_client:
        response = await backend_client.get(url=f"/referrals/{callback_query.from_user.id}")
    if response is None or not response.is_success:
        await callback_query.answer("Не удалось загрузить статистику. Попробуйте позже.", show_alert=True)
        return

    stats = ReferralStats.model_validate(response.json())
    await callback_query.message.edit_text(
        text.get_referral_text(**stats.model_dump()),
        reply_markup=KBM.referral_keyboard(), parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(F.data == "referral_link")
async def referral_link(callback_query: types.CallbackQuery, bot: Bot):
    me = await bot.me()
    link = f"https://t.me/{me.username}?start={REFERRAL_PREFIX}{callback_query.from_user.id}"
    await callback_query.message.edit_text(
        text.get_referral_link_text(link),
        reply_markup=KBM.referral_back_keyboard(), parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(F.data == "referral_terms")
async def referral_terms(callback_query: types.CallbackQuery):
    await callback_query.message.edit_text(
        text.TEXT_REFERRAL_TERMS,
        reply_markup=KBM.referral_back_keyboard(), parse_mode="HTML",
    )
    await callback_query.answer()
