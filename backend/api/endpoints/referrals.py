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
        return await referrals.get_stats(tg_id)
    except Exception as e:
        logger.error(f"Referral stats error: {e}")
        raise HTTPException(status_code=500, detail=f"{str(e)}")
