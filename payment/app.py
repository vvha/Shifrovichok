import hmac
import hashlib
import logging
import sys
from logging.handlers import RotatingFileHandler

from fastapi import FastAPI, Request, HTTPException

from .Config import Config
from payment.payment_clients import IPayment, TributePayment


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


@app.post(config.TRIBUTE_WEBHOOK_PATH)
async def webhook(request: Request):

    try:
        payload = await request.body()
        tribute: IPayment = TributePayment(url=config.BACKEND_URL)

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

        match data["name"]:
            case "new_subscription":
                response = await tribute.pend_new_sub(
                    tg_id=payload["telegram_user_id"],
                    expires_at=payload["expires_at"],
                )
                return {"status": response}
            case "renewed_subscription":
                response = await tribute.pend_update_sub(
                    tg_id=payload["telegram_user_id"],
                    expires_at=payload["expires_at"],
                )
                return {"status": response}
            case "cancelled_subscription":
                response = await tribute.pend_cancel(tg_id=payload["telegram_user_id"])
                return {"status": response}


        # await Logic.send_message_to_user(bot, 706580215, data)
    except:
        raise HTTPException(status_code=500, detail="Some Error")
        # logging.error("Ошибка в FastApi")

@app.post(config.TRIBUTE_WEBHOOK_PATH)
async def webhook(request: Request):

    try:
        payload = await request.body()
        tribute: IPayment = TributePayment(url=config.BACKEND_URL)

        logger.info(f"{type(config.REQUIRE_AUTH)} - {config.REQUIRE_AUTH}")
        if config.REQUIRE_AUTH:
            signature = request.headers.get("trbt-signature", "")
            if not verify_signature(payload, signature):
                raise HTTPException(status_code=401, detail="Invalid signature")

        data = await request.json()

        payload = data["payload"]

        match data["name"]:
            case "new_subscription":
                response = await tribute.pend_new_sub(
                    tg_id=payload["telegram_user_id"],
                    expires_at=payload["expires_at"],
                )
                return {"status": response}
            case "renewed_subscription":
                response = await tribute.pend_update_sub(
                    tg_id=payload["telegram_user_id"],
                    expires_at=payload["expires_at"],
                )
                return {"status": response}
            case "cancelled_subscription":
                response = await tribute.pend_cancel(tg_id=payload["telegram_user_id"])
                return {"status": response}


        # await Logic.send_message_to_user(bot, 706580215, data)
    except:
        raise HTTPException(status_code=500, detail="Some Error")

#
# if __name__ == "__main__":
#     uvicorn.run(
#         "app:app",
#         host="0.0.0.0",
#         port=5436,
#         reload=True  # Только для разработки
#     )

