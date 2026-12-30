from fastapi import Request, HTTPException, APIRouter

from backend.api.BaseModels.Essentials import BackupRequest
from backend.scheduledtasks.db_dump import DbDumpTaskHandler
from backend.services.SubscriptionService import SubscriptionService
from backend.services.ForecastService import ForecastService
from backend.services.TgBot import TgBot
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


@router.get("/report")
async def get_report(request: Request):
    """Все подписки и прогноз дохода для выгрузки в боте."""
    return await ForecastService(request.app.state.db).report()


@router.post("/backup")
async def make_backup(data: BackupRequest, request: Request):
    config = request.app.state.config
    tg_bot: TgBot = request.app.state.tg_bot
    ok = await DbDumpTaskHandler.send_dump(
        database_url=config.DATABASE_URL,
        tg_bot=tg_bot,
        tg_id=data.tg_id,
    )
    if not ok:
        raise HTTPException(status_code=500, detail="Backup failed")
    return {"status": "ok"}

