from fastapi import Request, HTTPException, APIRouter, Depends
from fastapi.security import APIKeyHeader

import uuid
import datetime
import logging

from backend.Config import Config
from backend.api.BaseModels import SubscriptionRequest
from backend.services.interfaces import IVPNManager, Subscription, SubscriptionPeriod
import backend.utils.dt as dt


def get_vpn_manager(request: Request) -> IVPNManager:
    return request.app.state.vpn_manager

logger = logging.getLogger("Backend Router")
logger.setLevel(logging.DEBUG)

config = Config()
api_key = APIKeyHeader(name="X-Secret-Token")


def verify_secret(token: str = Depends(api_key)):
    print(token, config.X_SECRET_KEY)
    if token != config.X_SECRET_KEY:
        raise HTTPException(status_code=401)
