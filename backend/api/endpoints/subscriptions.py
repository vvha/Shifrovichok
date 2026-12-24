from fastapi import Request, HTTPException, APIRouter, Depends
from fastapi.security import APIKeyHeader

import uuid
from datetime import datetime
import logging

from backend.Config import Config
from backend.api.BaseModels import SubscriptionRequest, SubscriptionTraffic
from backend.api.BaseModels.Subscriptions import DeviceRevokeRequest
from backend.services.SubscriptionService import SubscriptionService
from backend.services.interfaces import SubscriptionDto, DevicesListDto
import backend.utils.dt as dt
from backend.api.dependencies import logger
from backend.api.resolve import account_by_tg, account_by_id
from backend.api.reissue import reissue

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


# =================== Subscriptions ===================


@router.post("")
async def create_subscription(data: SubscriptionRequest, request: Request):

    try:
        sub_service: SubscriptionService = request.app.state.sub_service

        if data.client_id is not None:
            account = await account_by_id(request, data.client_id)
        elif data.tg_id is not None:
            account = await account_by_tg(request, data.tg_id, create=True)
        else:
            raise ValueError("tg_id or client_id is required")
        logger.info(f"Client:: {account.clientId}")

        subscription: SubscriptionDto = await sub_service.create_or_renew(
            client_id=account.clientId, expires_at=data.expires_at, period=data.period, auto_renew=data.auto_renew
        )
        if subscription is None:
            logger.error(f"Ошибка создания/обновления подписки у клиента: {account.clientId}")
        logger.info(f"Подписка пользователя: {subscription.tgId} - {subscription.uuid} создана/обновлена")
        if request.app.state.blacklist.blocked(account.tgId):
            request.app.state.blacklist.notify(account.tgId, "получил или продлил подписку")
        return await sub_service.with_url(subscription)

    except Exception as e:
        # sub_service: SubscriptionService = request.app.state.sub_service
        # logger.info(f"добавляем время относительно плана....")
        # sub = await sub_service.get_subscription(tg_id=data.tg_id)
        # await sub_service.renew_subscription(subscription_id=sub["sub_id"])
        # sub = await sub_service.get_subscription(tg_id=data.tg_id)
        # return sub
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.get("/{tg_id}")
async def get_subscription(tg_id: int, request: Request):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service

        user = await sub_service.get(tg_id=tg_id)
        if not user:
            raise HTTPException(status_code=404, detail="Subscription not found")
        else:
            return await sub_service.with_url(user)
    except HTTPException as e:
        raise e


@router.put("")
async def update_subscription(data: SubscriptionRequest, request: Request):

    try:
        logger.debug(f"get data: {data}")
        sub_service: SubscriptionService = request.app.state.sub_service
        sub: SubscriptionDto = await sub_service.get(tg_id=data.tg_id)
        if sub is None:
            raise HTTPException(status_code=404, detail="Subscription not found")
        subscription: SubscriptionDto = await sub_service.extend(
            existing=sub, expires_at=data.expires_at,
            period=data.period, auto_renew=data.auto_renew
        )
        if subscription:
            logger.info(f"Подписка пользователя: {data.tg_id} - {sub.subId} обновлена")

            return await sub_service.with_url(subscription)
        else:
            raise Exception("Ошибка обновления подписки")
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.post("/{tg_id}/reissue")
async def reissue_link(tg_id: int, request: Request, admin: bool = False):
    """admin=true присылает бот из админ-панели: без лимита и для отключённых тоже."""
    return await reissue(request, await account_by_tg(request, tg_id), by_admin=admin)


@router.put('/{tg_id}/disable')
async def disable_subscription(tg_id: int, request: Request):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service
        account = await account_by_tg(request, tg_id)
        if await sub_service.disable(account.clientId):
            return {"status": "disabled"}
        raise Exception(f"Ошибка блокировки подписки клиента {tg_id}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.put('/{tg_id}/enable')
async def enable_subscription(tg_id: int, request: Request):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service
        account = await account_by_tg(request, tg_id)
        if await sub_service.enable(account.clientId):
            return {"status": "enabled"}
        raise Exception(f"Ошибка активации подписки клиента {tg_id}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.delete("/{tg_id}")
async def delete_subscription(tg_id: int, request: Request):
    sub_service: SubscriptionService = request.app.state.sub_service
    account = await account_by_tg(request, tg_id)
    status = await sub_service.delete(account.clientId)
    if status:
        return {"status": 'ok'}
    else:
        return HTTPException(status_code=500, detail=f"Subscription not found")

@router.post("/{tg_id}/resetTraffic")
async def reset_traffic(tg_id: int, request: Request):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service
        account = await account_by_tg(request, tg_id)
        await sub_service.reset_traffic(account.clientId)
        return {"status": "ok"}
    except Exception:
        return HTTPException(status_code=500, detail=f"Internal server error")

@router.get("/devices/{tg_id}", response_model=DevicesListDto)
async def get_devices(tg_id:int, request: Request):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service
        account = await account_by_tg(request, tg_id)
        devices: DevicesListDto = await sub_service.get_devices(username=account.panelUsername)
        return devices
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")

@router.delete("/devices/revoke", response_model=DevicesListDto)
async def revoke_devices(data: DeviceRevokeRequest, request: Request):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service
        account = await account_by_tg(request, data.tg_id)
        devices: DevicesListDto = await sub_service.revoke_device(username=account.panelUsername, hwid=data.hwid)
        return devices
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error device revoke: {str(e)}")





# # =================== TIMEDEPENDENCE ROUTES =======================
#
#
# @app.put("/{tg_id}")
# async def toggle_subscription(expiry: Expired, request: Request):
#     sub_service = get_sub_service(request)
#     sub = await sub_service.get_subscription(tg_id=expiry.tg_id)
#     if expiry.is_expired:
#         status = await sub_service.disable_subscription(sub)



