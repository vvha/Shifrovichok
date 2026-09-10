import httpx
from aiogram import Router, types
from bot.keyboards import KeyboardManager as KBM
import bot.texts as text
from bot.config import Config
from bot.utils import HTTPClient, bytes2gb, is_admin
from datetime import datetime

config = Config()

router = Router()

PERIOD_CONFIG = {
    "1": {"price": 179, "plan": "MONTH_1", "label": "1 месяц — 179 ₽"},
    "3": {"price": 499, "plan": "MONTH_3", "label": "3 месяца — 499 ₽"},
    "6": {"price": 849, "plan": "MONTH_6", "label": "6 месяцев — 859 ₽"},
}

TRAFFIC_TARIFF = {
    "5": {"price": 30, "plan": "5", "label": "5 ГБ — 30₽"},
    "10": {"price": 50, "plan": "10", "label": "10 ГБ —  50₽"},
    "20": {"price": 90, "plan": "20", "label": "20 ГБ — 90 ₽"},
}

METHODS = {
    "card": 10,  # METHOD_CARDS_RUB
    "sbp": 2,    # METHOD_SBP_QR
}


async def _call_payment_api(
        tg_id: int, transaction_type: str, method: int,
        payment_url: str, period: str = "", total_gb: str = ""
) -> str | None:
    payload = {}
    if period:
        config = PERIOD_CONFIG[period]
        payload = {
            "tg_id": tg_id,
            "transaction_type": transaction_type,
            "plan": config["plan"],
            "sum": config["price"],
            "method": method,
        }
    elif total_gb:
        config = TRAFFIC_TARIFF[total_gb]
        payload = {
            "tg_id": tg_id,
            "transaction_type": transaction_type,
            "totalGB": int(config["plan"]),
            "sum": config["price"],
            "method": method,
        }
    async with httpx.AsyncClient() as client:
        response = await client.post(
            url=f"{payment_url}/webhook/create_payment",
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
            if response.status_code not in [200, 201]:
                raise Exception("Subscription not found")
            expiry_datetime = datetime.fromisoformat(sub["expiryTime"])

            if expiry_datetime.tzinfo is not None:
                expiry_datetime = expiry_datetime.replace(tzinfo=None)

            expiry_date = expiry_datetime.strftime("%d.%m.%Y %H:%M")
            days_left = (expiry_datetime - datetime.now()).days

            sub_url = f"{Config.SUB_CONV_URL}{sub['subId']}"
            is_active = sub["enable"]
            traffic_left = bytes2gb((sub["totalGB"] - sub["usedTraffic"]) or 0)

            await callback_query.message.edit_text(
                text=text.get_profile_text(is_active, sub_url, expiry_date, days_left, traffic_left),
                reply_markup=KBM.profile(sub_url), parse_mode="HTML"
            )
        except Exception as e:
            await callback_query.message.edit_text(
                text=text.get_profile_text(),
                reply_markup=KBM.profile(), parse_mode="HTML"
            )
            await callback_query.answer(text="У вас нет подписки. Сначала оформите её.\n\nЕсли это ошибка - обратитесь в тех. Поддержку 💻", show_alert=True)

@router.callback_query(lambda c: c.data == "trial")
async def create_trial(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tg_id = callback_query.from_user.id

    await callback_query.message.edit_text(text="создание пробной подписки... ⏳")
    async with backend_client:
        try:
            response = await backend_client.post(url=f"/subscriptions", json={"tg_id": tg_id, "period": "DAYS_3"})
            admin_msg = f"Пробная подписка клиента {tg_id} активирована" if response.status_code == 200 else f"Ошибка при создании подписки {tg_id}"
            if not (response.status_code == 200):
                raise Exception(f"{response.status_code}, {response.json}")
            for admin in config.ADMIN_IDS:
                    await callback_query.bot.send_message(chat_id=admin, text=admin_msg)
            await callback_query.message.edit_text(text=text.START_TRIAL, reply_markup=KBM.main_keyboard(is_admin(tg_id)), parse_mode="HTML")
        except Exception as e:
            await callback_query.message.edit_text(text=text.TEXT_START, reply_markup=KBM.main_keyboard(is_admin=is_admin(tg_id)), parse_mode="HTML")
            await callback_query.answer(text="🚫 Ошибка создания пробной подписки.\nУже работаем над этим", show_alert=True)
            admin_msg = f"🚫 Ошибка создания пробной подписки у пользователя {tg_id}\n\nОшибка:\n{str(e)}"
            for admin in config.ADMIN_IDS:
                await callback_query.bot.send_message(chat_id=admin, text=admin_msg)


@router.callback_query(lambda c: c.data == "periods")
async def select_period(callback_query: types.CallbackQuery):
    await callback_query.message.edit_text(
        text=text.TEXT_SELECT_PERIOD,
        reply_markup=KBM.period_keyboard(),
        parse_mode="HTML",
    )
    await callback_query.answer()

@router.callback_query(lambda c: c.data == "traffic")
async def select_traffic(callback_query: types.CallbackQuery):
    await callback_query.message.edit_text(
        text=text.TEXT_SELECT_TRAFFIC_AMOUNT,
        reply_markup=KBM.traffic_keyboard(),
        parse_mode="HTML"
    )
    await callback_query.answer()


@router.callback_query(lambda c: c.data.startswith(("subscription_", "traffic_")))
async def selected(callback_query: types.CallbackQuery):

    transaction_type = callback_query.data.split("_")[0]
    value = callback_query.data.split("_")[1]
    cfg = {}
    match transaction_type:
        case "subscription":
            cfg = PERIOD_CONFIG.get(value)
        case "traffic":
            cfg = TRAFFIC_TARIFF.get(value)
    await callback_query.message.delete()
    await callback_query.message.answer(
        text=f"{text.TEXT_SELECT_METHOD}\n\n<b>{cfg['label']}</b>",
        reply_markup=KBM.method_keyboard(transaction_type=transaction_type, value=value),
        parse_mode="HTML",
    )
    await callback_query.answer()

# @router.callback_query(lambda c: c.data.startswith("gb_"))
# async def selected_traffic(callback_query: types.CallbackQuery):
#     traffic_amount = callback_query.data.split("_")[-1]
#     cfg = TRAFFIC_TARIFF[traffic_amount]
#     await callback_query.message.delete()
#     await callback_query.message.answer(
#         text=f"{text.TEXT_SELECT_METHOD}\n\n<b>{cfg['label']}</b>",
#         reply_markup=KBM.method_keyboard(period),
#         parse_mode="HTML",
#     )
#     await callback_query.answer()

@router.callback_query(lambda c: c.data.startswith("card_"))
async def card_pay(callback_query: types.CallbackQuery, payment_url: str):
    period = callback_query.data.split("_")[-1]
    tg_id = callback_query.from_user.id
    await callback_query.answer()

    url = await _call_payment_api(
        tg_id=tg_id,
        period=period,
        method=METHODS["card"],
        payment_url=payment_url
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
    transaction_type = callback_query.data.split("_")[-2]
    value = callback_query.data.split("_")[-1]
    tg_id = callback_query.from_user.id
    await callback_query.answer(text="создание ссылки на оплату... ⏳", show_alert=False)
    try:
        kwargs = {
            "tg_id": tg_id,
            "transaction_type": transaction_type,
            "method": METHODS["sbp"],
            "payment_url": payment_url
        }
        match transaction_type:
            case "subscription":
                kwargs["period"] = value
            case "traffic":
                kwargs["total_gb"] = value
        url = await _call_payment_api(**kwargs)

        if url:
            await callback_query.message.edit_text(
                text="Для оплаты перейдите по ссылке ниже:",
                reply_markup=types.InlineKeyboardMarkup(
                    inline_keyboard=[
                        [types.InlineKeyboardButton(text="📲 Оплатить через СБП или QR", url=url)],
                        [types.InlineKeyboardButton(text="⬅️ Назад", callback_data="my_subscription")],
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
