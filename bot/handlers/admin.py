import logging
from datetime import datetime

from aiogram.types import BufferedInputFile
from bot.safe_funcs import *
from aiogram import Router, types
from aiogram.filters import Command
from bot.config import Config
from bot.DocumentController import DocumentController
import httpx

router = Router()
config = Config()
logger = logging.getLogger("BOT Admin logic")
logger.setLevel(logging.INFO)


@router.message(Command("check_admins"))
async def check_admins(message: types.Message):
    await message.answer(f"{config.ADMIN_IDS}")


@router.message(Command("create_sub"))
async def create_subscription(message: types.Message, backend_url: str):

    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    args = message.text.split(maxsplit=2)
    user_id = int(args[1].strip())

    # sub = await vpn_manager.create_subscription(user_id=user_id, sub_id=sub_id, plan=SubscriptionPeriod.MONTH_1)
    async with httpx.AsyncClient() as client:
        try:
            data = {
                "tg_id": user_id,
                "period": "MONTH_1"
            }
            response = await client.post(url=f"{backend_url}/subscriptions", json=data)
            sub = response.json()
            if sub:
                print(f"sub: {sub}")
                expiry_date = datetime.fromisoformat(
                    sub["expires_at"].replace('Z', '+00:00')
                ).strftime("%Y.%m.%d")
                await message.answer(f"✅ Подписка для пользователя {user_id} создана\n"
                                     f"ссылка <code>{config.SUB_CONV_URL}{sub["subId"]}</code>\n"
                                     f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
            else:
                await message.answer(f"❌ Ошибка при создании подписки")
        except Exception as e:
            print(f"BOT: {str(e)}")


@router.message(Command("get_sub"))
async def get_sub(message: types.Message, backend_url: str):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    try:
        args = message.text.split(maxsplit=2)
        user_id = int(args[1].strip())
        # sub = await vpn_manager.get_subscription(user_id)

        async with httpx.AsyncClient() as client:
            response = await client.get(f"{backend_url}/subscriptions/{user_id}")
            sub = response.json()
            logger.info(sub)
            if not sub:
                raise Exception("подписка отсутствует")
            expiry_date = datetime.fromisoformat(
                sub["expires_at"].replace('Z', '+00:00')
            ).strftime("%Y.%m.%d")
            await message.answer(f"✅ Подписка для пользователя {user_id} Обновлена\n"
                                     f"ссылка <code>{Config.SUB_CONV_URL}{sub['sub_id']}</code>\n"
                                     f"📅 подписка активна до {expiry_date}", parse_mode="HTML")

    except Exception as e:
        await message.answer(f"❌ Ошибка при получении подписки: {e}")


@router.message(Command("renew_sub"))
async def renew_subscription(message: types.Message, backend_url: str):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    try:
        args = message.text.split(maxsplit=2)
        user_id = int(args[1].strip())

        async with httpx.AsyncClient() as client:
            response = await client.get(f"{backend_url}/subscriptions/{user_id}")
            sub = response.json()

            payload = {
                "period": "MONTH_1",
                "tg_id": user_id,
            }
            response = await client.put(url=f"{backend_url}/subscriptions", json=payload)
            expiry_date_str = response.json()["expires_at"]
            if expiry_date_str:
                expiry_date = datetime.fromisoformat(
                    expiry_date_str.replace('Z', '+00:00')
                ).strftime("%Y.%m.%d")
                await message.answer(f"✅ Подписка для пользователя {user_id} обновлена\n\n"
                                     f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
            else:
                raise Exception("Ошибка при выдаче даты истечения из БД")


    except Exception as e:
        await message.answer(f"❌ Ошибка при продлении подписки, чекай логи: {e}")

@router.message(Command("remove_sub"))
async def remove_subscription(message: types.Message, backend_url: str):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    try:
        args = message.text.split(maxsplit=2)
        user_id = int(args[1].strip())

        async with httpx.AsyncClient() as client:

            response = (await client.delete(url=f"{backend_url}/subscriptions/{user_id}")).json()["status"]
            if response:
                await message.answer(f"✅ Подписка для пользователя {user_id} удалена\n\n")
            else:
                raise Exception("Ошибка при удалении даты истечения из БД")


    except Exception as e:
        await message.answer(f"❌ Ошибка при удалении подписки, чекай логи: {e}")


@router.message(Command("disable_sub"))
async def disable_subscription(message: types.Message, backend_url: str):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    try:
        args = message.text.split(maxsplit=2)
        user_id = int(args[1].strip())

        async with httpx.AsyncClient() as client:

            response = (await client.put(url=f"{backend_url}/subscriptions/{user_id}/disable")).json()["status"]
            if response:
                await message.answer(f"⚠️ Подписка для пользователя {user_id} отключена\n\n")
            else:
                raise Exception("Ошибка при отключении подписки")

    except Exception as e:
        await message.answer(f"❌ Ошибка при отключении подписки, чекай логи: {e}")


@router.message(Command("enable_sub"))
async def enable_subscription(message: types.Message, backend_url: str):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    try:
        args = message.text.split(maxsplit=2)
        user_id = int(args[1].strip())

        async with httpx.AsyncClient() as client:

            response = (await client.put(url=f"{backend_url}/subscriptions/{user_id}/enable")).json()["status"]
            if response:
                await message.answer(f"✅ Подписка для пользователя {user_id} включена\n\n")
            else:
                raise Exception("Ошибка при отключении подписки")

    except Exception as e:
        await message.answer(f"❌ Ошибка при отключении подписки, чекай логи: {e}")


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
async def mass_mail(message: types.Message, backend_url: str):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return

    # users = await vpn_manager.get_all_users_id()
    # TODO: create get req for all sub
    response = await httpx.AsyncClient().get(f"{backend_url}/clients")
    clients = (response.json())["clients"]
    text = message.text.removeprefix("/massMail").strip()
    if not text:
        await message.answer("❌ Используйте: /massMail <сообщение>")
        return

    try:

        await mass_mailing(message.bot, clients, text)
        await message.answer("✅ Сообщения были разосланы!")
    except Exception as e:
        await message.answer("❌ Ошибка рассылки сообщений")
        print(f"Возникла ошибка {str(e)}")


@router.message(Command("summary"))
async def get_summary(message: types.Message, backend_url: str):

    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("⛔ У вас нет прав для использования этой команды.")
        return
    async with httpx.AsyncClient() as client:

        response = await client.get(f"{backend_url}/summary")

        data = response.json()
        summary = await DocumentController.create_summary(data)

        await message.answer_document(
            BufferedInputFile(summary.read(), filename="summary.xlsx"),
            caption="📊 Отчёт по ключам VPN (ключи + пользователи)"
        )
    