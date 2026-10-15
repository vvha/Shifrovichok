from fastapi import APIRouter, Depends
from backend.api.dependencies import verify_secret
from backend.api.endpoints import clients, subscriptions, public, essentials, remna_webhooks

router = APIRouter(
    prefix="/backend",
    )

router.include_router(clients.router, dependencies=[Depends(verify_secret)])
router.include_router(subscriptions.router, dependencies=[Depends(verify_secret)])
router.include_router(essentials.router, dependencies=[Depends(verify_secret)])

router.include_router(public.router)
router.include_router(remna_webhooks.router)