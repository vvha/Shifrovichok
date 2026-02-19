import os
from dotenv import load_dotenv
import json
import base64
import asyncio
from datetime import datetime, UTC
from sqlalchemy.ext.asyncio import AsyncEngine
import uuid
from bot.services.vpn_management.VPNManager import VPNManager
from bot.services.vpn_management.interfaces import SubscriptionPeriod, IServerClient, IServerPool
from bot.services.DBManager import DBManager
from services.vpn_management.XUIServerClient import XUIServerClient, SubscriptionPeriod
from services.vpn_management.ServerPool import ServerPool
from bot.models import Base
# response1 = requests.get("https://conn.shifrovichok.ru:25500/sub/vvha", verify=False)
# response2 = requests.get("https://conn.shifrovichok.ru:2096/sub/1254525557")


def decode(s):
    return base64.b64decode(s).decode('utf-8')


def encode(s):
    return base64.b64encode(s.encode('utf-8'))

def create_url(domain, port, route) -> str:
    return f"https://{domain}:{port}/{route}"

async def XUIinstance():

    client = XUIServerClient(
        name="Russia",
        login="moonique",
        password="M8Ab4hJk03",
        url=create_url("sub.shifrovichok.ru", "23295", "I9bOanvZi786EZpne0"),
        inbound_ids=[2]
    )
    await client.connect()
    inb = await client._get_inbound(2)
    for el in [[client["id"], client["subId"]] for client in inb["clients"]]:
        print(el)
    # print(await client.disable_subscription(subscription_id="test"))
    # print(await client.enable_subscription(subscription_id="test"))

async def serverPoolInstance(config):

    serverpool: IServerPool = ServerPool()
    servers_credentials = os.getenv("SERVERS_CREDENTIALS", "[]")
    servers_credentials = json.loads(servers_credentials)

    for server in servers_credentials:
        await serverpool.add_server(name=server["server_name"], config=server)

    # serverpool.remove_subscription()


async def DBMinstance():
    POSTGRES_USER = os.getenv("POSTGRES_USER")
    POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")
    DB_PORT = os.getenv("DB_PORT")
    POSTGRES_DB = os.getenv("POSTGRES_DB")
    DB_URL = os.getenv("DB_URL")
    db_manager = DBManager(f"postgresql+asyncpg://"
                           f"{POSTGRES_USER}:{POSTGRES_PASSWORD}"
                           f"@{DB_URL}:{DB_PORT}/{POSTGRES_DB}")

    # tg_ids = await db_manager.get_all_clients_tg()
    # for tg_id in tg_ids:
    #     print(tg_id)
    #     try:
    #         print((await db_manager.get_subscription(tg_id=tg_id))["sub_id"])
    #     except:
    #         print("error")

    print(await db_manager.get_all_clients_subscriptions())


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
    # await vpn_manager.init()
    # # print(await vpn_manager.db_manager.get_subscription(int(os.getenv("MY_ID"))))
    # active_users = [746025774]
    # db_manager = DBManager(f"postgresql+asyncpg://"
    #                         f"{POSTGRES_USER}:{POSTGRES_PASSWORD}"
    #                         f"@localhost:{DB_PORT}/{POSTGRES_DB}")
    # print(await db_manager.add_client(123))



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
    # asyncio.run(main())
    load_dotenv()
    # asyncio.run(XUIinstance())
    asyncio.run(DBMinstance())
    # print(decode("dmxlc3M6Ly8xQHN1Yi5zaGlmcm92aWNob2sucnU6NDQzP2VuY3J5cHRpb249bm9uZSZmcD1jaHJvbWUmcGJrPW5jb1htbHRDSzFibGtxNUt6MmdGQlRYaG1XVDV3c3NCZVNvd25Fc2dDQmsmc2VjdXJpdHk9cmVhbGl0eSZzaWQ9YmVkMDljYjQxMiZzbmk9bS5vay5ydSZzcHg9JTJGcEN5bTAzbVZ0cWlTcmExJnR5cGU9dGNwIyVGMCU5RiU4NyVCNyVGMCU5RiU4NyVCQSUyMCVEMCVBMCVEMCVCRSVEMSU4MSVEMSU4MSVEMCVCOCVEMSU4RiUyMFlUJTIwJUQwJUIxJUQwJUI1JUQwJUI3JTIwJUQxJTgwJUQwJUI1JUQwJUJBJUQwJUJCJUQwJUIwJUQwJUJDJUQxJThCJTIwJTdDJTIwVEcKdmxlc3M6Ly8xQHN1Yi5zaGlmcm92aWNob2sucnU6ODQ0Mz9lbmNyeXB0aW9uPW5vbmUmZnA9Y2hyb21lJnBiaz1PdUZOZjgzSHpLVEdrU1RrcUNHVzhDMkZuc2hyWE1LSUlhTjloVkpfR204JnNlY3VyaXR5PXJlYWxpdHkmc2lkPTNjZTE2NTJiYmVhMWU4JnNuaT1tLm9rLnJ1JnNweD0lMkZpRnE0QzZZbkR4Sm41bHUmdHlwZT10Y3AjJUYwJTlGJTg3JUI3JUYwJTlGJTg3JUJBJTIwMiUyMCVEMCVBMCVEMCVCRSVEMSU4MSVEMSU4MSVEMCVCOCVEMSU4RiUyMFlUJTIwJUQwJUIxJUQwJUI1JUQwJUI3JTIwJUQxJTgwJUQwJUI1JUQwJUJBJUQwJUJCJUQwJUIwJUQwJUJDJUQxJThCJTIwJTdDJTIwVEcKdmxlc3M6Ly8xQGZpbi5zaGlmcm92aWNob2sucnU6NDQzP2VuY3J5cHRpb249bm9uZSZmcD1jaHJvbWUmcGJrPU05TlNvaFp6ZTVDa2VzYk9GYk9VNl81TThfU3RCOXhMLWFqcGdZUWZnV00mc2VjdXJpdHk9cmVhbGl0eSZzaWQ9YTlmZmY2MWYwZDI1JnNuaT1vay5ydSZzcHg9JTJGU0IxS2h4ejdoQkpMZUNFJnR5cGU9dGNwIyVGMCU5RiU4NyVBQiVGMCU5RiU4NyVBRSUyMCVEMCVBNCVEMCVCOCVEMCVCRCVEMCVCQiVEMSU4RiVEMCVCRCVEMCVCNCVEMCVCOCVEMSU4Rgp2bGVzczovLzFAZmluLnNoaWZyb3ZpY2hvay5ydTo4NDQzP2F1dGhvcml0eT0mZW5jcnlwdGlvbj1ub25lJmZwPWNocm9tZSZwYms9TTlOU29oWnplNUNrZXNiT0ZiT1U2XzVNOF9TdEI5eEwtYWpwZ1lRZmdXTSZzZWN1cml0eT1yZWFsaXR5JnNlcnZpY2VOYW1lPSZzaWQ9YTlmZmY2MWYwZDI1JnNuaT1vay5ydSZzcHg9JTJGTjV4b2U1UGtTOWJmWTBJJnR5cGU9Z3JwYyMlRjAlOUYlODclQUIlRjAlOUYlODclQUUlMjAlRDAlQTQlRDAlQjglRDAlQkQlRDAlQkIlRDElOEYlRDAlQkQlRDAlQjQlRDAlQjglRDElOEYKdmxlc3M6Ly8xQGdlcm0uc2hpZnJvdmljaG9rLnJ1OjQ0Mz9lbmNyeXB0aW9uPW5vbmUmZnA9Y2hyb21lJnBiaz1xS2xSaEFIUy1jUjc3SkxoYkpEWGFCYlRKMlB2UnI5OHZ6OFBJMzBndlc0JnNlY3VyaXR5PXJlYWxpdHkmc2lkPWYyNmU5OTM3YTM3NTEzJnNuaT15YW5kZXgubmV0JnNweD0lMkZFRDgxU3lBb0hBQWI1UTMmdHlwZT10Y3AjJUYwJTlGJTg3JUE5JUYwJTlGJTg3JUFBJTIwJUQwJTkzJUQwJUI1JUQxJTgwJUQwJUJDJUQwJUIwJUQwJUJEJUQwJUI4JUQxJThGCnZsZXNzOi8vMUBnZXJtLnNoaWZyb3ZpY2hvay5ydTo4NDQzP2VuY3J5cHRpb249bm9uZSZmcD1jaHJvbWUmcGJrPVZxeHA3LWJPRjhxT1V3N2d6TVJEandLNFZuaVdfRDRxR050enU0U3JVbWsmc2VjdXJpdHk9cmVhbGl0eSZzaWQ9MjhkMCZzbmk9eWFuZGV4Lm5ldCZzcHg9JTJGc0lFNU1sdkdXeURzMXJyJnR5cGU9dGNwIyVGMCU5RiU4NyVBOSVGMCU5RiU4NyVBQSUyMDIlMjAlRDAlOTMlRDAlQjUlRDElODAlRDAlQkMlRDAlQjAlRDAlQkQlRDAlQjglRDElOEYKdmxlc3M6Ly8xQDIxMi4yMzMuNzUuMTA2Ojg0NDM"))