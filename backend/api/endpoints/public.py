from typing import List

from fastapi import Request, HTTPException, APIRouter

from backend.scheduledtasks.expiring import ExpiringTaskHandler
from backend.services.SubscriptionService import SubscriptionService
from backend.services.interfaces import IVPNManager, ExpiringSubscriptionDto

router = APIRouter(
    prefix="/public",
    tags=["Public"]
)

@router.get("/converter_data/{sub_id}")
async def get_converter_data(sub_id:str, request: Request):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service

        sub = await sub_service.get(sub_id=sub_id)
        return {
            # expiryTime выернулось в datetime.datetime. Happ И остальные клиенты принимают ts в секундах
            "subscription-userinfo": f"expire={int(sub.expireAt.timestamp())}",
            "is_active": sub.isActive
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")

# @router.get("/test")
# async def test(request: Request):
#     try:
#         sub_service: SubscriptionService = request.app.state.sub_service
#
#         sub: List[ExpiringSubscriptionDto] = await sub_service.get_expired_subscriptions(days_threshold=3)
#         await ExpiringTaskHandler.check_expiring(days=3, sub_service=sub_service)
#         return sub
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"{str(e)}")