import asyncio
import hmac
import hashlib
import json
import logging
import sys
from logging.handlers import RotatingFileHandler

import httpx
from fastapi import FastAPI, Request, HTTPException

from .Config import Config
from payment.payment_clients import IPayment, TributePayment, PlategaPayment
from platega.callback import PlategaCallback
from platega.platega import Platega
from platega.exceptions import PlategaAPIError
from .models import PlategaPaymentPayload

from .utils import HTTPClient, convert_size
from .utils.Models import CreatePaymentRequest


def verify_signature(payload: bytes, signature: str) -> bool:
    computed = hmac.new(Config.TRIBUTE_KEY.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, signature)


app = FastAPI(root_path="/payment/webhook")
config = Config()

logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
logger = logging.getLogger("Payment Router")
logger.setLevel(logging.INFO)


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    logger = logging.getLogger()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    # 📌 Логи в консоль (Docker их подхватит)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    # 📌 Логи в файл
    file_handler = RotatingFileHandler(
        "logs/app.log",
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3
    )
    file_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)


@app.post("/create_payment")
async def create_payment(data: CreatePaymentRequest):
    try:
        platega_client = Platega(
            merchant_id=config.PLATEGA_MERCHANT_ID,
            secret=config.PLATEGA_SECRET_KEY,
        )
        loop = asyncio.get_event_loop()
        metadata = {
            "user_email": f"{data.tg_id}@telegram.org"
        }
        result = await loop.run_in_executor(
            executor=None,
            func=lambda: platega_client.create_payment(
                amount=data.sum,
                currency=config.PLATEGA_CURRENCY,
                payment_method=data.method,
                description="VPN подписка",
                return_url=config.PLATEGA_RETURN_URL or None,
                failed_url=config.PLATEGA_FAILED_URL or None,
                payload=json.dumps(data.model_dump()),
                metadata=metadata,
            )
        )

        logger.info(
            f"Platega payment created: tg_id={data.tg_id} plan={data.plan} "
            f"transaction={result.get('transactionId')}"
        )

        try:
            backend_client = PlategaPayment(url=config.BACKEND_URL, secret_token=config.BACKEND_X_SECRET_KEY)
            await backend_client.register_payment(
                tg_id=data.tg_id,
                transaction_id=result["transactionId"],
                price=data.sum,
                operation_type=data.transaction_type,
                operation_data={"plan": data.plan, "method": data.method},
            )
        except Exception as e:
            # Не блокируем выдачу ссылки: при колбэке запись восстановится из payload
            logger.error(f"Payment registration error (transaction={result.get('transactionId')}): {e}")

        return {
            "payment_url": result["redirect"],
            "transaction_id": result["transactionId"],
        }

    except PlategaAPIError as e:
        logger.error(f"Platega API error: {e} (http_code={e.http_code})")
        raise HTTPException(status_code=502, detail=f"Payment provider error: {e}")
    except Exception as e:
        logger.error(f"create_payment error: {e}")
        raise HTTPException(status_code=500, detail="Some Error")

@app.post(config.TRIBUTE_WEBHOOK_PATH)
async def tribute_webhook(request: Request):

    tg_id = 0

    bot_client = HTTPClient(base_url=config.BOT_URL, secret_token=config.BOT_X_SECRET_KEY)

    try:
        payload = await request.body()
        tribute: IPayment = TributePayment(url=config.BACKEND_URL, secret_token=config.BACKEND_X_SECRET_KEY)

        logger.info(f"{type(config.REQUIRE_AUTH)} - {config.REQUIRE_AUTH}")

        if config.REQUIRE_AUTH:
            signature = request.headers.get("trbt-signature", "")
            if not verify_signature(payload, signature):
                logger.error("Verify failed")
                raise HTTPException(status_code=401, detail="Invalid signature")

        data = await request.json()

        if "test_event" in data:
            return {"test_event": "ok"}

        payload = data["payload"]
        plan: str = ""
        match payload["period"]:
            case "monthly":
                plan = "MONTH_1"
            case "quarterly":
                plan = "MONTH_3"
            case "semiannual":
                plan = "MONTH_6"

        tg_id = int(payload.get("telegram_user_id", 0))
        match payload["type"]:
            case "trial":
                response = await tribute.pend_trial(
                    tg_id=payload["telegram_user_id"],
                    plan=plan
                )
                return {"status": response}

        match data["name"]:
            case "new_subscription":
                response = await tribute.pend_new_sub(
                    tg_id=payload["telegram_user_id"],
                    plan=plan,
                )
                if response:
                    async with bot_client as client:
                        bot_payload = {
                            "tgId": payload["telegram_user_id"],
                            "expireAt": payload["expires_at"]
                        }
                        await client.post(url=f"{config.BOT_URL}/issued_sub", json=bot_payload)
                return {"status": response}
            case "renewed_subscription":
                response = await tribute.pend_update_sub(
                    tg_id=payload["telegram_user_id"],
                    plan=plan,
                )
                if response:
                    async with bot_client as client:
                        bot_payload = {
                            "tgId": payload["telegram_user_id"],
                            "expireAt": payload["expires_at"]
                        }
                        await client.post(url=f"{config.BOT_URL}/renew", json=bot_payload)

                return {"status": response}
            case "cancelled_subscription":
                response = await tribute.pend_cancel(tg_id=payload["telegram_user_id"])
                return {"status": response}

    except HTTPException:
        raise
    except Exception as e:
        bot_client = HTTPClient(config.BOT_URL, config.BOT_X_SECRET_KEY)
        async with bot_client as client:
            bot_payload = {"message": f"Platega webhook processing error: {e} on tg_id={tg_id}"}
            await client.post(url=f"{config.BOT_URL}/admin_notify", json=bot_payload)
        raise HTTPException(status_code=500, detail=f"Tribute webhook processing error")


@app.post(config.PLATEGA_WEBHOOK_PATH)
async def platega_webhook(request: Request):
    body = await request.body()
    body_str = body.decode("utf-8")
    
    # create callback for platega
    callback = PlategaCallback(
        merchant_id=config.PLATEGA_MERCHANT_ID,
        secret=config.PLATEGA_SECRET_KEY,
    )
    # VALIDATING Platega config
    if not callback.validate_raw(headers=dict(request.headers), body=body_str):
        logger.error(f"Platega validation failed: {callback.get_validation_error()}")
        raise HTTPException(status_code=401, detail="Invalid callback")

    transaction_id = callback.get_transaction_id()
    custom_payload = callback.get_custom_payload()

    payload: PlategaPaymentPayload | None = None
    if custom_payload:
        try:
            payload = PlategaPaymentPayload.model_validate_json(custom_payload)
        except Exception as e:
            logger.warning(f"Platega callback payload parse error: {e}")

    bot_client = HTTPClient(base_url=config.BOT_URL, secret_token=config.BOT_X_SECRET_KEY)
    tg_id = payload.tg_id if payload else None

    try:
        platega: IPayment = PlategaPayment(url=config.BACKEND_URL, secret_token=config.BACKEND_X_SECRET_KEY)

        report = await platega.report_payment_status(
            transaction_id=transaction_id,
            status=callback.get_status(),
            payload=custom_payload,
            raw=callback.get_payload(),
        )
        if not report:
            # Backend недоступен: товар не выдаём, Platega повторит колбэк
            raise HTTPException(status_code=503, detail="Payment storage unavailable")

        if report.get("payment_id") is None:
            logger.warning(f"Platega callback for unknown payment {transaction_id}, status={callback.get_status()}")
            async with bot_client as client:
                bot_payload = {"message": f"Platega: колбэк по неизвестному платежу {transaction_id} (status={callback.get_status()})"}
                await client.post(url=f"{config.BOT_URL}/admin_notify", json=bot_payload)
            return {"status": "ok"}

        if callback.is_success():
            if not report.get("process"):
                logger.info(f"Platega duplicate CONFIRMED skipped: {transaction_id}")
                return {"status": "ok"}
            if payload is None:
                raise Exception(f"CONFIRMED callback without valid payload: {transaction_id}")

            logger.info(f"Platega CONFIRMED for tg_id={payload.tg_id} plan={payload.plan} type={payload.transaction_type}")
            match payload.transaction_type:
                case "subscription":
                    response = await platega.pend_new_sub(tg_id=payload.tg_id, plan=payload.plan)
                    if not response:
                        raise Exception(f"Subscription issuance failed for transaction={transaction_id}")
                    async with bot_client as client:
                        bot_payload = {
                            "tgId": payload.tg_id,
                            "expireAt": response.get("expireAt")
                        }
                        await client.post(url=f"{config.BOT_URL}/renew", json=bot_payload)
                case "reset-traffic":
                    response = await platega.pend_reset_traffic(tg_id=payload.tg_id)
                    if not response:
                        raise Exception(f"Traffic reset failed for transaction={transaction_id}")
                    async with bot_client as client:
                        bot_payload = {
                            "tgId": payload.tg_id,
                        }
                        await client.post(url=f"{config.BOT_URL}/traffic_reset", json=bot_payload)
                case _:
                    raise Exception(f"Unknown transaction_type={payload.transaction_type} for transaction={transaction_id}")

            await platega.mark_payment_fulfilled(transaction_id)
        elif callback.is_canceled() or callback.is_chargeback():
            logger.info(f"Platega {callback.get_status()} for tg_id={tg_id} transaction={transaction_id}")
            if callback.is_chargeback():
                async with bot_client as client:
                    bot_payload = {"message": f"Platega: чарджбек по платежу {transaction_id} (tg_id={tg_id})"}
                    await client.post(url=f"{config.BOT_URL}/admin_notify", json=bot_payload)
            await platega.pend_cancel(tg_id=tg_id)
        elif callback.get_status() in ("PARTIALLY_REFUNDED", "DISPUTED"):
            logger.info(f"Platega {callback.get_status()} for transaction={transaction_id}")
            async with bot_client as client:
                bot_payload = {"message": f"Platega: статус {callback.get_status()} по платежу {transaction_id} (tg_id={tg_id})"}
                await client.post(url=f"{config.BOT_URL}/admin_notify", json=bot_payload)
        else:
            logger.warning(f"Platega unhandled status: {callback.get_status()} for tg_id={tg_id}")
            async with bot_client as client:
                bot_payload = {
                    "client_id": tg_id,
                }
                await client.post(url=f"{config.BOT_URL}/increase_notify/error", json=bot_payload)
            raise HTTPException(status_code=404, detail="Unhandled")

        logger.info(f"Platega {callback.get_status()} tg_id={tg_id} transaction={transaction_id} processed")
        return {"status": "ok"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Platega webhook processing error: {e}")
        async with bot_client as client:
            bot_payload = {"message": f"Platega webhook processing error: {e} on tg_id={tg_id}"}
            await client.post(url=f"{config.BOT_URL}/admin_notify", json=bot_payload)
        raise HTTPException(status_code=500, detail=f"Platega webhook processing error")

