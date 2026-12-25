from fastapi import APIRouter, Depends
from backend.api.dependencies import verify_secret
from backend.api.endpoints import clients, subscriptions, public, essentials, remna_webhooks, payments, tariffs, referrals, accounts, access, promo

router = APIRouter(
    prefix=""
)

router.include_router(clients.router, dependencies=[Depends(verify_secret)])
router.include_router(subscriptions.router, dependencies=[Depends(verify_secret)])
router.include_router(essentials.router, dependencies=[Depends(verify_secret)])
router.include_router(payments.router, dependencies=[Depends(verify_secret)])
router.include_router(tariffs.router, dependencies=[Depends(verify_secret)])
router.include_router(referrals.router, dependencies=[Depends(verify_secret)])

# Свою проверку секрета задаёт сам
router.include_router(accounts.router)
router.include_router(access.router)
router.include_router(promo.router)

router.include_router(public.router)
router.include_router(remna_webhooks.router)