import asyncio
import hmac
import hashlib
import logging
import sys
from logging.handlers import RotatingFileHandler

import httpx
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel

from .Config import Config
from payment.payment_clients import IPayment, TributePayment, PlategaPayment
from platega.callback import PlategaCallback
from platega.platega import Platega
from platega.exceptions import PlategaAPIError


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
    transaction_id: int
    tg_id: int
    type: str
    period: str
    sum: float
    method: int = Platega.METHOD_SBP_QR | Platega.METHOD_CARDS_RUB | Platega.METHOD_CRYPTO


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
                payload=f"{data.tg_id}:{data.period}",
            ),
        )

        logger.info(
            f"Platega payment created: tg_id={data.tg_id} period={data.period} "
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

        match payload["type"]:
            case "trial":
                response = await tribute.pend_trial(
                    tg_id=payload["telegram_user_id"],
                    expires_at=payload["expires_at"],
                )
                return {"status": response}

        match data["name"]:
            case "new_subscription":
                response = await tribute.pend_new_sub(
                    tg_id=payload["telegram_user_id"],
                    expires_at=payload["expires_at"],
                )
                if response:
                    async with httpx.AsyncClient(timeout=60.0) as client:
                        bot_payload = {
                            "client_id": int(payload["telegram_user_id"]),
                            "expires_at": payload["expires_at"]
                        }
                        await client.post(url=f"{config.BOT_URL}/issued_sub", json=bot_payload)
                return {"status": response}
            case "renewed_subscription":
                response = await tribute.pend_update_sub(
                    tg_id=payload["telegram_user_id"],
                    expires_at=payload["expires_at"],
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


        # await Logic.send_message_to_user(bot, 706580215, data)
    except:
        raise HTTPException(status_code=500, detail="Some Error")
        # logging.error("Ошибка в FastApi")

@app.post(config.PLATEGA_WEBHOOK_PATH)
async def platega_webhook(request: Request):
    body = await request.body()
    body_str = body.decode("utf-8")

    callback = PlategaCallback(
        merchant_id=config.PLATEGA_MERCHANT_ID,
        secret=config.PLATEGA_SECRET_KEY,
    )
    if not callback.validate_raw(headers=dict(request.headers), body=body_str):
        logger.error(f"Platega validation failed: {callback.get_validation_error()}")
        raise HTTPException(status_code=401, detail="Invalid callback")

    tg_id_raw = callback.get_custom_payload()
    if tg_id_raw is None:
        logger.warning(f"Platega callback has no payload, status={callback.get_status()}")
        return {"status": "ok"}

    try:
        parts = tg_id_raw.split(":", 1)
        tg_id = int(parts[0])
        plan = parts[1] if len(parts) > 1 else None
        platega: IPayment = PlategaPayment(url=config.BACKEND_URL, secret_token=config.BACKEND_X_SECRET_KEY)

        if callback.is_success():
            logger.info(f"Platega CONFIRMED for tg_id={tg_id} plan={plan}")
            response = await platega.pend_new_sub(tg_id=tg_id, plan=plan)
            if response:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    bot_payload = {
                        "client_id": tg_id,
                        "expires_at": response.get("expiryTime")
                    }
                    await client.post(url=f"{config.BOT_URL}/renew", json=bot_payload)
        elif callback.is_canceled() or callback.is_chargeback():
            logger.info(f"Platega CANCELED/CHARGEBACKED for tg_id={tg_id}")
            response = await platega.pend_cancel(tg_id=tg_id)
        else:
            logger.warning(f"Platega unhandled status: {callback.get_status()} for tg_id={tg_id}")
            return HTTPException(status_code=404, detail="Unhandled")

        logger.info(f"Platega {callback.get_status()} tg_id={tg_id} result={response}")
        return {"status": "ok"}

    except Exception as e:
        logger.error(f"Platega webhook processing error: {e}")
        return HTTPException(status_code=500, detail=f"Platega webhook processing error: {e}")


#
# if __name__ == "__main__":
#     uvicorn.run(
#         "app:app",
#         host="0.0.0.0",
#         port=5436,
#         reload=True  # Только для разработки
#     )

