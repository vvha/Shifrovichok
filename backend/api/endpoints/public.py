from fastapi import Request, HTTPException, APIRouter
from backend.services.interfaces import IVPNManager

router = APIRouter(
    prefix="/public",
    tags=["Public"]
)

@router.get("/converter_data/{sub_id}")
async def get_converter_data(sub_id:str, request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        sub = await vpn_manager.get_subscription(sub_id=sub_id)
        return {
            # expiryTime выернулось в datetime.datetime. Happ И остальные клиенты принимают ts в секундах
            "subscription-userinfo": f"expire={int(sub.expiryTime.timestamp())}",
            "is_active": sub.enable
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")