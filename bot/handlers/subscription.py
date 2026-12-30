import aiogram
import httpx
from aiogram import Router, types, F
from aiogram.exceptions import TelegramBadRequest
from httpx import Response

from bot.dto import DevicesListDto
from bot.models import SubscriptionResponse, SubscriptionRequest
from bot.keyboards import KeyboardManager as KBM
import bot.texts as text
from bot.config import Config
from bot.utils import HTTPClient, is_admin, get_tariffs, tariff_label_html
from datetime import datetime

config = Config()

router = Router()

TRAFFIC_TARIFF = {
    "5": {"price": 30, "plan": "5", "label": "5 ГБ — 30₽"},
    "10": {"price": 50, "plan": "10", "label": "10 ГБ — 50₽"},
    "20": {"price": 90, "plan": "20", "label": "20 ГБ — 90₽"},
}

RESET_TRAFFIC_PRICE = "70"

METHODS = {
    "card": 10,  # METHOD_CARDS_RUB
    "sbp": 2,    # METHOD_SBP_QR
}


class PaymentRefused(Exception):
    """Платёжный сервис отказал и объяснил почему (лимит ссылок, чёрный список)."""


async def _call_payment_api(
        tg_id: int, transaction_type: str, method: int,
        payment_url: str, backend_client: HTTPClient, plan: str = ""
) -> str | None:
    payload = {}
    match transaction_type:
        case "subscription":
            tariffs = await get_tariffs(backend_client) or []
            tariff = next((t for t in tariffs if t.plan == plan), None)
            if tariff is None:
                return None
            payload = {
                "tg_id": tg_id,
                "transaction_type": transaction_type,
                "plan": tariff.plan,
                "method": method,
            }
        case "reset-traffic":
            payload = {
                "tg_id": tg_id,
                "transaction_type": transaction_type,
                "method": method,
            }
    async with httpx.AsyncClient() as client:
        response = await client.post(
            url=f"{payment_url}/create_payment",
            json=payload,
            headers={"X-Secret-Token": config.BACKEND_X_SECRET_KEY},
        )
    if response.status_code == 200:
        return response.json().get("payment_url")
    if response.status_code in (403, 429):
        raise PaymentRefused(response.json().get("detail"))
    return None


@router.callback_query(lambda c: c.data == "my_subscription")
async def profile(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tg_id = callback_query.from_user.id
    async with backend_client:
        try:
            response = await backend_client.get(url=f"/subscriptions/{tg_id}")
            response.raise_for_status()
            sub: SubscriptionResponse = SubscriptionResponse.model_validate(response.json())

            expiry_datetime = sub.expireAt

            if expiry_datetime.tzinfo is not None:
                expiry_datetime = expiry_datetime.replace(tzinfo=None)

            expiry_date = expiry_datetime.strftime("%d.%m.%Y %H:%M")
            days_left = (expiry_datetime - datetime.now()).days

            sub_url = sub.url
            devices_limit = config.DEVICES_LIMIT
            await callback_query.message.edit_text(
                text=text.get_profile_text(sub.isActive, sub_url, expiry_date, days_left, devices_limit),
                reply_markup=KBM.profile(sub_url, can_reissue=sub.isActive), parse_mode="HTML"
            )
        except Exception as e:
            await callback_query.message.edit_text(
                text=text.get_profile_text(),
                reply_markup=KBM.profile(), parse_mode="HTML"
            )
            await callback_query.answer(text="У вас нет подписки. Сначала оформите её.\n\nЕсли это ошибка - обратитесь в тех. Поддержку 💻", show_alert=True)

# ================== ПЕРЕВЫПУСК ССЫЛКИ ==================

# tg_id, чей перевыпуск уже выполняется: двойное нажатие не должно перевыпустить дважды
_reissuing: set[int] = set()


@router.callback_query(F.data == "reissue")
async def reissue_ask(callback_query: types.CallbackQuery):
    await callback_query.message.edit_text(
        text=text.REISSUE_CONFIRM_TEXT, reply_markup=KBM.reissue_confirm_keyboard(), parse_mode="HTML"
    )
    await callback_query.answer()


@router.callback_query(F.data == "reissue_yes")
async def reissue_do(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tg_id = callback_query.from_user.id
    if tg_id in _reissuing:
        await callback_query.answer("⏳ Уже выполняю")
        return
    _reissuing.add(tg_id)
    try:
        await callback_query.answer()
        await callback_query.message.edit_text("⏳ Перевыпускаю ссылку...")
        response = await backend_client.post(url=f"/subscriptions/{tg_id}/reissue")
        if response is not None and response.status_code == 200:
            result = text.get_reissued_text(response.json()["url"], response.json()["devicesCleared"])
        elif response is not None and response.status_code in (404, 409, 429):
            result = f"⚠️ {response.json()['detail']}"
        else:
            result = "❌ Не удалось перевыпустить ссылку. Попробуйте позже."
        await callback_query.message.edit_text(
            text=result, reply_markup=KBM.to_subscription_keyboard(), parse_mode="HTML"
        )
    finally:
        _reissuing.discard(tg_id)


# ===================== DEVICES ======================

@router.callback_query(lambda c: c.data == "devices")
async def get_devices(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tg_id = callback_query.from_user.id

    async with backend_client:
        try:
            response: Response | None = await backend_client.get(url=f"subscriptions/devices/{tg_id}")
            devices: DevicesListDto = DevicesListDto.model_validate(response.json())
            if devices is None:
                raise
            await callback_query.message.edit_text(
                text=text.get_devices_text(devices, config.DEVICES_LIMIT),
                reply_markup=KBM.devices_keyboard(devices.devices),
                parse_mode="HTML"
            )
            await callback_query.answer()
        except TelegramBadRequest as e:
            await callback_query.answer(text="✅ Список устройств актуален 📱", show_alert=False)
        except Exception as e:
            await callback_query.answer(text="❌ Не удалось вывести список устройств 📱", show_alert=False)

@router.callback_query(F.data.startswith("device_revoke:"))
async def on_revoke_device(callback: types.CallbackQuery, backend_client: HTTPClient):
    tg_id = callback.from_user.id
    hwid = callback.data.removeprefix("device_revoke:")

    async with backend_client:
        devices: DevicesListDto | None = await backend_client.delete(
            url=f"subscriptions/devices/revoke",
            json={"tg_id": tg_id, "hwid": hwid}
        )
        if devices is None:
            await callback.answer("❌ Не удалось удалить устройство 📱", show_alert=True)
        else:
            await callback.answer("✅ Устройство удалено 📱", show_alert=False)
            await get_devices(callback, backend_client)


@router.callback_query(lambda c: c.data == "trial")
async def create_trial(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tg_id = callback_query.from_user.id
    private = callback_query.message.chat.type == "private"

    await callback_query.message.edit_text(text="создание пробной подписки... ⏳")
    async with backend_client:
        try:
            response = await backend_client.post(url=f"/accounts/by-tg/{tg_id}/trial")
            if response.status_code == 409:
                await callback_query.message.edit_text(text=text.TEXT_START, reply_markup=KBM.main_keyboard(is_admin(tg_id), private=private), parse_mode="HTML")
                await callback_query.answer(text="Пробный период уже использован", show_alert=True)
                return
            admin_msg = f"Пробная подписка клиента {tg_id} активирована" if response.status_code == 200 else f"Ошибка при создании подписки {tg_id}"
            if not (response.status_code == 200):
                raise Exception(f"{response.status_code}, {response.json}")
            for admin in config.ADMIN_IDS:
                    await callback_query.bot.send_message(chat_id=admin, text=admin_msg)
            await callback_query.message.edit_text(text=text.START_TRIAL, reply_markup=KBM.main_keyboard(is_admin(tg_id), private=private), parse_mode="HTML")
        except Exception as e:
            await callback_query.message.edit_text(text=text.TEXT_START, reply_markup=KBM.main_keyboard(is_admin(tg_id), private=private), parse_mode="HTML")
            await callback_query.answer(text="🚫 Ошибка создания пробной подписки.\nУже работаем над этим", show_alert=True)
            admin_msg = f"🚫 Ошибка создания пробной подписки у пользователя {tg_id}\n\nОшибка:\n{str(e)}"
            for admin in config.ADMIN_IDS:
                await callback_query.bot.send_message(chat_id=admin, text=admin_msg)

@router.callback_query(lambda c: c.data == "periods")
async def select_period(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tariffs = await get_tariffs(backend_client, callback_query.from_user.id)
    if not tariffs:
        await callback_query.answer(text="Не удалось получить тарифы. Попробуйте позже.", show_alert=True)
        return
    await callback_query.message.edit_text(
        text=text.TEXT_SELECT_PERIOD(config.DEVICES_LIMIT, tariffs[0].discountPercent, tariffs[0].promoCode),
        reply_markup=KBM.period_keyboard(tariffs),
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

@router.callback_query(lambda c: c.data == "reset-traffic")
async def reset_traffic(callback_query: types.CallbackQuery):
    await callback_query.message.edit_text(
        text=text.TEXT_RESET_TRAFFIC_LIMIT,
        reply_markup=KBM.method_keyboard(transaction_type="reset-traffic", value=RESET_TRAFFIC_PRICE),
        parse_mode="HTML"
    )
    await callback_query.answer()


@router.callback_query(lambda c: c.data.startswith(("subscription_", "reset-traffic_")))
async def selected(callback_query: types.CallbackQuery, backend_client: HTTPClient):

    transaction_type = callback_query.data.split("_")[0]
    value = callback_query.data.split("_", 1)[1]
    label = ""
    match transaction_type:
        case "subscription":
            tariffs = await get_tariffs(backend_client, callback_query.from_user.id) or []
            tariff = next((t for t in tariffs if t.plan == value), None)
            if tariff is None:
                await callback_query.answer(text="Тариф недоступен. Обновите список.", show_alert=True)
                return
            label = tariff_label_html(tariff)
        case "traffic":
            cfg = TRAFFIC_TARIFF.get(value)
            label = cfg["label"] if cfg else ""
        case "reset-traffic":
            label = f"Сброс трафика — {RESET_TRAFFIC_PRICE} ₽"
    await callback_query.message.delete()
    await callback_query.message.answer(
        text=f"{text.TEXT_SELECT_METHOD}\n\n<b>{label}</b>",
        reply_markup=KBM.method_keyboard(transaction_type=transaction_type, value=value),
        parse_mode="HTML",
    )
    await callback_query.answer()

@router.callback_query(lambda c: c.data.startswith("card_"))
async def card_pay(callback_query: types.CallbackQuery, payment_url: str, backend_client: HTTPClient):
    plan = callback_query.data.removeprefix("card_")
    tg_id = callback_query.from_user.id
    await callback_query.answer()

    try:
        url = await _call_payment_api(
            tg_id=tg_id,
            plan=plan,
            method=METHODS["card"],
            payment_url=payment_url,
            backend_client=backend_client,
            transaction_type="subscription"
        )
    except PaymentRefused as e:
        await callback_query.message.answer(text=f"⏳ {e}", reply_markup=KBM.back_keyboard())
        return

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
async def sbp_pay(callback_query: types.CallbackQuery, payment_url: str, backend_client: HTTPClient):
    transaction_type, value = callback_query.data.removeprefix("platega_sbp_").split("_", 1)
    tg_id = callback_query.from_user.id
    await callback_query.answer(text="создание ссылки на оплату... ⏳", show_alert=False)
    try:
        kwargs = {
            "tg_id": tg_id,
            "transaction_type": transaction_type,
            "method": METHODS["sbp"],
            "payment_url": payment_url,
            "backend_client": backend_client,
        }
        match transaction_type:
            case "subscription":
                kwargs["plan"] = value
            case "reset-traffic":
                pass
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
    except PaymentRefused as e:
        await callback_query.message.edit_text(text=f"⏳ {e}", reply_markup=KBM.back_keyboard())
    except Exception as e:
        await callback_query.message.edit_text(
            text="Не удалось создать ссылку для оплаты. Попробуйте позже.",
            reply_markup=KBM.back_keyboard(),
        )
