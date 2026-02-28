import logging
import asyncio
import os
from fastapi import FastAPI
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from bot.bot_manager import BotManager
from bot.api.expiring import router

load_dotenv()

logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )


bot_manager = BotManager(token=os.getenv("BOT_TOKEN"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Основная функция запуска бота"""

    # Запускаем поллинг (опрос серверов Telegram)
    app.state.bot = bot_manager
    task = asyncio.create_task(bot_manager.start())

    yield

    task.cancel()
    await bot_manager.stop()

app = FastAPI(lifespan=lifespan)

app.include_router(router)

# if __name__ == '__main__':
#     try:
#         asyncio.run(main())
#     except KeyboardInterrupt:
#         print('Бот выключен')
#     except Exception as e:
#         print(f'Произошла ошибка: {e}')
