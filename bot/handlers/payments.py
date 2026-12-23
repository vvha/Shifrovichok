import logging
from datetime import datetime, timedelta, timezone
from html import escape

from aiogram import Router, types, F
from aiogram.exceptions import TelegramBadRequest

import bot.texts as text
from bot.keyboards import KeyboardManager as KBM
from bot.models import Payment, PaymentsPage
from bot.utils import HTTPClient, plan_label

router = Router()
logger = logging.getLogger("BOT Payments")

PAYMENTS_PER_PAGE = 6
MSK = timezone(timedelta(hours=3))

STATUSES = {
    "confirmed": ("✅", "Оплачен"),
    "pending": ("⏳", "Ожидает оплаты"),
    "canceled": ("❌", "Отменён"),
    "chargebacked": ("↩️", "Возвращён"),
    "partially_refunded": ("↩️", "Частично возвращён"),
    "disputed": ("⚠️", "Оспаривается"),
}
PAYMENT_METHODS = {2: "СБП / QR-код", 10: "Банковская карта"}
CURRENCIES = {"rub": "₽", "usd": "$", "eur": "€"}


def _date(value: datetime) -> str:
    return value.astimezone(MSK).strftime("%d.%m.%Y %H:%M")


def _price(payment: Payment) -> str:
    # У платежей Platega валюта не записана - это рубли
    currency = payment.operationData.get("currency") or "rub"
    return f"{payment.price:g} {CURRENCIES.get(currency, currency.upper())}"


def _status(payment: Payment) -> tuple[str, str]:
    return STATUSES.get(payment.status, ("⚠️", payment.status))


def _title(payment: Payment) -> str:
    if payment.operationType == "reset-traffic":
        return "Сброс трафика"
    name = "Подарочная подписка" if payment.operationData.get("type") == "gift" else "Подписка"
    plan = payment.operationData.get("plan")
    return f"{name}, {plan_label(plan)}" if plan else name


def _button_label(payment: Payment) -> str:
    day = payment.issuedAt.astimezone(MSK).strftime("%d.%m.%y")
    return f"{_status(payment)[0]} {day} · {_price(payment)} · {_title(payment).removeprefix('Подписка, ')}"


def _details(payment: Payment) -> str:
    icon, status = _status(payment)
    lines = [
        "<b>🧾 ИНФОРМАЦИЯ О ПЛАТЕЖЕ</b>",
        "",
        f"├ Услуга: <b>{escape(_title(payment))}</b>",
        f"├ Сумма: <b>{escape(_price(payment))}</b>",
        f"├ Статус: {icon} {escape(status)}",
        f"├ Создан: {_date(payment.issuedAt)} МСК",
    ]
    if payment.completedAt:
        lines.append(f"├ Оплачен: {_date(payment.completedAt)} МСК")
    if payment.transactionId.startswith("tribute-"):
        method = "Tribute"
    else:
        method = PAYMENT_METHODS.get(payment.operationData.get("method"))
    if method:
        lines.append(f"├ Способ: {method}")
    lines.append(f"└ Номер: <code>{escape(payment.transactionId)}</code>")
    return "\n".join(lines)


async def _edit(callback: types.CallbackQuery, message_text: str, keyboard) -> None:
    try:
        await callback.message.edit_text(message_text, reply_markup=keyboard, parse_mode="HTML")
    except TelegramBadRequest as e:
        # Повторное нажатие: сообщение уже такое же
        if "message is not modified" not in str(e):
            raise
    await callback.answer()


@router.callback_query(F.data.startswith("payments:"))
async def payments_list(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tg_id = callback_query.from_user.id
    page = int(callback_query.data.split(":")[1])

    async with backend_client:
        response = await backend_client.get(
            url=f"/payments/user/{tg_id}", params={"page": page, "per_page": PAYMENTS_PER_PAGE}
        )
    if response is None or not response.is_success:
        await callback_query.answer("Не удалось загрузить платежи. Попробуйте позже.", show_alert=True)
        return

    data = PaymentsPage.model_validate(response.json())
    await _edit(
        callback_query,
        text.TEXT_PAYMENTS if data.items else text.TEXT_PAYMENTS_EMPTY,
        KBM.payments_keyboard([(_button_label(p), p.id) for p in data.items], data.page, data.pages),
    )


@router.callback_query(F.data == "payments_noop")
async def payments_noop(callback_query: types.CallbackQuery):
    await callback_query.answer()


@router.callback_query(F.data.startswith("payment:"))
async def payment_info(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tg_id = callback_query.from_user.id
    _, payment_id, page = callback_query.data.split(":")

    async with backend_client:
        response = await backend_client.get(url=f"/payments/user/{tg_id}/{int(payment_id)}")
    if response is None or not response.is_success:
        await callback_query.answer("Не удалось загрузить платёж. Попробуйте позже.", show_alert=True)
        return

    payment = Payment.model_validate(response.json())
    await _edit(callback_query, _details(payment), KBM.payment_details_keyboard(int(page)))
