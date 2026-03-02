import datetime

from .Config import Config
from fastapi import FastAPI
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import logging
from backend.services.vpn_management.VPNManager import VPNManager
from backend.api.Router import router
from backend.scheduledtasks.expiring import ExpiringTaskHandler

# Настройка базового логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

def func():
    print("hello")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # создаем инстанс при старте
    config = Config()
    db_url = config.DATABASE_URL
    bot_url = config.BOT_URL
    task_days_compare = config.TASK_DAYS_COMPARE
    check_expiry_immediately = config.CHECK_EXPIRY_IMMEDIATELY
    credentials = config.SERVERS_CREDENTIALS
    # credentials = [{"server_name": "Russia", "domain": "subs.shifrovichok.ru", "port": "23295","route": "I9bOanvZi786EZpne0", "login": "moonique", "password": "M8Ab4hJk03", "inbound_ids": [2]}]



    print("initializing VPN Manager...")
    vpn_manager = VPNManager(config=credentials, db_url=db_url, bot_url=bot_url)
    await vpn_manager.init()

    print("VPN Manager is started")
    app.state.vpn_manager = vpn_manager

    scheduler = AsyncIOScheduler()

    scheduler.add_job(
        ExpiringTaskHandler.check_expiring,
        trigger="cron",
        hour=12,
        minute=0,
        timezone="Europe/Moscow",
        kwargs={"days": task_days_compare}
    )

    if check_expiry_immediately:
        await ExpiringTaskHandler.check_expiring(days=task_days_compare)
    scheduler.start()
    yield

    await vpn_manager.close()


app = FastAPI(lifespan=lifespan)
app.include_router(router)
