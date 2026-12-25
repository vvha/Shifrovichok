"""Промокоды. Только для наших сервисов: админские действия бот разрешает по ADMIN_IDS."""
import math
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.api.endpoints.accounts import verify_internal
from backend.api.resolve import account_by_id, account_by_tg
from backend.services.PromoService import PromoService, PromoError

router = APIRouter(prefix="/promo", tags=["Promo"], dependencies=[Depends(verify_internal)])


class PromoCreate(BaseModel):
    kind: Literal["reset_traffic", "extend_days", "discount"]
    value: int = 0
    max_uses: Optional[int] = None
    expires_at: Optional[datetime] = None
    code: Optional[str] = Field(default=None, max_length=64)
    created_by: Optional[int] = None


class PromoRedeem(BaseModel):
    code: str = Field(max_length=64)
    tg_id: Optional[int] = None
    client_id: Optional[int] = None


class PromoActive(BaseModel):
    active: bool


def service(request: Request) -> PromoService:
    return request.app.state.promos


@router.post("/redeem")
async def redeem(data: PromoRedeem, request: Request):
    if data.client_id is not None:
        account = await account_by_id(request, data.client_id)
    elif data.tg_id is not None:
        account = await account_by_tg(request, data.tg_id, create=True)
    else:
        raise HTTPException(status_code=422, detail="tg_id or client_id is required")

    # Без Telegram один человек завёл бы много аккаунтов по неподтверждённым почтам
    if account.tgId is None:
        raise HTTPException(status_code=409, detail="Чтобы использовать промокод, прикрепите Telegram к аккаунту.")
    blacklist = request.app.state.blacklist
    if blacklist.blocked(account.tgId):
        blacklist.notify(account.tgId, "пытался ввести промокод")
        raise HTTPException(status_code=403, detail="Доступ к сервису ограничен")

    limiter = request.app.state.promo_limiter
    wait = limiter.take(account.clientId)
    if wait:
        raise HTTPException(status_code=429, detail=(
            f"Слишком много неудачных попыток. Попробуйте через {math.ceil(wait / 60)} мин."))
    try:
        result = await service(request).redeem(account.clientId, data.code)
    except PromoError as e:
        if not e.guess:
            limiter.refund(account.clientId)
        raise HTTPException(status_code=e.status, detail=str(e))
    except Exception:
        limiter.refund(account.clientId)
        raise
    limiter.refund(account.clientId)
    return result


@router.post("")
async def create(data: PromoCreate, request: Request):
    try:
        return await service(request).create(**data.model_dump())
    except PromoError as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@router.get("")
async def list_promos(request: Request, page: int = Query(0, ge=0), per_page: int = Query(8, ge=1, le=20)):
    items, page, pages = await service(request).list_codes(page, per_page)
    return {"items": items, "page": page, "pages": pages}


@router.get("/{promo_id}")
async def details(promo_id: int, request: Request):
    promo = await service(request).details(promo_id)
    if promo is None:
        raise HTTPException(status_code=404, detail="Промокод не найден")
    return promo


@router.post("/{promo_id}/active")
async def set_active(promo_id: int, data: PromoActive, request: Request):
    promo = await service(request).set_active(promo_id, data.active)
    if promo is None:
        raise HTTPException(status_code=404, detail="Промокод не найден")
    return promo
