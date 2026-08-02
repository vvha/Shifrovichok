from fastapi import Request, HTTPException, APIRouter, Depends
from fastapi.security import APIKeyHeader

import uuid
import datetime
import logging

from backend.Config import Config
from backend.api.BaseModels import SubscriptionRequest
from backend.services.interfaces import IVPNManager, Subscription, SubscriptionPeriod
import backend.utils.dt as dt


def get_vpn_manager(request: Request) -> IVPNManager:
    return request.app.state.vpn_manager

logger = logging.getLogger("Backend Router")
logger.setLevel(logging.DEBUG)

config = Config()
api_key = APIKeyHeader(name="X-Secret-Token")


def verify_secret(token: str = Depends(api_key)):
    print(token, config.X_SECRET_KEY)
    if token != config.X_SECRET_KEY:
        raise HTTPException(status_code=401)

router = APIRouter(
    prefix="/backend",
    dependencies=[Depends(verify_secret)]
    )

public_router = APIRouter(
    prefix="/public_backend"
    )

@router.post("/api/userlang/{user_id}")
async def create_clients(request: Request):
    try:
        payload = await request.json()
        tg_id = payload["tg_id"]
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        lang = await vpn_manager.get_lang(tg_id)
        return {"lang": lang}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")

@router.post("/clients")
async def create_clients(request: Request):
    try:
        payload = await request.json()
        tg_id = payload["tg_id"]
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        client_id, is_created = await vpn_manager.add_client(tg_id)

        return {"status": "ok", "is_created": is_created}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@router.get("/clients/{tg_id}")
async def get_client(tg_id: int, request: Request):
    try:
        vpn_mamanger = get_vpn_manager(request)

        client = await vpn_mamanger.get_client(tg_id=tg_id)
        return {"tg_id": client}
    except HTTPException as e:
        return e


@router.get("/clients")
async def get_all_clients(request: Request):
    vpn_manager: IVPNManager = request.app.state.vpn_manager
    all_users = await vpn_manager.get_all_users_id()
    return {"clients": all_users}


# =================== Subscriptions ===================


@router.post("/subscriptions")
async def create_subscription(data: SubscriptionRequest, request: Request):

    try:
        sub_id = str(uuid.uuid4())
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        expires_at: datetime = None
        subscription: Subscription = None
        if data.expires_at is not None:
            expires_at = dt.str_iso_dt(str_datetime=data.expires_at)
        sub = await vpn_manager.get_subscription(tg_id=data.tg_id)
        logger.info(f"sub:: {sub}")
        if sub:
            status = await vpn_manager.renew_subscription(subscription_id=sub.subId, expires_at=expires_at,
                                                                plan=data.period, auto_renew=data.auto_renew)
            if status:
                subscription = await vpn_manager.get_subscription(tg_id=data.tg_id)
        else:
            subscription = await vpn_manager.create_subscription(user_id=data.tg_id, sub_id=sub_id,
                                                                 expires_at=expires_at, plan=data.period,
                                                                 auto_renew=data.auto_renew)
        if subscription is None:
            logger.error(f"Ошибка создания/обновления подписки у пользователя: {data.tg_id}")

        logger.info(f"Подписка пользователя: {subscription.tgId} - {subscription.subId} создана/обновлена")
        return subscription

    except Exception as e:
        # vpn_manager: IVPNManager = request.app.state.vpn_manager
        # logger.info(f"добавляем время относительно плана....")
        # sub = await vpn_manager.get_subscription(tg_id=data.tg_id)
        # await vpn_manager.renew_subscription(subscription_id=sub["sub_id"])
        # sub = await vpn_manager.get_subscription(tg_id=data.tg_id)
        # return sub
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@router.get("/subscriptions/{tg_id}")
async def get_subscription(tg_id: int, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager

        user = await vpn_manager.get_subscription(tg_id=tg_id)
        if not user:
            raise HTTPException(status_code=401, detail="Subscription not found")
        else:
            return user
    except HTTPException as e:
        return e


@router.put("/subscriptions")
async def update_subscription(data: SubscriptionRequest, request: Request):

    try:
        logger.debug(f"get data: {data}")
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(data.tg_id)
        expires_at: datetime = None
        if data.expires_at is not None:
            expires_at = dt.str_iso_dt(str_datetime=data.expires_at)
            logger.info(expires_at)
        status = await vpn_manager.renew_subscription(
            subscription_id=sub.subId,
            expires_at=expires_at, plan=data.period,
            auto_renew=data.auto_renew
        )
        if status:
            subscription = await vpn_manager.get_subscription(tg_id=data.tg_id)
            logger.info(f"Подписка пользователя: {data.tg_id} - {sub.subId} обновлена")

            return subscription
        else:
            raise Exception("Ошибка обновления подписки")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@router.put('/subscriptions/{tg_id}/disable')
async def disable_subscription(tg_id: int, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(tg_id)
        if await vpn_manager.disable_subscription(sub.subId):
            return {"status": "disabled"}
        raise Exception(f"Ошибка блокировки подписки клиента {tg_id} - {sub.subId}")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@router.put('/subscriptions/{tg_id}/enable')
async def enable_subscription(tg_id: int, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(tg_id)
        if await vpn_manager.enable_subscription(sub.subId):
            return {"status": "enabled"}
        raise Exception(f"Ошибка активации подписки клиента {tg_id} - {sub.subId}")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@router.delete("/subscriptions/{tg_id}")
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

# # =================== TIMEDEPENDENCE ROUTES =======================
#
#
# @app.put("/subscriptions/{tg_id}")
# async def toggle_subscription(expiry: Expired, request: Request):
#     vpn_manager = get_vpn_manager(request)
#     sub = await vpn_manager.get_subscription(tg_id=expiry.tg_id)
#     if expiry.is_expired:
#         status = await vpn_manager.disable_subscription(sub)


# =================== ESSENTIAL ===================


@router.get("/summary")
async def get_summary(request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        summary = await vpn_manager.get_all_clients_subscriptions()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")

@public_router.get("/subscriptions/{sub_id}/converter_data")

async def get_converter_data(sub_id:str, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(sub_id=sub_id)
        return {
            "subscription-userinfo": f"expire={int(sub.expiryTime.timestamp())}",
            "is_active": sub.enable
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")
