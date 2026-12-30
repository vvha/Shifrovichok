from aiogram import Router, types
from aiogram.filters import CommandStart, CommandObject
from aiogram.fsm.context import FSMContext

from bot.handlers.referral import parse_referrer
from bot.keyboards import KeyboardManager as KBM, TEXT
import bot.texts as text
from bot.utils import HTTPClient, is_admin


router = Router()

import logging

from aiogram import Bot, F, types
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart

logger = logging.getLogger(__name__)

CHANNEL_ID = "@shifrovichok"
CHANNEL_URL = "https://t.me/shifrovichok"




async def is_channel_member(bot: Bot, tg_id: int) -> bool:
    member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=tg_id)
    return member.status in {
        ChatMemberStatus.CREATOR,
        ChatMemberStatus.ADMINISTRATOR,
        ChatMemberStatus.MEMBER,
    }


async def invite_note(tg_id: int, backend_client: HTTPClient) -> str:
    """Строка о скидке для пришедшего по приглашению. Пустая, если скидки нет или её не узнать."""
    async with backend_client:
        response = await backend_client.get(url=f"/referrals/{tg_id}")
    if response is None or not response.is_success:
        return ""
    percent = response.json().get("my_discount")
    return text.get_discount_note(percent) if percent else ""


async def show_main_menu(
    message: types.Message, tg_id: int, backend_client: HTTPClient, note: str = ""
):
    async with backend_client:
        await backend_client.post(url="/clients", json={"tg_id": tg_id})
        sub = await backend_client.get(url=f"/subscriptions/{tg_id}")

    # Ошибка бэкенда не означает, что подписка есть. Молчать тоже нельзя: человек решит, что бот завис
    if sub is None or not (sub.is_success or sub.status_code == 404):
        await message.answer(text.TEXT_UNAVAILABLE)
        return

    await message.answer(
        text=text.TEXT_START + note,
        reply_markup=KBM.main_keyboard(is_admin(tg_id), has_sub=sub.is_success, private=message.chat.type == "private"),
        parse_mode="HTML"
    )


@router.message(CommandStart())
async def cmd_start(
    message: types.Message, command: CommandObject, bot: Bot, backend_client: HTTPClient, state: FSMContext
):
    tg_id = message.from_user.id
    await state.clear()
    # У сообщения с меню свои кнопки, поэтому постоянную клавиатуру приносит отдельное сообщение
    if message.chat.type == "private":
        await message.answer(text.TEXT_RESTART_HINT, reply_markup=KBM.restart_keyboard())

    # Пригласившего запоминаем сразу, до любых проверок: параметр есть только в этом /start
    referrer_tg_id = parse_referrer(command.args)
    if referrer_tg_id is not None:
        async with backend_client:
            await backend_client.post(url="/clients", json={"tg_id": tg_id, "referrer_tg_id": referrer_tg_id})

    channel_keyboard = KBM.channel_keyboard(CHANNEL_URL)

    try:
        subscribed = await is_channel_member(bot, tg_id)
    except TelegramAPIError:
        logger.exception("Не удалось проверить подписку на %s", CHANNEL_ID)
        # await message.answer(
        #     "Не удалось проверить подписку. Попробуй ещё раз чуть позже.",
        #     reply_markup=channel_keyboard,
        # )
        # return

    # if not subscribed:
    #     await message.answer(
    #         "🔐 Чтобы открыть меню Шифровичка, подпишись на наш канал, "
    #         "а затем нажми «Проверить подписку».",
    #         reply_markup=channel_keyboard,
    #     )
    #     return

    note = await invite_note(tg_id, backend_client) if referrer_tg_id is not None else ""
    await show_main_menu(message, tg_id, backend_client, note)


# Этот роутер подключён первым, поэтому кнопка сработает и посреди ввода промокода или цены
@router.message(F.text == TEXT.BUTTON_RESTART, F.chat.type == "private")
async def restart(message: types.Message, backend_client: HTTPClient, state: FSMContext):
    await state.clear()
    await show_main_menu(message, message.from_user.id, backend_client)


@router.callback_query(F.data == "check_channel_sub")
async def check_channel_sub(
    callback: types.CallbackQuery, bot: Bot, backend_client: HTTPClient
):
    tg_id = callback.from_user.id  # Проверяем того, кто нажал кнопку.

    try:
        subscribed = await is_channel_member(bot, tg_id)
    except TelegramAPIError:
        logger.exception("Не удалось проверить подписку на %s", CHANNEL_ID)
        await callback.answer("Ошибка проверки. Попробуй позже.", show_alert=True)
        return

    if not subscribed:
        await callback.answer(
            "Подписка пока не найдена 😢\n\nПодпишись и нажми ещё раз 🔄",
            show_alert=True,
        )
        return

    await callback.answer("Подписка подтверждена ✅")
    if isinstance(callback.message, types.Message):
        await show_main_menu(callback.message, tg_id, backend_client)
        await callback.message.edit_reply_markup(reply_markup=None)


@router.callback_query(lambda c: c.data == "info")
async def info_callback(callback_query: types.CallbackQuery):
    await callback_query.message.edit_text(text=text.TEXT_INFO, reply_markup=KBM.info(), parse_mode="Markdown")
    await callback_query.answer()

@router.callback_query(lambda c: c.data == "check_id")
async def check_id_callback(callback_query: types.CallbackQuery):
    await callback_query.message.edit_text(
        text=f"🆔 Ваш Telegram ID\n\n<b><code>{callback_query.from_user.id}</code></b>\n\n<i>Нажмите на него, чтобы скопировать</i>\n\n"
             f"Передайте его в поддержку, чтобы мы могли вам помочь с подпиской 😌",
        reply_markup=KBM.info(), parse_mode="HTML")
    await callback_query.answer()

@router.callback_query(lambda c: c.data == "guide")
async def guide_callback(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.GUIDE_MAIN, reply_markup=KBM.guide(), parse_mode="Markdown")
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "phone_guide")
async def guide_phone_callback(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.GUIDE_PHONE, reply_markup=KBM.guide(), parse_mode="HTML")
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "pc_guide")
async def guide_pc_callback(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.GUIDE_PC, reply_markup=KBM.guide(), parse_mode="HTML")
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "tv_guide")
async def guide_tv_callback(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.GUIDE_TV, reply_markup=KBM.guide(), parse_mode="HTML")
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "back_to_main")
async def back_to_main(callback_query: types.CallbackQuery, state: FSMContext):
    tg_id = callback_query.from_user.id
    await state.clear()
    await callback_query.message.edit_text(
        text.TEXT_START,
        reply_markup=KBM.main_keyboard(is_admin(tg_id), private=callback_query.message.chat.type == "private"),
        parse_mode="HTML"
    )


@router.callback_query(lambda c: c.data == "usage_policy")
async def usage_policy(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.TEXT_USAGE_POLICY, reply_markup=KBM.usage_policy(), parse_mode="HTML")
    await callback_query.answer()

@router.callback_query(lambda c: c.data == "tg_proxy")
async def tg_proxy_list(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.TELEGRAM_PROXIES, reply_markup=KBM.telegram_proxies(), parse_mode="HTML")
    await callback_query.answer()

