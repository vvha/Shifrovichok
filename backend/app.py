import datetime
from dataclasses import dataclass

from .Config import Config
from fastapi import FastAPI
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import logging
from backend.api.main import router
from backend.scheduledtasks.expiring import ExpiringTaskHandler
from backend.scheduledtasks.db_dump import DbDumpTaskHandler
from .services import DBManager
from .services.SubscriptionService import SubscriptionService
from .services.ReferralService import ReferralService
from .services.AccountService import AccountService
from .services.PromoService import PromoService
from .services.AccessControl import Blacklist, payment_limiter, reissue_limiter, promo_limiter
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
    app.state.referrals = ReferralService(db=container.database, sub_service=sub_service)
    app.state.db = container.database
    app.state.promos = PromoService(db=container.database, sub_service=sub_service,
                                    referrals=app.state.referrals, tg_bot=container.tg_bot)
    app.state.accounts = AccountService(
        db=container.database, sub_service=sub_service, tg_bot=container.tg_bot, secret=config.X_SECRET_KEY)
    app.state.config = config
    app.state.tg_bot = container.tg_bot
    app.state.blacklist = Blacklist(container.tg_bot)
    await app.state.blacklist.refresh()
    app.state.payment_limiter = payment_limiter()
    app.state.reissue_limiter = reissue_limiter()
    app.state.promo_limiter = promo_limiter()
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

    if config.DB_DUMP_TG_ID:
        scheduler.add_job(
            DbDumpTaskHandler.send_dump,
            trigger="interval",
            days=2,
            kwargs={
                "database_url": config.DATABASE_URL,
                "tg_bot": container.tg_bot,
                "tg_id": config.DB_DUMP_TG_ID,
            },
        )

        if config.DB_DUMP_IMMEDIATELY:
            await DbDumpTaskHandler.send_dump(
                database_url=config.DATABASE_URL,
                tg_bot=container.tg_bot,
                tg_id=config.DB_DUMP_TG_ID,
            )
    scheduler.add_job(app.state.blacklist.refresh, trigger="interval", minutes=15)
    scheduler.start()
    yield


app = FastAPI(
    root_path="/backend",
    lifespan=lifespan)
app.include_router(router)
