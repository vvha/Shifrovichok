import uuid

from aiogram.types import BufferedInputFile

from bot.safe_funcs import *
from aiogram import Router, types
from aiogram.filters import Command
from bot.services.vpn_management.interfaces import IVPNManager, SubscriptionPeriod
from bot.config import Config
from bot.services.DocumentController import DocumentController

router = Router()
config = Config()


@router.message(Command("check_admins"))
async def check_admins(message: types.Message):
    await message.answer(f"{config.ADMIN_IDS}")


@router.message(Command("create_sub"))
async def create_subscription(message: types.Message, vpn_manager: IVPNManager):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return


    args = message.text.split(maxsplit=2)
    user_id = int(args[1].strip())
    sub_id = str(uuid.uuid4())
    print(f"trigger {user_id}, {sub_id}")
    sub = await vpn_manager.create_subscription(user_id=user_id, sub_id=sub_id, plan=SubscriptionPeriod.MONTH_1)
    if sub:
        expiry_date = sub["expires_at"].strftime("%Y.%m.%d")
        await message.answer(f"✅ Подписка для пользователя {user_id} создана\n"
                             f"ссылка <code>{Config.SUB_CONV_URL}{sub_id}</code>\n"
                             f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
    else:
        await message.answer(f"❌ Ошибка при создании подписки")



@router.message(Command("get_sub"))
async def get_sub(message: types.Message, vpn_manager: IVPNManager):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    try:
        args = message.text.split(maxsplit=2)
        user_id = int(args[1].strip())
        sub = await vpn_manager.get_subscription(user_id)
        if not sub:
            raise Exception("подписка отсутствует")
        expiry_date = sub["expires_at"].strftime("%Y.%m.%d")
        await message.answer(f"✅ Подписка для пользователя {user_id} Обновлена\n"
                                 f"ссылка <code>{Config.SUB_CONV_URL}{sub['sub_id']}</code>\n"
                                 f"📅 подписка активна до {expiry_date}", parse_mode="HTML")

    except Exception as e:
        await message.answer(f"❌ Ошибка при получении подписки: {e}")


@router.message(Command("renew_sub"))
async def renew_subscription(message: types.Message, vpn_manager: IVPNManager):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    try:
        args = message.text.split(maxsplit=2)
        user_id = int(args[1].strip())
        sub = await vpn_manager.get_subscription(user_id)
        expiry_date = await vpn_manager.renew_subscription(subscription_id=sub['sub_id'], plan=SubscriptionPeriod.MONTH_1)
        if expiry_date:
            expiry_date = expiry_date.strftime("%Y.%m.%d")
            await message.answer(f"✅ Подписка для пользователя {user_id} Обновлена\n"
                                 f"ссылка <code>{Config.SUB_CONV_URL}{sub['sub_id']}</code>\n"
                                 f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
        else:
            raise Exception("Ошибка при выдаче даты истечения из БД")

    except Exception as e:
        await message.answer(f"❌ Ошибка при создании подписки, чекай логи: {e}")


@router.message(Command("send_message"))
async def send_message_cmd(message: types.Message):
    if message.from_user.id not in config.ADMIN_IDS:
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
    if message.from_user.id not in config.ADMIN_IDS:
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

@router.message(Command("summary"))
async def get_summary(message: types.Message, vpn_manager: IVPNManager):

    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    data = await vpn_manager.get_all_clients_subscriptions()
    summary = await DocumentController.create_summary(data)

    await message.answer_document(
        BufferedInputFile(summary.read(), filename="summary.xlsx"),
        caption="📊 Отчёт по ключам VPN (ключи + пользователи)"
    )
    