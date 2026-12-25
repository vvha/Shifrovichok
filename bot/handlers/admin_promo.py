"""Админ-панель: промокоды. Список, создание по шагам, отключение."""
import re
from datetime import datetime, timedelta, timezone

from aiogram import F, Router, types
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.keyboards import KeyboardManager as KBM
from bot.utils import HTTPClient, is_admin

router = Router()

NO_RIGHTS = "⛔ У вас нет прав для использования этой команды."
FAILED = "❌ Не получилось. Подробности в логах backend."
MSK = timezone(timedelta(hours=3))
KINDS = {"reset_traffic": "Сброс трафика", "extend_days": "Дни подписки", "discount": "Скидка на продление"}
STATUSES = {"used": "использован", "active": "скидка ждёт оплаты", "applying": "не завершён"}

# админы, чей промокод сейчас создаётся: двойное нажатие не должно создать два
_busy: set[int] = set()


class NewPromo(StatesGroup):
    kind = State()
    value = State()
    limit = State()
    expires = State()
    code = State()


# ============================ Шаги ============================

def _value_step(kind: str):
    if kind == "extend_days":
        return ("На сколько дней продлевать? Выберите или пришлите число.",
                KBM.promo_step_keyboard([(f"{n} дн.", str(n)) for n in (3, 7, 14, 30)], per_row=4))
    return ("Какая скидка? Выберите или пришлите число от 1 до 99.\n\n"
            "Скидка действует только на продление и не суммируется со скидкой за приглашение.",
            KBM.promo_step_keyboard([(f"{n}%", str(n)) for n in (10, 15, 20, 30, 50)], per_row=5))


LIMIT_STEP = ("Сколько всего активаций? Пришлите число или выберите. Один клиент в любом случае использует код только раз.",
              [("♾ Без лимита", "0"), ("1", "1"), ("10", "10"), ("100", "100")])
EXPIRES_STEP = ("До какого числа действует код? Пришлите дату ДД.ММ.ГГГГ (включительно) или выберите.",
                [("♾ Бессрочно", "0"), ("7 дней", "7"), ("30 дней", "30")])
CODE_STEP = ("Пришлите свой код (латиница, цифры, - и _, от 3 до 32 символов) или сгенерируйте случайный.",
             [("🎲 Сгенерировать", "random")])


def _end_of_day(day: datetime) -> str:
    return day.replace(hour=23, minute=59, second=59, microsecond=0).isoformat()


def parse_step(state: str, raw: str, picked: bool) -> tuple[dict | None, str]:
    """Разбирает ответ на шаге. Возвращает (что запомнить, что не так)."""
    number = int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 7 else None
    if state == NewPromo.value.state:
        return ({"value": number}, "") if number else (None, "❌ Нужно целое число больше нуля.")
    if state == NewPromo.limit.state:
        if number is None or (number == 0 and not picked):
            return None, "❌ Нужно целое число больше нуля."
        return {"max_uses": number or None}, ""
    if state == NewPromo.expires.state:
        now = datetime.now(MSK)
        if picked and number is not None:
            return {"expires_at": _end_of_day(now + timedelta(days=number)) if number else None}, ""
        match = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", raw)
        try:
            day = datetime(int(match[3]), int(match[2]), int(match[1]), tzinfo=MSK) if match else None
        except ValueError:
            day = None
        if day is None or day.date() < now.date():
            return None, "❌ Нужна дата вида 31.12.2026, не раньше сегодняшней."
        return {"expires_at": _end_of_day(day)}, ""
    if state == NewPromo.code.state:
        return {"code": None if picked else raw}, ""
    return None, ""


# ============================ Вывод ============================

async def _edit(callback_query: types.CallbackQuery, text: str, keyboard) -> None:
    try:
        await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e):
            raise


def _date(value: str) -> str:
    return datetime.fromisoformat(value).astimezone(MSK).strftime("%d.%m.%Y")


def _title(promo: dict) -> str:
    if promo["kind"] == "extend_days":
        return f"+{promo['value']} дн."
    if promo["kind"] == "discount":
        return f"−{promo['value']}%"
    return "сброс трафика"


def _status(promo: dict) -> str:
    if not promo["isActive"]:
        return "⛔ отключён"
    if promo["isExpired"]:
        return "⌛ истёк"
    if promo["maxUses"] is not None and promo["used"] >= promo["maxUses"]:
        return "🈵 активации закончились"
    return "✅ действует"


def _card(promo: dict, note: str = "") -> str:
    limit = f"из {promo['maxUses']}" if promo["maxUses"] is not None else "(без лимита)"
    lines = [note, ""] if note else []
    lines += [
        f"🎟 <code>{promo['code']}</code>",
        f"\nТип: {KINDS[promo['kind']]} ({_title(promo)})",
        f"Активации: {promo['used']} {limit}",
        f"Действует: {'до ' + _date(promo['expiresAt']) if promo['expiresAt'] else 'бессрочно'}",
        f"Статус: {_status(promo)}",
    ]
    if promo["kind"] == "discount":
        lines.append("\n<i>Только на продление. Не суммируется со скидкой за приглашение.</i>")
    if promo.get("redemptions"):
        lines.append("\nПоследние активации:")
        for r in promo["redemptions"]:
            who = f"<code>{r['tgId']}</code>" if r["tgId"] else f"#{r['clientId']}"
            lines.append(f"• {who}, {_date(r['createdAt'])}, {STATUSES.get(r['status'], r['status'])}")
    return "\n".join(lines)


async def _list(callback_query: types.CallbackQuery, backend_client: HTTPClient, page: int) -> None:
    response = await backend_client.get(url=f"/promo?page={page}")
    if response is None or response.status_code != 200:
        await _edit(callback_query, FAILED, KBM.admin_back_keyboard())
        return
    data = response.json()
    buttons = [(f"{_status(p).split()[0]} {p['code']} · {_title(p)} · {p['used']}/{p['maxUses'] or '∞'}", p["id"])
               for p in data["items"]]
    text = "<b>🎟 Промокоды</b>\n\n" + ("Нажмите на код, чтобы открыть его." if buttons else "Промокодов пока нет.")
    await _edit(callback_query, text, KBM.promo_list_keyboard(buttons, data["page"], data["pages"]))


# ============================ Обработчики ============================

async def _advance(state: FSMContext, data: dict, backend_client: HTTPClient, admin_id: int):
    """Переходит к следующему шагу. Возвращает (текст, клавиатура)."""
    current = await state.get_state()
    await state.update_data(**data)
    if current == NewPromo.value.state:
        await state.set_state(NewPromo.limit)
        return LIMIT_STEP[0], KBM.promo_step_keyboard(LIMIT_STEP[1], per_row=4)
    if current == NewPromo.limit.state:
        await state.set_state(NewPromo.expires)
        return EXPIRES_STEP[0], KBM.promo_step_keyboard(EXPIRES_STEP[1])
    if current == NewPromo.expires.state:
        await state.set_state(NewPromo.code)
        return CODE_STEP[0], KBM.promo_step_keyboard(CODE_STEP[1])

    payload = {**await state.get_data(), "created_by": admin_id}
    response = await backend_client.post(url="/promo", json=payload)
    if response is not None and response.status_code == 200:
        await state.clear()
        promo = response.json()
        return _card(promo, "✅ Промокод создан"), KBM.promo_card_keyboard(promo["id"], True)
    if response is not None and response.status_code == 409:
        return "❌ Такой код уже есть. Пришлите другой.", KBM.promo_step_keyboard(CODE_STEP[1])
    if response is not None and response.status_code == 400:
        return f"❌ {response.json()['detail']}", KBM.promo_step_keyboard(CODE_STEP[1])
    return FAILED, KBM.promo_step_keyboard(CODE_STEP[1])


@router.callback_query(F.data.startswith("adm_promo:"))
async def promo_action(callback_query: types.CallbackQuery, state: FSMContext, backend_client: HTTPClient):
    admin_id = callback_query.from_user.id
    if not is_admin(admin_id):
        await callback_query.answer(NO_RIGHTS, show_alert=True)
        return
    _, action, *rest = callback_query.data.split(":")
    arg = rest[0] if rest else ""

    if action == "list":
        await state.clear()
        await _list(callback_query, backend_client, int(arg))
    elif action == "new":
        await state.clear()
        await state.set_state(NewPromo.kind)
        await _edit(callback_query, "Какой промокод создать?",
                    KBM.promo_step_keyboard([(label, kind) for kind, label in KINDS.items()], per_row=1))
    elif action in ("show", "on", "off"):
        await state.clear()
        if action == "show":
            response = await backend_client.get(url=f"/promo/{int(arg)}")
        else:
            response = await backend_client.post(url=f"/promo/{int(arg)}/active", json={"active": action == "on"})
        if response is None or response.status_code != 200:
            await _edit(callback_query, FAILED, KBM.admin_back_keyboard())
        else:
            promo = response.json()
            await _edit(callback_query, _card(promo), KBM.promo_card_keyboard(promo["id"], promo["isActive"]))
    elif action == "pick":
        current = await state.get_state()
        if current is None or not current.startswith("NewPromo:") or admin_id in _busy:
            await callback_query.answer("Начните создание заново")
            return
        _busy.add(admin_id)
        try:
            if current == NewPromo.kind.state:
                if arg not in KINDS:
                    await callback_query.answer("Начните создание заново")
                    return
                await state.update_data(kind=arg)
                if arg == "reset_traffic":
                    await state.set_state(NewPromo.limit)
                    await _edit(callback_query, LIMIT_STEP[0], KBM.promo_step_keyboard(LIMIT_STEP[1], per_row=4))
                else:
                    await state.set_state(NewPromo.value)
                    await _edit(callback_query, *_value_step(arg))
            else:
                data, problem = parse_step(current, arg, picked=True)
                if data is not None:
                    await _edit(callback_query, *await _advance(state, data, backend_client, admin_id))
        finally:
            _busy.discard(admin_id)
    await callback_query.answer()


# Команды («/...») сюда не попадают и работают как обычно
@router.message(StateFilter(NewPromo), F.text, ~F.text.startswith("/"))
async def promo_text(message: types.Message, state: FSMContext, backend_client: HTTPClient):
    admin_id = message.from_user.id
    if not is_admin(admin_id):
        await message.answer(NO_RIGHTS)
        return
    current = await state.get_state()
    if current == NewPromo.kind.state:
        await message.answer("Выберите тип кнопкой выше.")
        return
    if admin_id in _busy:
        return
    _busy.add(admin_id)
    try:
        data, problem = parse_step(current, message.text.strip(), picked=False)
        if data is None:
            await message.answer(problem)
            return
        value = data.get("value")
        kind = (await state.get_data()).get("kind")
        if value is not None and value > (99 if kind == "discount" else 3650):
            await message.answer(f"❌ Не больше {99 if kind == 'discount' else 3650}.")
            return
        text, keyboard = await _advance(state, data, backend_client, admin_id)
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML")
    finally:
        _busy.discard(admin_id)
