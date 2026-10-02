from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, AsyncSession

from services.SubscriptionService import SubscriptionService
from services.vpn_management.RemnawaveClient import RemnawaveClient
from services.database_control.DBManager import DBManager
from services.database_control.DBManager import DBManager


@dataclass(slots=True)
class Container:
    db_manager: DBManager
    session_factory: async_sessionmaker[AsyncSession]
    vpn_panel: RemnawaveClient
    subscription_service: SubscriptionService
    engine: AsyncEngine