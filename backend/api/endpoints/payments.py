import logging

from fastapi import Request, HTTPException, APIRouter

from backend.api.BaseModels.Payments import PaymentCreateRequest, PaymentStatusUpdate, PaymentOperationPayload
from backend.services.interfaces import IDBManager

router = APIRouter(prefix="/payments", tags=["Payments"])

logger = logging.getLogger("Payments Router")
logger.setLevel(logging.INFO)


@router.post("")
async def register_payment(data: PaymentCreateRequest, request: Request):
    db: IDBManager = request.app.state.db
    try:
        payment = await db.add_payment(
            tg_id=data.tg_id,
            payment_system=data.payment_system,
            transaction_id=data.transaction_id,
            provider_payment_id=data.provider_payment_id,
            price=data.price,
            operation_type=data.operation_type,
            operation_data=data.operation_data,
        )
        return {"payment_id": payment.id, "status": payment.status}
    except Exception as e:
        logger.error(f"Payment registration error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.post("/{transaction_id}/status")
async def set_payment_status(transaction_id: str, data: PaymentStatusUpdate, request: Request):
    db: IDBManager = request.app.state.db
    try:
        payment, _ = await db.update_payment_status(
            transaction_id=transaction_id,
            status=data.status,
            provider_payment_id=data.provider_payment_id,
            raw_callback=data.raw,
        )

        if payment is None:
            # Платёж не был зарегистрирован при создании — восстанавливаем запись из payload колбэка
            if not data.payload:
                return {"payment_id": None, "status": data.status.lower(), "process": False}
            try:
                payload = PaymentOperationPayload.model_validate_json(data.payload)
            except Exception:
                logger.warning(f"Callback for unknown payment {transaction_id} with invalid payload")
                return {"payment_id": None, "status": data.status.lower(), "process": False}

            payment = await db.add_payment(
                tg_id=payload.tg_id,
                payment_system="platega",
                transaction_id=transaction_id,
                price=payload.sum,
                operation_type=payload.transaction_type,
                operation_data={"plan": payload.plan, "method": payload.method, "callback": data.raw},
                status=data.status,
            )

        # Выдаём услугу только по CONFIRMED и только если она ещё не выдана:
        # повторный CONFIRMED после неудачной выдачи должен повторить выдачу
        process = payment.status == "confirmed" and not (payment.operationData or {}).get("fulfilled")
        return {"payment_id": payment.id, "status": payment.status, "process": process}
    except Exception as e:
        logger.error(f"Payment status update error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.post("/{transaction_id}/fulfilled")
async def mark_payment_fulfilled(transaction_id: str, request: Request):
    db: IDBManager = request.app.state.db
    try:
        found = await db.mark_payment_fulfilled(transaction_id)
        if not found:
            raise HTTPException(status_code=404, detail="Payment not found")
        return {"status": "ok"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Payment fulfilled mark error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")
