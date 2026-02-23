import uvicorn
import uuid
import datetime
from .Config import Config
from fastapi import FastAPI, Request, HTTPException, Depends
from contextlib import asynccontextmanager
import logging
from backend.services.interfaces import IVPNManager
from backend.services.vpn_management.VPNManager import VPNManager
from backend.BaseModels.Subscriptions import SubscriptionRequest
import backend.utils.dt as dt

# Настройка базового логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("Backend Router")
logger.setLevel(logging.DEBUG)

def get_vpn_manager(request: Request) -> IVPNManager:
    return request.app.state.vpn_manager



@asynccontextmanager
async def lifespan(app: FastAPI):
    # создаем инстанс при старте
    config = Config()
    credentials = config.SERVERS_CREDENTIALS
    # credentials = [{"server_name": "Russia", "domain": "subs.shifrovichok.ru", "port": "23295","route": "I9bOanvZi786EZpne0", "login": "moonique", "password": "M8Ab4hJk03", "inbound_ids": [2]}]
    db_url = config.DATABASE_URL
    print("initializing VPN Manager...")
    vpn_manager = VPNManager(config=credentials, db_url=db_url)
    await vpn_manager.init()
    print("VPN Manager is started")
    app.state.vpn_manager = vpn_manager
    yield


app = FastAPI(
    lifespan=lifespan,
    root_path="/backend"
    )


@app.post("/clients")
async def create_clients(request: Request):
    try:
        payload = await request.json()
        tg_id = payload["tg_id"]
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        await vpn_manager.add_client(tg_id)
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@app.get("/clients/{tg_id}")
async def get_client(tg_id: int, request: Request):
    try:
        vpn_mamanger = get_vpn_manager(request)

        client = await vpn_mamanger.get_client(tg_id=tg_id)
        return {"tg_id": client}
    except HTTPException as e:
        return e


@app.get("/clients")
async def get_all_clients(request: Request):
    vpn_manager: IVPNManager = request.app.state.vpn_manager
    all_users = await vpn_manager.get_all_users_id()
    return {"clients": all_users}


# =================== Subscriptions ===================


@app.post("/subscriptions")
async def create_subscription(data: SubscriptionRequest, request: Request):

    try:
        sub_id = str(uuid.uuid4())
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        expires_at: datetime = None
        if data.expires_at is not None:
            expires_at = dt.str_iso_dt(str_datetime=data.expires_at)

        sub = await vpn_manager.create_subscription(user_id=data.tg_id, sub_id=sub_id, expires_at=expires_at,
                                                    plan=data.period)
        return sub

    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@app.get("/subscriptions/{tg_id}")
async def get_subscription(tg_id: int, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager

        user = await vpn_manager.get_subscription(tg_id)
        if not user:
            raise HTTPException(status_code=401, detail="Subscription not found")
        else:
            return user
    except HTTPException as e:
        return e


@app.put("/subscriptions")
async def update_subscription(data: SubscriptionRequest, request: Request):

    try:
        logger.debug(f"get data: {data}")
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(data.tg_id)
        expires_at: datetime = None
        if data.expires_at is not None:
            expires_at = dt.str_iso_dt(str_datetime=data.expires_at)
        expiry_date = await vpn_manager.renew_subscription(subscription_id=sub["sub_id"],
                                                           expires_at=expires_at, plan=data.period)
        logger.debug(expiry_date)
        return {"expires_at": expiry_date}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@app.delete("/subscriptions/{tg_id}")
async def delete_subscription(tg_id: int, request: Request):
    vpn_manager = get_vpn_manager(request)
    sub = await vpn_manager.get_subscription(tg_id=tg_id)
    if sub:
        status = await vpn_manager.delete_subscription(tg_id=tg_id)
        if status:
            return {"status": 'ok'}
        else:
            raise HTTPException(status_code=500, detail=f"Removing error")
    else:
        return HTTPException(status_code=500, detail=f"Subscription not found")


# =================== ESSENTIAL ===================


@app.get("/summary")
async def get_summary(request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        summary = await vpn_manager.get_all_clients_subscriptions()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")


if __name__ == "__main__":
    uvicorn.run(
        "app:app",
        host="localhost",
        port=5000,
        reload=True  # Только для разработки
    )
