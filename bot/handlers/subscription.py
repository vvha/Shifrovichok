import httpx
from aiogram import Router, types
from bot.keyboards import KeyboardManager as KBM
import bot.texts as text
from bot.config import Config
from bot.utils import HTTPClient
from datetime import datetime

router = Router()

PERIOD_CONFIG = {
    "1": {"price": 179, "plan": "MONTH_1", "label": "1 месяц — 179 ₽"},
    "3": {"price": 499, "plan": "MONTH_3", "label": "3 месяца — 499 ₽"},
    "6": {"price": 999, "plan": "MONTH_6", "label": "6 месяцев — 999 ₽"},
}

METHODS = {
    "card": 10,  # METHOD_CARDS_RUB
    "sbp": 2,    # METHOD_SBP_QR
}


async def _call_payment_api(
    tg_id: int,
    period: str,
    method: int,
    payment_url: str,
) -> str | None:
    config = PERIOD_CONFIG[period]
    payload = {
        "tg_id": tg_id,
        "uid": 0,
        "period": config["plan"],
        "sum": config["price"],
        "method": method,
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(
            url=f"{payment_url}/webhook/payment/create_payment",
            json=payload,
        )
    if response.status_code == 200:
        return response.json().get("payment_url")
    return None


@router.callback_query(lambda c: c.data == "my_subscription")
async def profile(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tg_id = callback_query.from_user.id
    async with backend_client:
        try:
            response = await backend_client.get(url=f"/subscriptions/{tg_id}")
            sub = response.json()
            if response.status_code != 200:
                raise Exception("Subscription not found")

            expiry_datetime = datetime.fromisoformat(sub["expiryTime"])

            if expiry_datetime.tzinfo is not None:
                expiry_datetime = expiry_datetime.replace(tzinfo=None)

            expiry_date = expiry_datetime.strftime("%d.%m.%Y %H:%M")
            days_left = (expiry_datetime - datetime.now()).days

            sub_url = f"{Config.SUB_CONV_URL}{sub['subId']}"
            is_active = sub["enable"]
            await callback_query.message.edit_text(
                text=text.get_profile_text(is_active, sub_url, expiry_date, days_left),
                reply_markup=KBM.profile(sub_url), parse_mode="HTML"
            )
        except Exception as e:
            print(str(e))
            await select_period(callback_query)


@router.callback_query(lambda c: c.data == "periods")
async def select_period(callback_query: types.CallbackQuery):
    await callback_query.message.edit_text(
        text=text.TEXT_SELECT_PERIOD,
        reply_markup=KBM.period_keyboard(),
        parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(lambda c: c.data in ("period_1", "period_3", "period_6"))
async def select_period(callback_query: types.CallbackQuery):
    period = callback_query.data.split("_")[-1]
    cfg = PERIOD_CONFIG[period]
    await callback_query.message.delete()
    await callback_query.message.answer(
        text=f"{text.TEXT_SELECT_METHOD}\n\n<b>{cfg['label']}</b>",
        reply_markup=KBM.method_keyboard(period),
        parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(lambda c: c.data.startswith("card_"))
async def card_pay(callback_query: types.CallbackQuery, payment_url: str):
    period = callback_query.data.split("_")[-1]
    tg_id = callback_query.from_user.id
    await callback_query.answer()

    url = await _call_payment_api(
        tg_id=tg_id,
        period=period,
        method=METHODS["card"],
        payment_url=payment_url,
    )

    if url:
        await callback_query.message.answer(
            text="Для оплаты перейдите по ссылке ниже:",
            reply_markup=types.InlineKeyboardMarkup(
                inline_keyboard=[
                    [types.InlineKeyboardButton(text="💳 Оплатить картой", url=url)],
                    [types.InlineKeyboardButton(text="⬅️ Назад", callback_data="periods")],
                ]
            ),
        )
    else:
        await callback_query.message.answer(
            text="Не удалось создать ссылку для оплаты. Попробуйте позже.",
            reply_markup=KBM.back_keyboard(),
        )


@router.callback_query(lambda c: c.data.startswith("platega_sbp_"))
async def sbp_pay(callback_query: types.CallbackQuery, payment_url: str):
    period = callback_query.data.split("_")[-1]
    tg_id = callback_query.from_user.id
    await callback_query.answer(text="создание ссылки на оплату... ⏳", show_alert=False)
    try:
        url = await _call_payment_api(
            tg_id=tg_id,
            period=period,
            method=METHODS["sbp"],
            payment_url=payment_url,
        )
        if url:
            await callback_query.message.edit_text(
                text="Для оплаты перейдите по ссылке ниже:",
                reply_markup=types.InlineKeyboardMarkup(
                    inline_keyboard=[
                        [types.InlineKeyboardButton(text="📲 Оплатить через СБП или QR", url=url)],
                        [types.InlineKeyboardButton(text="⬅️ Назад", callback_data="periods")],
                    ]
                ),
            )
        else:
            raise Exception()
    except Exception as e:
        await callback_query.message.edit_text(
            text="Не удалось создать ссылку для оплаты. Попробуйте позже.",
            reply_markup=KBM.back_keyboard(),
        )
