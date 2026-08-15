from fastapi import Request, HTTPException, APIRouter
from backend.services.interfaces import IVPNManager

router = APIRouter(tags=["essentials"])


# =================== ESSENTIAL ===================


@router.get("/summary")
async def get_summary(request: Request):
    try:
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        summary = await vpn_manager.get_all_clients_subscriptions()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")

