from fastapi import Request, HTTPException, APIRouter, Depends
from fastapi.security import APIKeyHeader

import uuid
from datetime import datetime
import logging

from backend.Config import Config
from backend.api.BaseModels import SubscriptionRequest, SubscriptionTraffic
from backend.services.interfaces import IVPNManager, Subscription, SubscriptionPeriod
import backend.utils.dt as dt
from backend.api.dependencies import get_vpn_manager, logger

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


# =================== Subscriptions ===================


@router.post(
    "",
    response_model=Subscription
    )
async def create_subscription(data: SubscriptionRequest, request: Request):

    try:
        sub_id = str(uuid.uuid4())
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        expires_at: datetime | None = None
        subscription: Subscription | None = None
        if data.expires_at is not None:
            expires_at = dt.str_iso_dt(str_datetime=str(data.expires_at))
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
        logger.error(f"Ошибка создания/обновления подписки у пользователя: {str(e)}")
        # vpn_manager: IVPNManager = request.app.state.vpn_manager
        # logger.info(f"добавляем время относительно плана....")
        # sub = await vpn_manager.get_subscription(tg_id=data.tg_id)
        # await vpn_manager.renew_subscription(subscription_id=sub["sub_id"])
        # sub = await vpn_manager.get_subscription(tg_id=data.tg_id)
        # return sub
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@router.get(
    "/{tg_id}",
    response_model=Subscription
)
async def get_subscription(tg_id: int, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager

        sub = await vpn_manager.get_subscription(tg_id=tg_id)
        if not sub:
            raise HTTPException(status_code=404, detail="Subscription not found")
        else:
            return sub
    except HTTPException as e:
        raise e


@router.put(
"",
    response_model=Subscription
)
async def update_subscription(data: SubscriptionRequest, request: Request):

    try:
        logger.debug(f"get data: {data}")
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(data.tg_id)
        expires_at: datetime | None = None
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


@router.put('/{tg_id}/disable')
async def disable_subscription(tg_id: int, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(tg_id)
        if await vpn_manager.disable_subscription(sub.subId):
            return {"status": "disabled"}
        raise Exception(f"Ошибка блокировки подписки клиента {tg_id} - {sub.subId}")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@router.put('/{tg_id}/enable')
async def enable_subscription(tg_id: int, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(tg_id)
        if await vpn_manager.enable_subscription(sub.subId):
            return {"status": "enabled"}
        raise Exception(f"Ошибка активации подписки клиента {tg_id} - {sub.subId}")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@router.delete("/{tg_id}")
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

@router.patch("/traffic", tags=["Traffic"], name="Increase Traffic")
async def increase_traffic(data: SubscriptionTraffic, request: Request):
    try:
        vpn_manager = get_vpn_manager(request)
        new_traffic_limit = await vpn_manager.increase_trafficLimit(tg_id=data.tg_id, extended_GB=data.trafficAmount)
        if new_traffic_limit:
            return {"status": 'ok',
                    "new_limit": new_traffic_limit}
        raise HTTPException(status_code=500, detail=f"Error Increasing Traffic {new_traffic_limit}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")

@router.put("/traffic", tags=["Traffic"], name="Set Traffic")
async def update_traffic(data: SubscriptionTraffic, request: Request):
    try:
        vpn_manager = get_vpn_manager(request)
        response = await vpn_manager.set_trafficLimit(tg_id=data.tg_id, totalGB=data.trafficAmount)
        if response:
            return {"status": 'ok'}
        raise HTTPException(status_code=500, detail=f"Error Updating Traffic {response}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")



# # =================== TIMEDEPENDENCE ROUTES =======================
#
#
# @app.put("/{tg_id}")
# async def toggle_subscription(expiry: Expired, request: Request):
#     vpn_manager = get_vpn_manager(request)
#     sub = await vpn_manager.get_subscription(tg_id=expiry.tg_id)
#     if expiry.is_expired:
#         status = await vpn_manager.disable_subscription(sub)



