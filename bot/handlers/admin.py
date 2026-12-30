import asyncio
import logging
import re
from datetime import datetime
from html import escape

from aiogram.types import BufferedInputFile

from bot.models import SubscriptionResponse, Tariff
from bot.safe_funcs import *
from aiogram import Router, types, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from bot.config import Config
from bot.report import build_report
from bot.utils import HTTPClient, get_tariffs, tariff_label_admin, plan_label, is_admin
from bot.keyboards import KeyboardManager as KBM
import bot.texts as text

import httpx

from bot.utils.essentials import admin_required, bytes2gb

router = Router()
config = Config()
logger = logging.getLogger("BOT Admin logic")
logger.setLevel(logging.INFO)

SUBSCRIPTION_PLANS = ["DAYS_1", "DAYS_2", "DAYS_3", "WEEKS_1", "WEEKS_2", "WEEKS_3", "MONTH_1", "MONTH_3", "MONTH_6"]


DISABLED_AFTER_RENEW = ("⚠️ Подписка остаётся отключённой, сообщение клиенту не отправлено. "
                        "Включить: /enable_sub {}")


class PriceManagement(StatesGroup):
    waiting_name = State()
    waiting_price = State()


PRICE_HINT = ("Введите цену в ₽, а через пробел, если нужно, комиссию платёжной системы: "
              "<code>179</code> или <code>179 5%</code>.\n\n"
              "Клиент платит указанную цену. Комиссия вычитается только в прогнозе дохода.")


def _parse_price(raw: str) -> tuple[float, float | None] | None:
    """«179» или «179 5%» -> (цена, комиссия в %). Комиссия None - не указана."""
    match = re.fullmatch(r"(\d{1,7}(?:[.,]\d{1,2})?)\s*₽?(?:\s+(\d{1,2}(?:[.,]\d{1,2})?)\s*%)?", raw.strip(), re.ASCII)
    if match is None:
        return None
    price, commission = (part and float(part.replace(",", ".")) for part in match.groups())
    return price, commission


@router.message(Command("check_admins"))
async def check_admins(message: types.Message):
    await message.answer(f"{config.ADMIN_IDS}")

@router.message(Command("create_sub"))
@admin_required
async def create_subscription(message: types.Message, backend_client: HTTPClient):

    args = message.text.split(maxsplit=2)
    user_id = int(args[1].strip())

    async with backend_client:

        try:
            data = {
                "tg_id": user_id,
                "period": "MONTH_1"
            }
            response = await backend_client.post(url=f"/subscriptions", json=data)
            sub: SubscriptionResponse = SubscriptionResponse.model_validate(response.json())
            if sub:
                expiry_date = sub.expireAt.strftime("%d.%m.%Y %H:%M")
                await message.answer(f"✅ Подписка для пользователя {sub.tgId} создана\n\n"
                                     f"Ссылка <code>{sub.url}</code>\n\n"
                                     f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
            else:
                await message.answer(f"❌ Ошибка при создании подписки")

        except Exception as e:
            print(f"BOT: {str(e)}")
    # sub = await vpn_manager.create_subscription(user_id=user_id, sub_id=sub_id, plan=SubscriptionPeriod.MONTH_1)



@router.message(Command("get_sub"))
@admin_required
async def get_sub(message: types.Message, backend_client: HTTPClient):

    async with backend_client:

        try:
            args = message.text.split(maxsplit=2)
            user_id = int(args[1].strip())
            # sub = await vpn_manager.get_subscription(user_id)
            response = await backend_client.get(url=f"/subscriptions/{user_id}")
            sub: SubscriptionResponse = SubscriptionResponse.model_validate(response.json())
            logger.info(sub)
            if not sub:
                raise Exception("подписка отсутствует")

            expiry_date = sub.expireAt.strftime("%d.%m.%Y %H:%M")
            await message.answer(f"✅ Подписка для пользователя {sub.tgId}\n\n"
                                 f"ссылка <code>{sub.url}</code>\n\n"
                                 f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
        except Exception as e:
            await message.answer(f"❌ Ошибка при получении подписки: {e}")


@router.message(Command("renew_sub"))
@admin_required
async def renew_subscription(message: types.Message, backend_client: HTTPClient):

    async with backend_client:
        try:
            args = message.text.split(maxsplit=2)
            user_id = int(args[1].strip())

            response = await backend_client.get(url=f"/subscriptions/{user_id}")
            response.raise_for_status()
            payload = {
                "period": "MONTH_1",
                "tg_id": user_id,
            }
            response = await backend_client.put(url=f"/subscriptions", json=payload)
            sub: SubscriptionResponse = SubscriptionResponse.model_validate(response.json())
            if sub:
                expiry_date = sub.expireAt.strftime("%d.%m.%Y %H:%M")
                await message.answer(f"✅ Подписка для пользователя {sub.tgId} обновлена\n\n"
                                     f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
                if not sub.isActive:
                    await message.answer(DISABLED_AFTER_RENEW.format(user_id))
                    return
                client_message = (f"Подписка успешно продлена до {expiry_date}\n\n"
                           f"Спасибо, что выбрали меня!😊")
                await message.bot.send_message(user_id, client_message)
            else:
                raise Exception("Ошибка при выдаче даты истечения из БД")


        except Exception as e:
            await message.answer(f"❌ Ошибка при продлении подписки, чекай логи: {e}")

@router.message(Command("renew_sub_period"))
@admin_required
async def renew_subscription(message: types.Message, backend_client: HTTPClient):

    async with backend_client:
        try:
            periods = ['MONTH_1', 'MONTH_3', 'MONTH_6', 'WEEKS_1', 'WEEKS_2', 'WEEKS_3', 'DAYS_3', 'DAYS_2', 'DAYS_1']
            args = message.text.split(maxsplit=3)
            user_id = int(args[1].strip())
            plan = str(args[2].strip())
            if plan not in periods:
                raise Exception(f"Неверный период, возможные значения: {periods}")
            payload = {
                "period": plan,
                "tg_id": user_id,
            }
            response = await backend_client.put(url=f"/subscriptions", json=payload)
            sub: SubscriptionResponse = SubscriptionResponse.model_validate(response.json())

            if sub:
                expiry_date = sub.expireAt.strftime("%d.%m.%Y %H:%M")
                await message.answer(f"✅ Подписка для пользователя {sub.tgId} обновлена\n\n"
                                     f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
                if not sub.isActive:
                    await message.answer(DISABLED_AFTER_RENEW.format(user_id))
                    return
                client_message = (f"Подписка успешно продлена до {expiry_date}\n\n"
                           f"Спасибо, что выбрали меня!😊")
                try:
                    await message.bot.send_message(user_id, client_message)
                except Exception as e:
                    raise Exception("Ошибка отправки собщения пользователю")
            else:
                raise Exception("Ошибка при выдаче даты истечения из БД")

        except Exception as e:
            await message.bot.send_message(message.chat.id, f"❌ Ошибка при продлении подписки, чекай {e}")

@router.message(Command("remove_sub"))
@admin_required
async def remove_subscription(message: types.Message, backend_client: HTTPClient):


    async with backend_client:
        try:
            args = message.text.split(maxsplit=2)
            user_id = int(args[1].strip())

            response = (await backend_client.delete(url=f"/subscriptions/{user_id}")).json()["status"]
            if response:
                await message.answer(f"✅ Подписка для пользователя {user_id} удалена\n\n")
            else:
                raise Exception("Ошибка при удалении даты истечения из БД")


        except Exception as e:
            await message.answer(f"❌ Ошибка при удалении подписки, чекай логи: {e}")


@router.message(Command("disable_sub"))
@admin_required
async def disable_subscription(message: types.Message, backend_client: HTTPClient):


    async with backend_client:
        try:
            args = message.text.split(maxsplit=2)
            user_id = int(args[1].strip())

            response = (await backend_client.put(url=f"/subscriptions/{user_id}/disable")).json()["status"]
            if response:
                await message.answer(f"⚠️ Подписка для пользователя {user_id} отключена\n\n")
            else:
                raise Exception("Ошибка при отключении подписки")

        except Exception as e:
            await message.answer(f"❌ Ошибка при отключении подписки, чекай логи: {e}")


@router.message(Command("enable_sub"))
@admin_required
async def enable_subscription(message: types.Message, backend_client: HTTPClient):


    async with backend_client:
        try:
            args = message.text.split(maxsplit=2)
            user_id = int(args[1].strip())


            response = (await backend_client.put(url=f"/subscriptions/{user_id}/enable")).json()["status"]
            if response:
                await message.answer(f"✅ Подписка для пользователя {user_id} включена\n\n")
            else:
                raise Exception("Ошибка при отключении подписки")

        except Exception as e:
            await message.answer(f"❌ Ошибка при отключении подписки, чекай логи: {e}")


def _tail_entities(message: types.Message, tail: str) -> list[types.MessageEntity]:
    """Оформление (моноширинный, жирный, ссылки) для конца сообщения, без команды и id."""
    raw = message.text or message.caption
    # Telegram считает смещения в единицах UTF-16
    skipped = len(raw[:len(raw) - len(tail)].encode("utf-16-le")) // 2
    result = []
    for entity in (message.entities if message.text else message.caption_entities) or []:
        start, end = max(entity.offset - skipped, 0), entity.offset + entity.length - skipped
        if end > start:
            result.append(entity.model_copy(update={"offset": start, "length": end - start}))
    return result


@router.message(Command("send_message"))
@admin_required
async def send_message_cmd(message: types.Message):
    # Команда приходит обычным текстом или подписью к картинке
    args = (message.text or message.caption or "").split(maxsplit=2)
    photo = message.photo[-1].file_id if message.photo else None
    text_to_send = args[2] if len(args) > 2 else None

    # Файл или видео с этой подписью иначе молча потерялись бы
    if message.text is None and photo is None:
        await message.answer("❌ Отправить можно только картинку. Прикрепите её как фото, а не файлом.")
        return
    if len(args) < 2 or (text_to_send is None and photo is None):
        await message.answer("❌ Используйте: /send_message <user_id> <сообщение>\n"
                             "Чтобы отправить картинку, прикрепите её и напишите команду в подписи.")
        return

    try:
        user_id = int(args[1])
        entities = _tail_entities(message, text_to_send) if text_to_send else None
        if photo:
            await message.bot.send_photo(user_id, photo, caption=text_to_send, caption_entities=entities)
        else:
            await message.bot.send_message(user_id, text_to_send, entities=entities)
        await message.answer(f"✅ Сообщение отправлено пользователю {user_id}.")
    except Exception as e:
        await message.answer(f"❌ Ошибка при отправке: {e}")


@router.message(Command("massMail"))
@admin_required
async def mass_mail(message: types.Message, backend_client: HTTPClient):


    async with backend_client:
        # users = await vpn_manager.get_all_users_id()
        # TODO: create get req for all sub
        response = await backend_client.get(url=f"/clients")
        clients = (response.json())["clients"]

        args = (message.text or message.caption or "").split(maxsplit=1)
        text = args[1] if len(args) > 1 else None
        photo = message.photo[-1].file_id if message.photo else None
        # Файл или видео с этой подписью иначе молча потерялись бы
        if message.text is None and photo is None:
            await message.answer("❌ Отправить можно только картинку. Прикрепите её как фото, а не файлом.")
            return
        if text is None and photo is None:
            await message.answer("❌ Используйте: /massMail <сообщение> (можно прикрепить фото)")
            return
        entities = _tail_entities(message, text) if text else None

        try:

            await mass_mailing(message.bot, clients, text, photo=photo, entities=entities)
            await message.answer("✅ Сообщения были разосланы!")
        except Exception as e:
            await message.answer("❌ Ошибка рассылки сообщений")
            print(f"Возникла ошибка {str(e)}")


async def _send_report(message: types.Message, backend_client: HTTPClient):
    response = await backend_client.get("/report")
    if response is None or response.status_code != 200:
        await message.answer("❌ Не получилось собрать отчёт. Подробности в логах backend.")
        return
    report = response.json()
    # Книгу собираем в отдельном потоке, чтобы бот не замирал на больших списках
    file, caption = await asyncio.to_thread(build_report, report)
    await message.answer_document(BufferedInputFile(file, filename="summary.xlsx"), caption=caption)


@router.message(Command("summary"))
@admin_required
async def get_summary(message: types.Message, backend_client: HTTPClient):
    await _send_report(message, backend_client)


@router.callback_query(lambda c: c.data == "admin_export")
async def admin_export(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(text="⛔ У вас нет прав для использования этой команды.", show_alert=True)
        return
    await callback_query.answer("Готовлю отчёт…")
    await _send_report(callback_query.message, backend_client)


@router.callback_query(lambda c: c.data == "admin_panel")
async def admin_panel(callback_query: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(text="⛔ У вас нет прав для использования этой команды.", show_alert=True)
        return
    await state.clear()
    await callback_query.message.edit_text(text=text.ADMIN_PANEL_TEXT, reply_markup=KBM.admin_panel_keyboard(), parse_mode="Markdown")


@router.callback_query(lambda c: c.data == "admin_backup")
async def admin_backup(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(text="⛔ У вас нет прав для использования этой команды.", show_alert=True)
        return
    await callback_query.answer(text="⏳ Создаю бэкап...")
    async with backend_client:
        response = await backend_client.post(
            url="/backup", json={"tg_id": callback_query.from_user.id}, timeout=120,
        )
    if response is None or response.status_code != 200:
        await callback_query.message.answer("❌ Не удалось создать бэкап. Попробуйте позже.")
        return
    await callback_query.message.answer("✅ Бэкап создан и отправлен в чат.")


# ===================== ЦЕНЫ ПОДПИСКИ =====================


async def _render_prices(callback_query: types.CallbackQuery, backend_client: HTTPClient):
    tariffs = await get_tariffs(backend_client)
    if tariffs is None:
        await callback_query.answer(text="❌ Не удалось получить тарифы. Попробуйте позже.", show_alert=True)
        return
    lines = "\n".join(f"• {escape(tariff_label_admin(t))}" for t in tariffs) or "Тарифов пока нет."
    await callback_query.message.edit_text(
        text=f"{text.ADMIN_PRICES_TEXT}\n\n{lines}\n\nВыберите тариф для изменения цены:",
        reply_markup=KBM.prices_keyboard(tariffs),
        parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "admin_prices")
async def admin_prices(callback_query: types.CallbackQuery, backend_client: HTTPClient, state: FSMContext):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(text="⛔ У вас нет прав для использования этой команды.", show_alert=True)
        return
    await state.clear()
    await _render_prices(callback_query, backend_client)


@router.callback_query(F.data.startswith("admin_price:"))
async def admin_price_edit(callback_query: types.CallbackQuery, backend_client: HTTPClient, state: FSMContext):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(text="⛔ У вас нет прав для использования этой команды.", show_alert=True)
        return
    tariff_id = int(callback_query.data.split(":")[1])
    tariffs = await get_tariffs(backend_client) or []
    tariff = next((t for t in tariffs if t.id == tariff_id), None)
    if tariff is None:
        await callback_query.answer(text="Тариф не найден. Обновите список.", show_alert=True)
        return
    await state.set_state(PriceManagement.waiting_price)
    await state.update_data(tariff_id=tariff.id, plan=tariff.plan)
    await callback_query.message.edit_text(
        text=f"✏️ <b>{escape(tariff_label_admin(tariff))}</b>\n\n{PRICE_HINT}\n\n"
             f"Без процента комиссия останется прежней, <code>0%</code> её уберёт.",
        reply_markup=KBM.price_edit_keyboard(tariff.id),
        parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(F.data.startswith("admin_price_del:"))
async def admin_price_delete(callback_query: types.CallbackQuery, backend_client: HTTPClient, state: FSMContext):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(text="⛔ У вас нет прав для использования этой команды.", show_alert=True)
        return
    await state.clear()
    _, tariff_id, *confirmed = callback_query.data.split(":")
    if not confirmed:
        tariffs = await get_tariffs(backend_client) or []
        tariff = next((t for t in tariffs if t.id == int(tariff_id)), None)
        if tariff is None:
            await callback_query.answer(text="Тариф не найден. Обновите список.", show_alert=True)
            return
        await callback_query.message.edit_text(
            text=f"🗑 Удалить тариф <b>{escape(tariff_label_admin(tariff))}</b>?\n\n"
                 f"Он пропадёт из бота и с сайта. Действующие подписки и уже выданные ссылки на оплату продолжат "
                 f"работать. Тариф можно добавить снова.",
            reply_markup=KBM.price_delete_keyboard(tariff.id),
            parse_mode="HTML",
        )
        await callback_query.answer()
        return

    response = await backend_client.delete(f"/tariffs/{int(tariff_id)}")
    if response is not None and response.status_code == 409:
        await callback_query.answer(text=response.json()["detail"], show_alert=True)
        return
    if response is None or response.status_code not in (200, 404):
        await callback_query.answer(text="❌ Не удалось удалить тариф. Попробуйте ещё раз.", show_alert=True)
        return
    await _render_prices(callback_query, backend_client)


@router.callback_query(lambda c: c.data == "admin_price_add")
async def admin_price_add(callback_query: types.CallbackQuery, backend_client: HTTPClient, state: FSMContext):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(text="⛔ У вас нет прав для использования этой команды.", show_alert=True)
        return
    tariffs = await get_tariffs(backend_client)
    if tariffs is None:
        await callback_query.answer(text="❌ Не удалось получить тарифы. Попробуйте позже.", show_alert=True)
        return
    existing = {t.plan for t in tariffs}
    available = [p for p in SUBSCRIPTION_PLANS if p not in existing]
    if not available:
        await callback_query.answer(text="Все доступные периоды уже добавлены.", show_alert=True)
        return
    await state.clear()
    await callback_query.message.edit_text(
        text="➕ Выберите период нового тарифа:",
        reply_markup=KBM.plans_keyboard(available),
        parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(F.data.startswith("admin_plan:"))
async def admin_plan_selected(callback_query: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(text="⛔ У вас нет прав для использования этой команды.", show_alert=True)
        return
    plan = callback_query.data.removeprefix("admin_plan:")
    if plan not in SUBSCRIPTION_PLANS:
        await callback_query.answer(text="Неизвестный период.", show_alert=True)
        return
    await state.set_state(PriceManagement.waiting_name)
    await state.update_data(tariff_id=None, plan=plan)
    await callback_query.message.edit_text(
        text=f"➕ Новый тариф: <b>{plan_label(plan)}</b>\n\nВведите название тарифа (например, «{plan_label(plan)}»):",
        reply_markup=KBM.cancel_keyboard(),
        parse_mode="HTML",
    )
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "admin_price_cancel")
async def admin_price_cancel(callback_query: types.CallbackQuery, backend_client: HTTPClient, state: FSMContext):
    if not is_admin(callback_query.from_user.id):
        await callback_query.answer(text="⛔ У вас нет прав для использования этой команды.", show_alert=True)
        return
    await state.clear()
    await _render_prices(callback_query, backend_client)


@router.message(StateFilter(PriceManagement.waiting_price), Command("cancel"))
@admin_required
async def cancel_price_input(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Изменение цены отменено.")


@router.message(StateFilter(PriceManagement.waiting_name), Command("cancel"))
@admin_required
async def cancel_name_input(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Добавление тарифа отменено.")


@router.message(StateFilter(PriceManagement.waiting_name))
@admin_required
async def process_name_input(message: types.Message, state: FSMContext):
    name = (message.text or "").strip()
    if not name:
        await message.answer(
            "❌ Название не может быть пустым. Введите название тарифа:",
            reply_markup=KBM.cancel_keyboard(),
        )
        return
    await state.update_data(name=name)
    await state.set_state(PriceManagement.waiting_price)
    await message.answer(
        text=f"➕ Новый тариф: <b>{escape(name)}</b>\n\n{PRICE_HINT}",
        reply_markup=KBM.cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(StateFilter(PriceManagement.waiting_price))
@admin_required
async def process_price_input(message: types.Message, backend_client: HTTPClient, state: FSMContext):
    parsed = _parse_price(message.text or "")
    if parsed is None:
        await message.answer(
            f"❌ Не понял цену. {PRICE_HINT}",
            reply_markup=KBM.cancel_keyboard(),
            parse_mode="HTML",
        )
        return
    price, commission = parsed
    values = {"price": price} if commission is None else {"price": price, "commission": commission}

    data = await state.get_data()
    plan = data.get("plan")
    tariff_id = data.get("tariff_id")

    async with backend_client:
        if tariff_id is None:
            response = await backend_client.post(
                url="/tariffs", json={"plan": plan, "name": data.get("name"), **values},
            )
        else:
            response = await backend_client.put(url=f"/tariffs/{tariff_id}", json=values)

    if response is not None and response.status_code == 409:
        await state.clear()
        await message.answer("❌ Тариф с таким периодом или названием уже существует.")
        return

    if response is None or response.status_code != 200:
        code = response.status_code if response is not None else "нет ответа"
        await message.answer(
            f"❌ Не удалось сохранить цену (код {code}). Попробуйте ещё раз:",
            reply_markup=KBM.cancel_keyboard(),
        )
        return

    await state.clear()
    tariffs = await get_tariffs(backend_client)
    saved = tariff_label_admin(Tariff.model_validate(response.json()))
    await message.answer(
        f"✅ Сохранено: <b>{escape(saved)}</b>\n\n{text.ADMIN_PRICES_TEXT}",
        reply_markup=KBM.prices_keyboard(tariffs or []),
        parse_mode="HTML",
    )

