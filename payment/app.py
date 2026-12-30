import asyncio
import hmac
import hashlib
import json
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

import httpx
from fastapi import FastAPI, Request, HTTPException, Depends, Header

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


def verify_internal_caller(x_secret_token: str = Header(default="")) -> None:
    """Платежи создают только наши сервисы: порт платёжного сервиса открыт наружу."""
    expected = os.getenv("BACKEND_X_SECRET_KEY")
    # Без настроенного секрета отклоняем всё
    if not expected or not hmac.compare_digest(x_secret_token.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Unauthorized")


async def get_price(data: CreatePaymentRequest) -> tuple[float, int, int | None]:
    """
    Цену определяет только сервер: тариф из бэкенда или стоимость сброса трафика.
    Возвращает (сумму к оплате, применённую скидку в %, активацию промокода, если скидка по нему).
    """
    if data.transaction_type == "reset-traffic":
        return config.RESET_TRAFFIC_PRICE, 0, None

    # Скидку (например, приглашённому на первую оплату) backend считает для конкретного клиента
    owner = {"client_id": data.client_id} if data.client_id is not None else {"tg_id": data.tg_id}
    owner = {key: value for key, value in owner.items() if value is not None}
    async with HTTPClient(base_url=config.BACKEND_URL, secret_token=config.BACKEND_X_SECRET_KEY) as client:
        response = await client.get(url=f"{config.BACKEND_URL}/tariffs", params=owner)
    if response is None:
        raise HTTPException(status_code=503, detail="Tariffs unavailable")

    tariff = next((t for t in response.json() if t["plan"] == data.plan), None)
    if tariff is None:
        raise HTTPException(status_code=400, detail="Unknown plan")
    return (tariff.get("discountPrice") or tariff["price"], tariff.get("discountPercent") or 0,
            tariff.get("promoRedemptionId"))


def minutes_text(seconds: int) -> str:
    n = max(1, -(-seconds // 60))
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} минута"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"{n} минуты"
    return f"{n} минут"


async def check_access(data: CreatePaymentRequest) -> None:
    """Чёрный список и лимит ссылок проверяет backend: он один знает клиента по обоим id."""
    async with HTTPClient(base_url=config.BACKEND_URL, secret_token=config.BACKEND_X_SECRET_KEY) as client:
        response = await client.post(url=f"{config.BACKEND_URL}/access/payment",
                                     json={"tg_id": data.tg_id, "client_id": data.client_id})
    if response is None or response.status_code != 200:
        raise HTTPException(status_code=503, detail="Оплата временно недоступна")
    verdict = response.json()
    if verdict["allowed"]:
        return
    if verdict["reason"] == "blacklisted":
        raise HTTPException(status_code=403, detail="Доступ к сервису ограничен")
    wait = verdict["retry_after"]
    raise HTTPException(
        status_code=429,
        detail=f"Вы слишком часто создавали ссылку на оплату, таймаут {minutes_text(wait)}",
        headers={"Retry-After": str(wait)},
    )


@app.get("/reset_traffic_price", dependencies=[Depends(verify_internal_caller)])
async def reset_traffic_price():
    """Цена сброса трафика для окна подтверждения на сайте."""
    return {"price": config.RESET_TRAFFIC_PRICE}


@app.post("/create_payment", dependencies=[Depends(verify_internal_caller)])
async def create_payment(data: CreatePaymentRequest):
    # Сумму из запроса не используем
    data.sum, discount, data.promo_redemption = await get_price(data)
    await check_access(data)
    try:
        platega_client = Platega(
            merchant_id=config.PLATEGA_MERCHANT_ID,
            secret=config.PLATEGA_SECRET_KEY,
        )
        loop = asyncio.get_event_loop()
        owner = data.tg_id if data.tg_id is not None else f"web{data.client_id}"
        metadata = {
            "user_email": f"{owner}@telegram.org"
        }
        # Из кабинета возвращаем покупателя обратно в кабинет
        web_url = config.WEB_URL if data.source == "web" else ""
        result = await loop.run_in_executor(
            executor=None,
            func=lambda: platega_client.create_payment(
                amount=data.sum,
                currency=config.PLATEGA_CURRENCY,
                payment_method=data.method,
                description="VPN подписка",
                return_url=web_url or config.PLATEGA_RETURN_URL or None,
                failed_url=web_url or config.PLATEGA_FAILED_URL or None,
                payload=json.dumps(data.model_dump()),
                metadata=metadata,
            )
        )

        logger.info(
            f"Platega payment created: owner={owner} plan={data.plan} "
            f"transaction={result.get('transactionId')}"
        )

        try:
            backend_client = PlategaPayment(url=config.BACKEND_URL, secret_token=config.BACKEND_X_SECRET_KEY)
            await backend_client.register_payment(
                tg_id=data.tg_id,
                client_id=data.client_id,
                transaction_id=result["transactionId"],
                price=data.sum,
                operation_type=data.transaction_type,
                operation_data={"plan": data.plan, "method": data.method,
                                **({"discount": discount} if discount else {}),
                                **({"promo_redemption": data.promo_redemption} if data.promo_redemption else {})},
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

# Периоды Tribute -> наши тарифы
TRIBUTE_PLANS = {
    "weekly": "WEEKS_1",
    "monthly": "MONTH_1",
    "quarterly": "MONTH_3",
    "halfyearly": "MONTH_6",
    "semiannual": "MONTH_6",
}


async def notify_bot(path: str, payload: dict) -> None:
    async with HTTPClient(base_url=config.BOT_URL, secret_token=config.BOT_X_SECRET_KEY) as client:
        await client.post(url=f"{config.BOT_URL}/{path}", json=payload)


async def notify_admin(message: str) -> None:
    await notify_bot("admin_notify", {"message": message})


def blocked_payment_message(tg_id: int | str) -> str:
    return f"Заблокированный клиент {tg_id} продлил подписку"


async def process_tribute_payment(tribute: TributePayment, data: dict, tg_id: int) -> dict:
    """
    Учитывает оплату и выдаёт подписку ровно один раз.
    Ответ не 2xx заставляет Tribute повторить вебхук.
    """
    payload = data["payload"]
    plan = TRIBUTE_PLANS.get(payload.get("period"))
    # transaction_id уникален для каждого списания. Запасной ключ не меняется между повторами.
    transaction_id = "tribute-" + str(
        payload.get("transaction_id")
        or f"{payload.get('subscription_id')}-{tg_id}-{payload.get('expires_at')}"
    )

    registered = await tribute.register_payment(
        tg_id=tg_id,
        transaction_id=transaction_id,
        price=payload["amount"] / 100,  # Tribute присылает копейки/центы
        operation_type="subscription",
        operation_data={
            "plan": plan,
            "currency": str(payload.get("currency", "")).lower(),
            "type": payload.get("type", "regular"),
        },
    )
    report = registered and await tribute.report_payment_status(
        transaction_id=transaction_id, status="CONFIRMED", payload=None, raw=data
    )
    if not report:
        raise HTTPException(status_code=503, detail="Payment storage unavailable")
    if not report.get("process"):
        logger.info(f"Tribute duplicate skipped: {transaction_id}")
        return {"status": "ok"}

    if plan is None:
        await notify_admin(f"Tribute: неизвестный период '{payload.get('period')}' у оплаты "
                           f"{transaction_id} (tg_id={tg_id}). Подписку выдайте вручную.")
        return {"status": "unsupported_period"}

    response = await tribute.pend_new_sub(tg_id=tg_id, plan=plan)
    if not response:
        await notify_admin(f"Tribute: не удалось выдать подписку по оплате {transaction_id} (tg_id={tg_id})")
        raise HTTPException(status_code=502, detail="Subscription issuance failed")

    # Отмечаем до уведомлений: Tribute ждёт ответ не дольше 10 секунд
    if not await tribute.mark_payment_fulfilled(transaction_id):
        await notify_admin(f"Tribute: подписка выдана, но платёж {transaction_id} не отмечен выданным")

    if response.get("isActive") is False:
        await notify_admin(blocked_payment_message(tg_id))
    else:
        path = "issued_sub" if data["name"] == "new_subscription" else "renew"
        await notify_bot(path, {"tgId": tg_id, "expireAt": response.get("expireAt")})
    return {"status": "ok"}


@app.post(config.TRIBUTE_WEBHOOK_PATH)
async def tribute_webhook(request: Request):

    tg_id = 0

    try:
        body = await request.body()

        if config.REQUIRE_AUTH:
            signature = request.headers.get("trbt-signature", "")
            if not verify_signature(body, signature):
                logger.error("Verify failed")
                raise HTTPException(status_code=401, detail="Invalid signature")

        data = await request.json()

        if "test_event" in data:
            return {"test_event": "ok"}

        name = data.get("name")
        if name not in ("new_subscription", "renewed_subscription", "cancelled_subscription"):
            return {"status": "ignored"}

        payload = data["payload"]
        tg_id = int(payload.get("telegram_user_id") or 0)
        if not tg_id:
            await notify_admin(f"Tribute: событие {name} без Telegram ID, обработайте вручную")
            return {"status": "ignored"}

        tribute = TributePayment(url=config.BACKEND_URL, secret_token=config.BACKEND_X_SECRET_KEY)

        if name == "cancelled_subscription":
            return {"status": await tribute.pend_cancel(tg_id=tg_id)}

        if payload.get("type") == "trial":
            response = await tribute.pend_trial(tg_id=tg_id, plan=TRIBUTE_PLANS.get(payload.get("period")))
            if not response:
                await notify_admin(f"Tribute: не удалось выдать пробный период tg_id={tg_id}")
            return {"status": "ok"}

        return await process_tribute_payment(tribute, data, tg_id)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Tribute webhook processing error: {e}")
        await notify_admin(f"Tribute webhook processing error: {e} on tg_id={tg_id}")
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

            client_id, tg_id = report["client_id"], report.get("tg_id")
            who = tg_id if tg_id is not None else f"#{client_id}"
            logger.info(f"Platega CONFIRMED for client={who} plan={payload.plan} type={payload.transaction_type}")
            match payload.transaction_type:
                case "subscription":
                    response = await platega.grant_subscription(client_id=client_id, plan=payload.plan)
                    if not response:
                        raise Exception(f"Subscription issuance failed for transaction={transaction_id}")
                    if response.get("isActive") is False:
                        await notify_admin(blocked_payment_message(who))
                    elif tg_id is not None:
                        async with bot_client as client:
                            bot_payload = {
                                "tgId": tg_id,
                                "expireAt": response.get("expireAt")
                            }
                            await client.post(url=f"{config.BOT_URL}/renew", json=bot_payload)
                case "reset-traffic":
                    if not await platega.reset_client_traffic(client_id=client_id):
                        raise Exception(f"Traffic reset failed for transaction={transaction_id}")
                    if tg_id is not None:
                        async with bot_client as client:
                            await client.post(url=f"{config.BOT_URL}/traffic_reset", json={"tgId": tg_id})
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

