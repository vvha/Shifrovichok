import logging

from fastapi import Request, HTTPException, APIRouter

from backend.services.ReferralService import ReferralService

router = APIRouter(prefix="/referrals", tags=["Referrals"])

logger = logging.getLogger("Referrals Router")
logger.setLevel(logging.INFO)


@router.get("/{tg_id}")
async def get_referral_stats(tg_id: int, request: Request):
    referrals: ReferralService = request.app.state.referrals
    try:
        account = await request.app.state.db.get_account(tg_id=tg_id)
        return await referrals.get_stats(account.clientId if account else 0)
    except Exception as e:
        logger.error(f"Referral stats error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")
