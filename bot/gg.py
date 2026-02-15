import os
from dotenv import load_dotenv
import json
import base64
import asyncio
from datetime import datetime, UTC
from sqlalchemy.ext.asyncio import AsyncEngine
import uuid
from bot.services.vpn_management.VPNManager import VPNManager
from bot.services.vpn_management.interfaces import SubscriptionPeriod
from bot.services.DBManager import DBManager
# from services.vpn_management.XUIServerClient import XUIServerClient, SubscriptionPeriod
from services.vpn_management.ServerPool import ServerPool
from bot.models import Base
# response1 = requests.get("https://conn.shifrovichok.ru:25500/sub/vvha", verify=False)
# response2 = requests.get("https://conn.shifrovichok.ru:2096/sub/1254525557")


def decode(s):
    return base64.b64decode(s).decode('utf-8')


def encode(s):
    return base64.b64encode(s.encode('utf-8'))

def create_url(domain, port, route):
    return f"https://{domain}:{port}/{route}"

async def main():

    time_ = datetime.now(UTC).strftime("%Y-%m-%d")

    load_dotenv()
    servers_credentials = os.getenv("SERVERS_CREDENTIALS", "[]")
    servers_credentials = json.loads(servers_credentials)

    serv_pool = ServerPool()
    # for server in servers_credentials:
    #     await serv_pool.add_server(name=server["server_name"], config=server)
    uid = "16f5be8b-7b14-4a30-8a85-efff31dfc08d"
    subId = "test"
    plan = SubscriptionPeriod.MONTH_1

    async def init_db(engine: AsyncEngine) -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    POSTGRES_USER = os.getenv("POSTGRES_USER")
    POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")
    DB_PORT = os.getenv("DB_PORT")
    POSTGRES_DB = os.getenv("POSTGRES_DB")

    vpn_manager = VPNManager(config=servers_credentials, db_url=f"postgresql+asyncpg://"
                                                                f"{POSTGRES_USER}:{POSTGRES_PASSWORD}"
                                                                f"@localhost:{DB_PORT}/{POSTGRES_DB}")
    await vpn_manager.init()
    # print(await vpn_manager.db_manager.get_subscription(int(os.getenv("MY_ID"))))
    active_users = [746025774]
    db_manager = DBManager(f"postgresql+asyncpg://"
                            f"{POSTGRES_USER}:{POSTGRES_PASSWORD}"
                            f"@localhost:{DB_PORT}/{POSTGRES_DB}")
    print(await db_manager.add_client(123))
    # print(len(active_users))
    # for tg_user in active_users:
    #     uid = str(uuid.uuid4())
    #     await vpn_manager.db_manager.add_client(tg_id=tg_user)
    #     client_id = await vpn_manager.db_manager.get_client(tg_user)
    #     sub = await vpn_manager.create_subscription(user_id=client_id, sub_id=uid, plan=SubscriptionPeriod.MONTH_1)
    #     # await vpn_manager.get_subscription(tg_id=tg_user)
    #     print(f"/send_message {tg_user} Ваш ключ: https://sub.shifrovichok.ru:25500/sub/{sub["subId"]}")
    # print(await vpn_manager.get_subscription(746025774))
    # print(await vpn_manager.get_all_users_id())

if __name__ == "__main__":
    asyncio.run(main())
