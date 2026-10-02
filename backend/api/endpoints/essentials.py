from fastapi import Request, HTTPException, APIRouter

from backend.services.SubscriptionService import SubscriptionService
from backend.services.interfaces import IVPNManager

router = APIRouter(tags=["essentials"])


# =================== ESSENTIAL ===================


@router.get("/summary")
async def get_summary(request: Request):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service
        summary = await sub_service.get_all_clients_subscriptions()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")

