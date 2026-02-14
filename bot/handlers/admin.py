import uuid
from bot.safe_funcs import *
from aiogram import Router, types, F
from aiogram.filters import Command, CommandStart
import bot.texts as text
from bot.keyboards import TEXT as BTN_TEXT, KeyboardManager as KBM
from bot.services.vpn_management.interfaces import IVPNManager, SubscriptionPeriod
from bot.config import Config
router = Router()

@router.message(Command("check_admins"))
async def check_admins(message: types.Message):
    config = Config()
    print(config.ADMIN_IDS)

@router.message(Command("create_sub"))
async def create_subscription(message: types.Message, vpn_manager: IVPNManager):
    if message.from_user.id not in Config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    try:
        args = message.text.split(maxsplit=2)
        user_id = int(args[1].strip())
        sub_id = uuid.uuid4()
        sub = await vpn_manager.create_subscription(user_id=user_id, sub_id=sub_id, plan=SubscriptionPeriod.MONTH_1)
        if sub:
            expiry_date = sub["expires_at"].strftime("%Y.%m.%d")
            await message.answer(f"✅ Подписка для пользователя {user_id} создана\n"
                                 f"ссылка <code>{Config.SUB_CONV_URL}{sub_id}</code>\n"
                                 f"📅 подписка активна до {expiry_date}", parse_mode="HTML")

    except Exception as e:
        await message.answer(f"❌ Ошибка при создании подписки, чекай логи: {e}")


@router.message(Command("renew_sub"))
async def renew_subscription(message: types.Message, vpn_manager: IVPNManager):
    if message.from_user.id not in Config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    try:
        args = message.text.split(maxsplit=2)
        user_id = int(args[1].strip())
        sub = await vpn_manager.get_subscription(user_id)
        sub = await vpn_manager.renew_subscription(subscription_id=sub["sub_id"], plan=SubscriptionPeriod.MONTH_1)
        if sub:
            expiry_date = sub["expires_at"].strftime("%Y.%m.%d")
            await message.answer(f"✅ Подписка для пользователя {user_id} Обновлена\n"
                                 f"ссылка <code>{Config.SUB_CONV_URL}{sub["sub_id"]}</code>\n"
                                 f"📅 подписка активна до {expiry_date}", parse_mode="HTML")

    except Exception as e:
        await message.answer(f"❌ Ошибка при создании подписки, чекай логи: {e}")


@router.message(Command("send_message"))
async def send_message_cmd(message: types.Message):
    if message.from_user.id not in Config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    args = message.text.split(maxsplit=2)
    if len(args) < 3:
        await message.answer("❌ Используйте: /send_message <user_id> <сообщение>")
        return

    try:
        user_id = int(args[1])
        text_to_send = args[2]

        await message.bot.send_message(user_id, text_to_send)
        await message.answer(f"✅ Сообщение отправлено пользователю {user_id}.")
    except Exception as e:
        await message.answer(f"❌ Ошибка при отправке: {e}")

@router.message(Command("massMail"))
async def mass_mail(message: types.Message, vpn_manager: IVPNManager):
    if message.from_user.id not in Config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    users = await vpn_manager.get_all_users_id()
    text = message.text.removeprefix("/massMail").strip()
    if not text:
        await message.answer("❌ Используйте: /massMail <сообщение>")
        return

    try:

        await mass_mailing(message.bot, users, text)
        await message.answer("✅ Сообщения были разосланы!")
    except Exception as e:
        await message.answer("❌ Ошибка рассылки сообщений")
        print(f"Возникла ошибка {str(e)}")