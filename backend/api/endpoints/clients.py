from fastapi import Request, HTTPException, APIRouter
from backend.services.interfaces import IVPNManager
from backend.api.dependencies import get_vpn_manager

router = APIRouter(
    prefix="/clients",
    tags=["Clients"],
)


@router.post("/userlang/{user_id}")
async def create_clients(request: Request):
    try:
        payload = await request.json()
        tg_id = payload["tg_id"]
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        lang = await vpn_manager.get_lang(tg_id)
        return {"lang": lang}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")

@router.post("")
async def create_clients(request: Request):
    try:
        payload = await request.json()
        tg_id = payload["tg_id"]
        vpn_manager: IVPNManager = request.app.state.vpn_manager
        client_id, is_created = await vpn_manager.add_client(tg_id)

        return {"status": "ok", "is_created": is_created}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"{str(e)}")


@router.get("/{tg_id}")
async def get_client(tg_id: int, request: Request):
    try:
        vpn_mamanger = get_vpn_manager(request)

        client = await vpn_mamanger.get_client(tg_id=tg_id)
        return {"tg_id": client}
    except HTTPException as e:
        return e


@router.get("")
async def get_all_clients(request: Request):
    vpn_manager: IVPNManager = request.app.state.vpn_manager
    all_users = await vpn_manager.get_all_users_id()
    return {"clients": all_users}