import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
import bot.handlers.start as start
import bot.handlers.subscription as subscription
import bot.handlers.admin as admin
import asyncio
from dotenv import load_dotenv
import os

logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )



async def main():
    """Основная функция запуска бота"""

    load_dotenv()
    # Инициализация бота и диспетчера с хранилищем состояний
    bot = Bot(token=os.getenv("BOT_TOKEN"))

    storage = MemoryStorage()  # Хранилище для FSM (состояний)
    dp = Dispatcher(storage=storage)
    print("creating dispatcher...")
    dp["backend_url"] = str(os.getenv("BACKEND_URL"))
    # dp["backend_url"] = "http://localhost:5000/backend"
    dp.include_router(start.router)
    dp.include_router(subscription.router)
    dp.include_router(admin.router)

    # Запускаем поллинг (опрос серверов Telegram)
    print("starting bot...")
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
