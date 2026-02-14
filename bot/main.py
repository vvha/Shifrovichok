import requests
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
import bot.handlers.start as start
import bot.handlers.subscription as subscription
import bot.handlers.admin as admin
import asyncio
import json
from config import Config
from dotenv import load_dotenv
from bot.services.vpn_management.VPNManager import VPNManager
import os


def create_db_url():
    return (f"postgresql+asyncpg://"
            f"{os.getenv('POSTGRES_USER')}:"
            f"{os.getenv('POSTGRES_PASSWORD')}"
            f"@localhost:"
            f"{os.getenv('DB_PORT')}/"
            f"{os.getenv('POSTGRES_DB')}")


async def main():
    """Основная функция запуска бота"""

    load_dotenv()

    servers_credentials = os.getenv("SERVERS_CREDENTIALS", "[]")
    servers_credentials = json.loads(servers_credentials)

    vpn_manager = VPNManager(config=servers_credentials, db_url=create_db_url())
    await vpn_manager.init()
    # Инициализация бота и диспетчера с хранилищем состояний
    bot = Bot(token=os.getenv("BOT_TOKEN"))
    storage = MemoryStorage()  # Хранилище для FSM (состояний)

    dp = Dispatcher(storage=storage)
    dp["vpn_manager"] = vpn_manager
    dp.include_router(start.router)
    dp.include_router(subscription.router)
    dp.include_router(admin.router)

    # Запускаем поллинг (опрос серверов Telegram)
    await dp.start_polling(bot)

    # Закрываем сессию бота при завершении
    await bot.session.close()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print('Бот выключен')
    except Exception as e:
        print(f'Произошла ошибка: {e}')
