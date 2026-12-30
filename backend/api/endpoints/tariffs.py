import logging
from dataclasses import asdict

from fastapi import Request, HTTPException, APIRouter
from sqlalchemy.exc import IntegrityError

from backend.api.BaseModels.Tariffs import TariffCreateRequest, TariffUpdateRequest
from backend.services.interfaces import IDBManager
from backend.services.ReferralService import discounted_price

router = APIRouter(prefix="/tariffs", tags=["Tariffs"])

logger = logging.getLogger("Tariffs Router")
logger.setLevel(logging.INFO)


@router.get("")
async def list_tariffs(request: Request, tg_id: int | None = None, client_id: int | None = None):
    """
    С tg_id или client_id - цены для этого клиента: при скидке добавляются discountPrice, discountPercent
    и discountSource (referral | promo). Скидки не суммируются: действует большая.
    Скидка считается только здесь, чтобы показанная и списанная суммы совпадали.
    """
    db: IDBManager = request.app.state.db
    try:
        tariffs = await db.get_tariffs()
        if tg_id is None and client_id is None:
            return tariffs
        # Комиссию видит только админ: клиентские цены уходят и в браузер
        tariffs = [{k: v for k, v in asdict(t).items() if k != "commission"} for t in tariffs]
        if client_id is None and tg_id is not None:
            account = await db.get_account(tg_id=tg_id)
            client_id = account.clientId if account else None
        percent, source = 0, {}
        if client_id is not None:
            percent = await request.app.state.referrals.discount_for(client_id)
            source = {"discountSource": "referral"}
            promo = await request.app.state.promos.best_discount(client_id)
            # При равенстве берём скидку за приглашение: промокод останется на потом
            if promo is not None and promo.percent > percent:
                percent = promo.percent
                source = {"discountSource": "promo", "promoCode": promo.code,
                          "promoRedemptionId": promo.redemption_id}
        if not percent:
            return tariffs
        return [{**t, "discountPrice": discounted_price(t["price"], percent), "discountPercent": percent,
                 **source} for t in tariffs]
    except Exception as e:
        logger.error(f"Tariffs list error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.post("")
async def add_tariff(data: TariffCreateRequest, request: Request):
    db: IDBManager = request.app.state.db
    try:
        tariff = await db.add_tariff(plan=data.plan, price=data.price, name=data.name, commission=data.commission)
        if tariff is None:
            raise HTTPException(status_code=409, detail="Tariff with this plan or name already exists")
        return tariff
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Tariff add error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.put("/{tariff_id}")
async def update_tariff(tariff_id: int, data: TariffUpdateRequest, request: Request):
    db: IDBManager = request.app.state.db
    try:
        tariff = await db.update_tariff(
            tariff_id=tariff_id,
            plan=data.plan,
            price=data.price,
            name=data.name,
            commission=data.commission,
        )
        if tariff is None:
            raise HTTPException(status_code=404, detail="Tariff not found")
        return tariff
    except HTTPException:
        raise
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Tariff with this plan or name already exists")
    except Exception as e:
        logger.error(f"Tariff update error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.delete("/{tariff_id}")
async def delete_tariff(tariff_id: int, request: Request):
    """Удаляет тариф из продажи. Уже выставленные счета и действующие подписки это не меняет."""
    deleted = await request.app.state.db.delete_tariff(tariff_id)
    if deleted is None:
        raise HTTPException(status_code=404, detail="Тариф не найден")
    if not deleted:
        raise HTTPException(status_code=409, detail="Это последний тариф: без него клиенты не смогут купить подписку")
    return {"status": "ok"}
