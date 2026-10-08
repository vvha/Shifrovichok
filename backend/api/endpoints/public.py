from fastapi import Request, HTTPException, APIRouter

from backend.services.SubscriptionService import SubscriptionService
from backend.services.interfaces import IVPNManager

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