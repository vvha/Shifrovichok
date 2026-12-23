import logging

from fastapi import Request, HTTPException, APIRouter, Query

from backend.api.BaseModels.Payments import PaymentCreateRequest, PaymentStatusUpdate, PaymentOperationPayload
from backend.services.interfaces import IDBManager

router = APIRouter(prefix="/payments", tags=["Payments"])

logger = logging.getLogger("Payments Router")
logger.setLevel(logging.INFO)


@router.get("/user/{tg_id}")
async def get_user_payments(
        tg_id: int, request: Request,
        page: int = Query(0, ge=0), per_page: int = Query(6, ge=1, le=20),
):
    db: IDBManager = request.app.state.db
    try:
        payments, page, pages = await db.get_client_payments(tg_id=tg_id, page=page, per_page=per_page)
        return {"items": payments, "page": page, "pages": pages}
    except Exception as e:
        logger.error(f"Payments list error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.get("/user/{tg_id}/{payment_id}")
async def get_user_payment(tg_id: int, payment_id: int, request: Request):
    db: IDBManager = request.app.state.db
    payment = await db.get_client_payment(tg_id=tg_id, payment_id=payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment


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

        # Услуга выдана - начисляем бонус пригласившему. Его ошибка не должна ломать оплату.
        try:
            await request.app.state.referrals.reward_for_payment(transaction_id)
        except Exception as e:
            logger.error(f"Referral reward error (transaction={transaction_id}): {e}")

        return {"status": "ok"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Payment fulfilled mark error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")
