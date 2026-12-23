import logging

from fastapi import Request, HTTPException, APIRouter
from sqlalchemy.exc import IntegrityError

from backend.api.BaseModels.Tariffs import TariffCreateRequest, TariffUpdateRequest
from backend.services.interfaces import IDBManager

router = APIRouter(prefix="/tariffs", tags=["Tariffs"])

logger = logging.getLogger("Tariffs Router")
logger.setLevel(logging.INFO)


@router.get("")
async def list_tariffs(request: Request):
    db: IDBManager = request.app.state.db
    try:
        return await db.get_tariffs()
    except Exception as e:
        logger.error(f"Tariffs list error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.post("")
async def add_tariff(data: TariffCreateRequest, request: Request):
    db: IDBManager = request.app.state.db
    try:
        tariff = await db.add_tariff(plan=data.plan, price=data.price, name=data.name)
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
