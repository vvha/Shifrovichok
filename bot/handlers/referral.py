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


async def _load_stats(callback_query: types.CallbackQuery, backend_client: HTTPClient) -> ReferralStats | None:
    """Статистика и условия программы. При ошибке сам отвечает пользователю."""
    async with backend_client:
        response = await backend_client.get(url=f"/referrals/{callback_query.from_user.id}")
    if response is None or not response.is_success:
        await callback_query.answer("Не удалось загрузить статистику. Попробуйте позже.", show_alert=True)
        return None
    return ReferralStats.model_validate(response.json())


@router.callback_query(F.data == "referral")
async def referral_menu(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    stats = await _load_stats(callback_query, backend_client)
    if stats is None:
        return
    await callback_query.message.edit_text(
        text.get_referral_text(**stats.model_dump(exclude={"my_discount"})),
        reply_markup=KBM.referral_keyboard(), parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(F.data == "referral_link")
async def referral_link(callback_query: types.CallbackQuery, bot: Bot, backend_client: HTTPClient):
    stats = await _load_stats(callback_query, backend_client)
    if stats is None:
        return
    me = await bot.me()
    link = f"https://t.me/{me.username}?start={REFERRAL_PREFIX}{callback_query.from_user.id}"
    await callback_query.message.edit_text(
        text.get_referral_link_text(link, stats.discount_percent),
        reply_markup=KBM.referral_back_keyboard(), parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(F.data == "referral_terms")
async def referral_terms(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    stats = await _load_stats(callback_query, backend_client)
    if stats is None:
        return
    await callback_query.message.edit_text(
        text.get_referral_terms(stats.days_per_month, stats.discount_percent),
        reply_markup=KBM.referral_back_keyboard(), parse_mode="HTML",
    )
    await callback_query.answer()
