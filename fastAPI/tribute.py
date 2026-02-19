import hashlib
import hmac
import os
from fastapi import FastAPI
from .IPayment import IPayment
from dotenv import load_dotenv
load_dotenv()

API_KEY = os.getenv("TRIBUTE_KEY")

def verify_signature(payload: bytes, signature: str) -> bool:
    computed = hmac.new(API_KEY.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, signature)

def create_app(bot=None):
    app = FastAPI(root_path="/tribute/")


    @app.get("/webhook")
    async def webhook(request: Request):
        try:
            payload = await request.body()
            signature = request.headers.get("trbt-signature", "")

            if not verify_signature(payload, signature):
                raise HTTPException(status_code=401, detail="Invalid signature")

            data = await request.json()

            print("Получено событие: ", data)
            await Logic.send_message_to_user(bot, 706580215, data)
            return {"status": "ok"}
        except:
            logging.error("Ошибка в FastApi")

    return app


