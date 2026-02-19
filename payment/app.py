import asyncio
import hmac
import hashlib
import os
import uvicorn

from Config import Config
from fastapi import FastAPI, HTTPException, Request


def verify_signature(payload: bytes, signature: str) -> bool:
    computed = hmac.new(Config.TRIBUTE_KEY.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, signature)


app = FastAPI(root_path="/webhook")


@app.post(Config.TRIBUTE_WEBHOOK_PATH)
async def webhook(request: Request):
    try:
        payload = await request.body()
        # signature = request.headers.get("trbt-signature", "")

        # if not verify_signature(payload, signature):
        #     raise HTTPException(status_code=401, detail="Invalid signature")

        data = await request.json()

        print("Получено событие: ", data)
        # await Logic.send_message_to_user(bot, 706580215, data)
        return {"status": "ok"}
    except:
        return {"status": "error"}
        # logging.error("Ошибка в FastApi")


@app.get(Config.TRIBUTE_WEBHOOK_PATH)
async def test():
    return {"message": "hello"}


if __name__ == "__main__":
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=5000,
        reload=True  # Только для разработки
    )

