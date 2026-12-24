"""Админ-панель: подписка пользователя по tg_id. Ручные команды остаются в admin.py."""
import logging
from datetime import datetime, timezone

from aiogram import F, Router, types
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.config import Config
from bot import texts
from bot.keyboards import KeyboardManager as KBM
from bot.models import SubscriptionResponse
from bot.utils import HTTPClient, is_admin, plan_label
from bot.utils.essentials import admin_required

router = Router()
config = Config()
logger = logging.getLogger("BOT Admin subscriptions")

PLANS = ["DAYS_1", "DAYS_2", "DAYS_3", "WEEKS_1", "WEEKS_2", "WEEKS_3", "MONTH_1", "MONTH_3", "MONTH_6"]
NO_RIGHTS = "⛔ У вас нет прав для использования этой команды."
ASK_TEXT = "Отправьте Telegram ID пользователя:"

# tg_id, по которым запрос уже выполняется: двойное нажатие не должно продлить дважды
_busy: set[int] = set()


class UserSubscription(StatesGroup):
    waiting_tg_id = State()


async def _user_card(tg_id: int, backend_client: HTTPClient, note: str = ""):
    """Текст и клавиатура карточки. Это и есть «get sub»."""
    response = await backend_client.get(url=f"/subscriptions/{tg_id}")
    lines = [note, ""] if note else []
    lines.append(f"👤 Пользователь <code>{tg_id}</code>")

    access = await backend_client.get(url=f"/access/{tg_id}?notify=false")
    if access is not None and access.status_code == 200 and access.json()["blocked"]:
        lines.append("🚫 В чёрном списке: бот, сайт и оплата ему закрыты")

    sub = None
    if response is None or response.status_code not in (200, 404):
        lines.append("\n❌ Не удалось получить подписку. Попробуйте обновить.")
        state = None
    elif response.status_code == 404:
        lines.append("\nПодписки нет.")
        state = "none"
    else:
        sub = SubscriptionResponse.model_validate(response.json())
        expires = sub.expireAt if sub.expireAt.tzinfo else sub.expireAt.replace(tzinfo=timezone.utc)
        if not sub.isActive:
            status, state = "⛔ отключена", "disabled"
        else:
            status = "✅ активна" if expires > datetime.now(timezone.utc) else "⌛ истекла"
            state = "active"
        lines += [
            f"\nСтатус: {status}",
            f"📅 До: {sub.expireAt.strftime('%d.%m.%Y %H:%M')}",
            f"Ссылка: <code>{sub.url}</code>",
        ]
    return "\n".join(lines), KBM.user_card_keyboard(tg_id, state)


async def _show(callback_query: types.CallbackQuery, text: str, keyboard) -> None:
    try:
        await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e):
            raise


@router.callback_query(F.data == "admin_sub")
async def ask_user(callback_query: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(NO_RIGHTS, show_alert=True)
        return
    await state.set_state(UserSubscription.waiting_tg_id)
    await _show(callback_query, ASK_TEXT, KBM.admin_back_keyboard())
    await callback_query.answer()


# Команды («/...») сюда не попадают и работают как обычно
@router.message(StateFilter(UserSubscription.waiting_tg_id), ~F.text.startswith("/"))
async def show_user(message: types.Message, state: FSMContext, backend_client: HTTPClient):
    if not is_admin(message.from_user.id):
        await message.answer(NO_RIGHTS)
        return
    raw = (message.text or "").strip()
    if not (raw.isascii() and raw.isdigit() and len(raw) <= 19):
        await message.answer("❌ Telegram ID состоит только из цифр. " + ASK_TEXT,
                             reply_markup=KBM.admin_back_keyboard())
        return
    await state.clear()
    text, keyboard = await _user_card(int(raw), backend_client)
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")


async def _issue(callback_query: types.CallbackQuery, backend_client: HTTPClient,
                 action: str, tg_id: int, plan: str) -> str:
    """Выдаёт или продлевает подписку и возвращает строку о результате."""
    payload = {"tg_id": tg_id, "period": plan}
    if action == "create":
        response = await backend_client.post(url="/subscriptions", json=payload)
    else:
        response = await backend_client.put(url="/subscriptions", json=payload)
    if response is None or response.status_code != 200:
        return "❌ Не получилось. Подробности в логах backend."

    sub = SubscriptionResponse.model_validate(response.json())
    if action == "create":
        return f"✅ Подписка выдана на {plan_label(plan)}"

    note = f"✅ Подписка продлена на {plan_label(plan)}"
    if not sub.isActive:
        return note + "\n⚠️ Она остаётся отключённой, клиенту сообщение не отправлено."
    try:
        await callback_query.bot.send_message(
            tg_id,
            f"Подписка успешно продлена до {sub.expireAt.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"Спасибо, что выбрали меня!😊",
        )
    except Exception as e:
        logger.warning(f"Не удалось написать клиенту {tg_id}: {e}")
        note += "\n⚠️ Сообщение клиенту не доставлено."
    return note


async def _reissue(bot, backend_client: HTTPClient, tg_id: int) -> str:
    """Перевыпуск от имени админа: без лимита. Клиенту сообщаем, что ссылка изменилась."""
    response = await backend_client.post(url=f"/subscriptions/{tg_id}/reissue?admin=true")
    if response is None or response.status_code != 200:
        if response is not None and response.status_code == 404:
            return "❌ Подписки нет"
        return "❌ Не получилось перевыпустить. Подробности в логах backend."

    note = "✅ Ссылка перевыпущена"
    if not response.json()["devicesCleared"]:
        note += "\n⚠️ Список устройств очистить не получилось."

    # Отключённым и тем, кто в чёрном списке, новая ссылка всё равно ни к чему
    sub = await backend_client.get(url=f"/subscriptions/{tg_id}")
    access = await backend_client.get(url=f"/access/{tg_id}?notify=false")
    if (sub is not None and sub.status_code == 200 and not sub.json()["isActive"]) or (
            access is not None and access.status_code == 200 and access.json()["blocked"]):
        return note
    try:
        await bot.send_message(tg_id, texts.REISSUED_NOTICE_TEXT)
    except Exception as e:
        logger.warning(f"Не удалось написать клиенту {tg_id}: {e}")
        note += "\n⚠️ Сообщение клиенту не доставлено."
    return note


@router.message(Command("reissue_sub"))
@admin_required
async def reissue_command(message: types.Message, backend_client: HTTPClient):
    args = (message.text or "").split()
    if len(args) != 2 or not (args[1].isascii() and args[1].isdigit()):
        await message.answer("❌ Используйте: /reissue_sub <tg_id>")
        return
    tg_id = int(args[1])
    if tg_id in _busy:
        await message.answer("⏳ Уже выполняю")
        return
    _busy.add(tg_id)
    try:
        await message.answer(f"{await _reissue(message.bot, backend_client, tg_id)} ({tg_id})", parse_mode=None)
    finally:
        _busy.discard(tg_id)


@router.callback_query(F.data.startswith("adm_sub:"))
async def user_action(callback_query: types.CallbackQuery, state: FSMContext, backend_client: HTTPClient):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(NO_RIGHTS, show_alert=True)
        return
    _, action, raw_id, *rest = callback_query.data.split(":")
    tg_id, plan = int(raw_id), rest[0] if rest else None
    await state.clear()

    if action in ("create", "renew") and plan is None:
        verb = "выдать" if action == "create" else "продлить"
        await _show(callback_query, f"На какой срок {verb} подписку пользователю <code>{tg_id}</code>?",
                    KBM.admin_period_keyboard(action, tg_id, PLANS))
        await callback_query.answer()
        return

    if action == "reissue" and plan != "yes":
        await _show(callback_query,
                    f"Перевыпустить ссылку пользователю <code>{tg_id}</code>?\n\n"
                    "Старая ссылка перестанет работать, список устройств очистится. Клиент получит сообщение.",
                    KBM.admin_reissue_keyboard(tg_id))
        await callback_query.answer()
        return

    if tg_id in _busy:
        await callback_query.answer("⏳ Уже выполняю")
        return
    _busy.add(tg_id)
    try:
        await callback_query.answer()
        note = ""
        if action in ("create", "renew") and plan in PLANS:
            await _show(callback_query, "⏳ Выполняю...", None)
            note = await _issue(callback_query, backend_client, action, tg_id, plan)
        elif action == "reissue":
            await _show(callback_query, "⏳ Выполняю...", None)
            note = await _reissue(callback_query.bot, backend_client, tg_id)
        elif action in ("enable", "disable"):
            response = await backend_client.put(url=f"/subscriptions/{tg_id}/{action}")
            if response is None or response.status_code != 200:
                note = "❌ Не получилось. Подробности в логах backend."
            else:
                note = "✅ Подписка включена" if action == "enable" else "⚠️ Подписка отключена"
        await _show(callback_query, *await _user_card(tg_id, backend_client, note))
    finally:
        _busy.discard(tg_id)
