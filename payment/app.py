import asyncio
import hmac
import hashlib
import json
import logging
import sys
from logging.handlers import RotatingFileHandler
from typing import Literal, Optional

import httpx
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel, field_validator, ValidationInfo

from backend.services.interfaces import SubscriptionPeriod
from .Config import Config
from payment.payment_clients import IPayment, TributePayment, PlategaPayment
from platega.callback import PlategaCallback
from platega.platega import Platega
from platega.exceptions import PlategaAPIError

from .utils import HTTPClient, convert_size


def verify_signature(payload: bytes, signature: str) -> bool:
    computed = hmac.new(Config.TRIBUTE_KEY.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, signature)


app = FastAPI(root_path="/webhook")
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


class CreatePaymentRequest(BaseModel):
    tg_id: int
    transaction_type: Literal["subscription", "traffic"]
    plan: Optional[Literal["MONTH_1", "MONTH_3", "MONTH_6", "WEEK_2", "WEEKS_3", "DAYS_3", "DAYS_1"]] = None
    totalGB: Optional[int] = None
    sum: float
    method: int = Platega.METHOD_SBP_QR | Platega.METHOD_CARDS_RUB | Platega.METHOD_CRYPTO

    @field_validator('plan')
    @classmethod
    def validate_plan(cls, v: Optional[str], info: ValidationInfo) -> Optional[str]:
        transaction_type = info.data.get('transaction_type')
        if transaction_type == 'subscription' and v is None:
            raise ValueError('plan is required for subscription type')
        return v

    @field_validator('totalGB')
    @classmethod
    def validate_total_gb(cls, v: Optional[int], info: ValidationInfo) -> Optional[int]:
        transaction_type = info.data.get('transaction_type')
        if transaction_type == 'traffic' and v is None:
            raise ValueError('totalGB is required for traffic type')
        return v

@app.post("/create_payment")
async def create_payment(data: CreatePaymentRequest):
    try:
        platega_client = Platega(
            merchant_id=config.PLATEGA_MERCHANT_ID,
            secret=config.PLATEGA_SECRET_KEY,
        )
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: platega_client.create_payment(
                amount=data.sum,
                currency=config.PLATEGA_CURRENCY,
                payment_method=data.method,
                description="VPN подписка",
                return_url=config.PLATEGA_RETURN_URL or None,
                failed_url=config.PLATEGA_FAILED_URL or None,
                payload=json.dumps(data.model_dump()),
            )
        )

        logger.info(
            f"Platega payment created: tg_id={data.tg_id} plan={data.plan} "
            f"transaction={result.get('transactionId')}"
        )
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
                    async with httpx.AsyncClient(timeout=60.0) as client:
                        bot_payload = {
                            "client_id": int(payload["telegram_user_id"]),
                            "expires_at": payload["expires_at"]
                        }
                        await client.post(url=f"{config.BOT_URL}/issued_sub", json=bot_payload, headers={"X-Secret-Token": config.BOT_X_SECRET_KEY})
                return {"status": response}
            case "renewed_subscription":
                response = await tribute.pend_update_sub(
                    tg_id=payload["telegram_user_id"],
                    plan=plan,
                )
                if response:
                    async with httpx.AsyncClient(timeout=60.0) as client:
                        bot_payload = {
                            "client_id": payload["telegram_user_id"],
                            "expires_at": payload["expires_at"]
                        }
                        print(bot_payload)
                        await client.post(url=f"{config.BOT_URL}/renew", json=bot_payload)

                return {"status": response}
            case "cancelled_subscription":
                response = await tribute.pend_cancel(tg_id=payload["telegram_user_id"])
                return {"status": response}

    except Exception as e:
        bot_client = HTTPClient(config.BOT_URL, config.BOT_X_SECRET_KEY)
        async with bot_client as client:
            bot_payload = {"message": f"Platega webhook processing error: {e} on tg_id={tg_id}"}
            await client.post(url=f"{config.BOT_URL}/admin_notify", json=bot_payload)
        return HTTPException(status_code=500, detail=f"Tribute webhook processing error")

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
    
    
    payload = callback.get_custom_payload()
    if payload is None:
        logger.warning(f"Platega callback has no payload, status={callback.get_status()}")
        return {"status": "ok"}

    bot_client = HTTPClient(base_url=config.BOT_URL, secret_token=config.BOT_X_SECRET_KEY)
    tg_id = 0

    try:
        data = json.loads(payload)
        tg_id = data["tg_id"]
        transaction_type = data["transaction_type"]
        platega: IPayment = PlategaPayment(url=config.BACKEND_URL, secret_token=config.BACKEND_X_SECRET_KEY)

        if callback.is_success():
            logger.info(f"Platega CONFIRMED for tg_id={tg_id} plan={data.get('plan', '')} type={data['transaction_type']}")
            match transaction_type:
                case "subscription":
                    response = await platega.pend_new_sub(tg_id=tg_id, plan=data['plan'])
                    if response:
                        async with bot_client as client:
                            bot_payload = {
                                "client_id": tg_id,
                                "expires_at": response.get("expiryTime")
                            }
                            await client.post(url=f"{config.BOT_URL}/renew", json=bot_payload)
                case "traffic":

                    response = await platega.pend_adding_traffic(tg_id=tg_id, totalGB=int(data['totalGB']))
                    if response:
                        async with bot_client as client:
                            bot_payload = {
                                "client_id": tg_id,
                                "totalGB": convert_size(response.get("new_limit")),
                            }
                            await client.post(url=f"{config.BOT_URL}/increase_notify", json=bot_payload)
        elif callback.is_canceled() or callback.is_chargeback():
            logger.info(f"Platega CANCELED/CHARGEBACKED for tg_id={tg_id}")
            response = await platega.pend_cancel(tg_id=tg_id)
        else:
            logger.warning(f"Platega unhandled status: {callback.get_status()} for tg_id={tg_id}")
            async with bot_client as client:
                bot_payload = {
                    "client_id": tg_id,
                    "totalGB": int(data['plan']),
                }
                await client.post(url=f"{config.BOT_URL}/increase_notify/error", json=bot_payload)
            return HTTPException(status_code=404, detail="Unhandled")

        logger.info(f"Platega {callback.get_status()} tg_id={tg_id} result={response}")
        return {"status": "ok"}

    except Exception as e:
        logger.error(f"Platega webhook processing error: {e}")
        async with bot_client as client:
            bot_payload = {"message": f"Platega webhook processing error: {e} on tg_id={tg_id}"}
            await client.post(url=f"{config.BOT_URL}/admin_notify", json=bot_payload)
        return HTTPException(status_code=500, detail=f"Platega webhook processing error")

