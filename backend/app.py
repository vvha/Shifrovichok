import uvicorn
import uuid
import datetime
from fastapi import FastAPI, Request, HTTPException, Depends
from contextlib import asynccontextmanager
from .Config import Config
from backend.services.interfaces import IVPNManager
from backend.services.vpn_management.VPNManager import VPNManager
from backend.BaseModels.Subscriptions import SubscriptionRequest


def get_vpn_manager(request: Request) -> VPNManager:
    return request.app.state.vpn_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # создаем инстанс при старте
    config = Config()
    # credentials = config.SERVERS_CREDENTIALS
    credentials = [{"server_name": "Russia", "domain": "subs.shifrovichok.ru", "port": "23295","route": "I9bOanvZi786EZpne0", "login": "moonique", "password": "M8Ab4hJk03", "inbound_ids": [2]}]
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


@app.get("/clients")
async def get_all_clients(request: Request):
    vpn_manager: IVPNManager = request.app.state.vpn_manager
    all_users = await vpn_manager.get_all_users_id()
    return {"clients": all_users}



@app.get("/subscriptions/{tg_id}")
@app.get("/clients/{tg_id}")
async def get_client(tg_id: int, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager

        user = await vpn_manager.get_subscription(tg_id)
        if not user:
            raise HTTPException(status_code=401, detail="Subscription not found")
        else:
            return user
    except HTTPException as e:
        return e

@app.post("/subscriptions")
async def create_subscription(data: SubscriptionRequest, request: Request):
    try:
        sub_id = str(uuid.uuid4())
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(tg_id=data.tg_id)
        if sub is None:
            sub = await vpn_manager.create_subscription(user_id=data.tg_id, sub_id=sub_id, plan=data.period)
        return sub

    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")

@app.put("/subscriptions")
async def update_subscription(data: SubscriptionRequest, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(data.tg_id)
        expiry_date: datetime = await vpn_manager.renew_subscription(subscription_id=sub["sub_id"], plan=data.period)
        return {"expires_at": expiry_date}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")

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
