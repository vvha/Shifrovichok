from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
import bot.handlers.start as start
import bot.handlers.subscription as subscription
import bot.handlers.admin as admin
import bot.safe_funcs as safe_func
import logging
import os


class BotManager:
    def __init__(self, token: str):

        self.logger = logging.getLogger("Bot")
        self.logger.setLevel(logging.INFO)
        # Инициализация бота и диспетчера с хранилищем состояний
        self._bot = Bot(token=token)
        self.storage = MemoryStorage()  # Хранилище для FSM (состояний)
        self.dp = Dispatcher(storage=self.storage)
        self.logger.info("creating dispatcher...")

        self.dp["backend_url"] = str(os.getenv("BACKEND_URL"))
        # dp["backend_url"] = "http://localhost:5000/backend"

        self.dp.include_router(start.router)
        self.dp.include_router(subscription.router)
        self.dp.include_router(admin.router)

    async def start(self):
        await self.dp.start_polling(self._bot)

    async def stop(self):
        await self._bot.session.close()

    def get_bot(self):
        return self._bot

    async def send_message(self, tg_id: int, text: str):
        await safe_func.send_message_to_user(bot=self._bot, user_id=tg_id, text=text)