from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import MenuButtonWebApp, ReplyMarkupUnion, WebAppInfo

import bot.handlers.start as start
import bot.handlers.subscription as subscription
import bot.handlers.admin as admin
import bot.handlers.payments as payments
import bot.handlers.referral as referral
import bot.handlers.cabinet as cabinet
import bot.handlers.promo as promo
import bot.handlers.admin_promo as admin_promo
import bot.handlers.admin_subs as admin_subs
from .middlewares import BlacklistMiddleware
import bot.safe_funcs as safe_func
import logging
import os
from aiogram.client.session.aiohttp import AiohttpSession
from aiohttp import BasicAuth

from .config import Config
from .utils import HTTPClient

config = Config()

class BotManager:
    def __init__(self, token: str):

        self.logger = logging.getLogger("Bot")
        self.logger.setLevel(logging.INFO)
        # Инициализация бота и диспетчера с хранилищем состояний

        bot_kwargs = {
            "token": token,
        }

        if config.USE_PROXY:
            proxy_url = config.TELEGRAM_PROXY_FOR_BOT
            session = AiohttpSession(proxy=proxy_url)
            bot_kwargs["session"] = session
        self._bot = Bot(**bot_kwargs)
        self.storage = MemoryStorage()  # Хранилище для FSM (состояний)
        self.dp = Dispatcher(storage=self.storage)
        self.logger.info("creating dispatcher...")

        self.dp["backend_url"] = config.BACKEND_URL
        self.dp["payment_url"] = config.PAYMENT_URL
        self.dp["backend_client"] = HTTPClient(
            base_url=config.BACKEND_URL,
            secret_token=config.BACKEND_X_SECRET_KEY
        )
        # dp["backend_url"] = "http://localhost:5000/backend"

        blacklist = BlacklistMiddleware()
        self.dp.message.outer_middleware(blacklist)
        self.dp.callback_query.outer_middleware(blacklist)

        self.dp.include_router(start.router)
        self.dp.include_router(subscription.router)
        self.dp.include_router(admin.router)
        self.dp.include_router(admin_subs.router)
        self.dp.include_router(payments.router)
        self.dp.include_router(referral.router)
        self.dp.include_router(cabinet.router)
        self.dp.include_router(promo.router)
        self.dp.include_router(admin_promo.router)

    async def start(self):
        self.logger.info("Deleting webhook...")

        await self._bot.delete_webhook(drop_pending_updates=True)

        # Кнопка рядом с полем ввода открывает кабинет внутри Telegram
        if config.WEB_URL.startswith("https://"):
            try:
                await self._bot.set_chat_menu_button(
                    menu_button=MenuButtonWebApp(text="Кабинет", web_app=WebAppInfo(url=config.WEB_URL)))
            except Exception as e:
                self.logger.error(f"Menu button error: {e}")

        self.logger.info("Starting polling...")

        await self.dp.start_polling(self._bot)

    async def stop(self):
        await self.dp["backend_client"].aclose()
        await self._bot.session.close()

    def get_bot(self):
        return self._bot

    async def send_message(self, tg_id: int, text: str, buttons: ReplyMarkupUnion | None = None):
        await safe_func.send_message_to_user(bot=self._bot, user_id=tg_id, text=text, reply_markup=buttons)

    async def send_message_to_admin(self, text: str):
        for admin_id in config.ADMIN_IDS:
            try:
                await safe_func.send_message_to_user(bot=self._bot, user_id=admin_id, text=text)
            except Exception as e:
                self.logger.error(e)
                return False
        return True