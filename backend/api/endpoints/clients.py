from fastapi import Request, HTTPException, APIRouter, Response, status
from backend.api.BaseModels.Subscriptions import Client
from backend.services.SubscriptionService import SubscriptionService

router = APIRouter(
    prefix="/clients",
    tags=["Clients"],
)

@router.post("")
async def create_clients(client: Client, request: Request, response: Response):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service
        if client.referrer_tg_id is not None:
            client_id = await request.app.state.db.add_referred_client(client.tg_id, client.referrer_tg_id)
        else:
            client_id = await sub_service.get_or_create_client(client.tg_id)
        return {"tg_id": client_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")


@router.get("/{tg_id}")
async def get_client(tg_id: int, request: Request):
    try:
        sub_service: SubscriptionService = request.app.state.sub_service

        client = await sub_service.get_or_create_client(tg_id=tg_id)
        return {"tg_id": client}
    except HTTPException as e:
        return e

@router.get("")
async def get_all_clients(request: Request):
    sub_service: SubscriptionService = request.app.state.sub_service
    all_users = await sub_service.get_all_users()
    return {"clients": all_users}