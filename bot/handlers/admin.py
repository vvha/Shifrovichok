import logging
from datetime import datetime

from aiogram.types import BufferedInputFile
from bot.safe_funcs import *
from aiogram import Router, types
from aiogram.filters import Command
from bot.config import Config
from bot.DocumentController import DocumentController
from bot.utils import HTTPClient
from bot.keyboards import KeyboardManager as KBM
import bot.texts as text

import httpx

from bot.utils.essentials import admin_required, bytes2gb

router = Router()
config = Config()
logger = logging.getLogger("BOT Admin logic")
logger.setLevel(logging.INFO)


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
            sub = response.json()
            if sub:
                print(f"sub: {sub}")
                expiry_date = datetime.fromtimestamp(float(sub["expiryTime"]) / 1000).strftime("%Y.%m.%d")
                await message.answer(f"✅ Подписка для пользователя {user_id} создана\n\n"
                                     f"Ссылка <code>{config.SUB_CONV_URL}{sub["subId"]}</code>\n\n"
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
            sub = response.json()
            logger.info(sub)
            if not sub:
                raise Exception("подписка отсутствует")
            expiry_date = datetime.fromisoformat(
                sub["expiryTime"].replace('Z', '+00:00')
            ).strftime("%Y.%m.%d")
            traffic_left = bytes2gb((sub["totalGB"] - sub["usedTraffic"]) or 0)
            await message.answer(f"✅ Подписка для пользователя {user_id}\n\n"
                                 f"ссылка <code>{Config.SUB_CONV_URL}{sub['subId']}</code>\n\n"
                                 f"📅 подписка активна до {expiry_date}"
                                 f"📲 Остаток трафика обхода: {traffic_left} ГБ", parse_mode="HTML")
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
            sub = response.json()
            payload = {
                "period": "MONTH_1",
                "tg_id": user_id,
            }
            response = await backend_client.put(url=f"/subscriptions", json=payload)
            expiry_date_str = response.json()["expiryTime"]
            if expiry_date_str:
                # expiry_date = datetime.fromtimestamp(float(expiry_date_str)/1000).strftime("%Y.%m.%d")
                expiry_date = datetime.fromisoformat(expiry_date_str).strftime("%d.%m.%Y")
                await message.answer(f"✅ Подписка для пользователя {user_id} обновлена\n\n"
                                     f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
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
            response = await backend_client.get(url=f"/subscriptions/{user_id}")
            sub = response.json()
            payload = {
                "period": plan,
                "tg_id": user_id,
            }
            response = await backend_client.put(url=f"/subscriptions", json=payload)
            expiry_date_str = response.json()["expiryTime"]
            if expiry_date_str:
                # expiry_date = datetime.fromtimestamp(float(expiry_date_str)/1000).strftime("%Y.%m.%d")
                expiry_date = datetime.fromisoformat(expiry_date_str).strftime("%d.%m.%Y")
                await message.answer(f"✅ Подписка для пользователя {user_id} обновлена\n\n"
                                     f"📅 подписка активна до {expiry_date}", parse_mode="HTML")
                client_message = (f"Подписка успешно продлена до {expiry_date}\n\n"
                           f"Спасибо, что выбрали меня!😊")
                await message.bot.send_message(user_id, client_message)
            else:
                raise Exception("Ошибка при выдаче даты истечения из БД")


        except Exception as e:
            await message.answer(f"❌ Ошибка при продлении подписки, чекай логи: {e}")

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

            async with httpx.AsyncClient() as client:

                response = (await backend_client.put(url=f"/subscriptions/{user_id}/enable")).json()["status"]
                if response:
                    await message.answer(f"✅ Подписка для пользователя {user_id} включена\n\n")
                else:
                    raise Exception("Ошибка при отключении подписки")

        except Exception as e:
            await message.answer(f"❌ Ошибка при отключении подписки, чекай логи: {e}")


@router.message(Command("send_message"))
@admin_required
async def send_message_cmd(message: types.Message):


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
@admin_required
async def mass_mail(message: types.Message, backend_client: HTTPClient):


    async with backend_client:
        # users = await vpn_manager.get_all_users_id()
        # TODO: create get req for all sub
        response = await backend_client.get(url=f"/clients")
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
@admin_required
async def get_summary(message: types.Message, backend_client: HTTPClient):

    async with backend_client:

        response = await backend_client.get(f"/summary")

        data = response.json()
        summary = await DocumentController.create_summary(data)

        await message.answer_document(
            BufferedInputFile(summary.read(), filename="summary.xlsx"),
            caption="📊 Отчёт по ключам VPN (ключи + пользователи)"
        )



@router.callback_query(lambda c: c.data == "admin_panel")
async def admin_panel_legacy(callback_query: types.CallbackQuery):
    # Кнопка из старых сообщений: панель теперь открывается как веб-приложение
    await callback_query.answer("Меню обновилось. Отправьте /start, чтобы открыть админ-панель.", show_alert=True)

