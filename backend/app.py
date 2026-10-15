import datetime
from dataclasses import dataclass

from .Config import Config
from fastapi import FastAPI
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import logging
from backend.services.vpn_management.VPNManager import VPNManager
from backend.api.main import router
from backend.scheduledtasks.expiring import ExpiringTaskHandler
from .services import DBManager
from .services.SubscriptionService import SubscriptionService
from .services.TgBot import TgBot
from .services.vpn_management.RemnawaveClient import RemnawaveClient

# Настройка базового логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

def func():
    print("hello")

@dataclass
class Container:
    database: DBManager
    vpn_panel: RemnawaveClient
    tg_bot: TgBot


async def get_container(config: Config) -> Container:

    db_manager = DBManager(config.DATABASE_URL)
    vpn_panel = RemnawaveClient(
        base_url=config.REMNAWAVE_BASE_URL, token=config.REMNAPANEL_X_SECRET_KEY,
        external_squad_uuid=config.EXTERNAL_SQUAD_UUID, internal_squads_uuid=config.INTERNAL_SQUADS_UUID
    )
    tg_bot = TgBot( base_url=config.BOT_URL, token=config.BOT_X_SECRET_KEY)
    return Container(database=db_manager, vpn_panel=vpn_panel, tg_bot=tg_bot)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # создаем инстанс при старте
    config = Config()
    task_days_compare = config.TASK_DAYS_COMPARE
    check_expiry_immediately = config.CHECK_EXPIRY_IMMEDIATELY

    container: Container = await get_container(config=config)


    print("initializing Subscription Service...")
    sub_service = SubscriptionService(vpn_panel=container.vpn_panel, subscriptions=container.database, tg_bot=container.tg_bot)

    print("Subscription Service is started")
    app.state.sub_service = sub_service
    app.state.config = config
    scheduler = AsyncIOScheduler()
    if config.CHECK_EXPIRY_SERVICE:
        scheduler.add_job(
            ExpiringTaskHandler.check_expiring,
            trigger="cron",
            hour=1,
            minute=0,
            timezone="Europe/Moscow",
            kwargs={"days": task_days_compare, "sub_service": sub_service}
        )

        if check_expiry_immediately:
            await ExpiringTaskHandler.check_expiring(days=task_days_compare, sub_service=sub_service)
    scheduler.start()
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(router)
