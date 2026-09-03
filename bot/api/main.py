from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import APIKeyHeader
import bot.api.expiring as expiring
import bot.api.notifications as notifications
from bot.config import Config

config = Config()
api_key = APIKeyHeader(name="X-Secret-Token")

def verify_secret(token: str = Depends(api_key)):
    # print(token, config.BOT_X_SECRET_KEY)
    if token != config.BOT_X_SECRET_KEY:
        raise HTTPException(status_code=401)

router = APIRouter(
    prefix="/bot/api",
   dependencies=[Depends(verify_secret)],
)

router.include_router(expiring.router, tags=["Expiring"])
router.include_router(notifications.router, tags=["Notifications"])