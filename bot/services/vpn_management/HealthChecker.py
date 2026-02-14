import asyncio
from typing import Dict, Optional
import logging
from datetime import datetime
from bot.services.vpn_management.interfaces import IHealthChecker, IServerPool, ServerInfo, ServerStatus


class HealthChecker(IHealthChecker):
    """Сервис мониторинга здоровья серверов"""

    def __init__(self, server_pool: IServerPool):
        self.server_pool = server_pool
        self.monitoring_task: Optional[asyncio.Task] = None
        self.logger = logging.getLogger("HealthChecker")

    async def check_all_servers(self) -> Dict[str, ServerInfo]:
        """Проверить все серверы в пуле"""
        results = {}

        for server in await self.server_pool.get_all_servers():
            try:
                info = await server.get_server_info()
                results[server.name] = info
                self.logger.debug(f"Server {server.name} status: {info.status}")
            except Exception as e:
                results[server.name] = ServerInfo(
                    name=server.name,
                    url="",
                    status=ServerStatus.ERROR,
                    uptime=0,
                    load=100,
                    clients_count=0,
                    last_check=datetime.now()
                )
                self.logger.error(f"Error checking server {server.name}: {e}")

        return results

    async def check_server(self, name: str) -> ServerInfo:
        """Проверить конкретный сервер"""
        server = await self.server_pool.get_server(name)
        if not server:
            raise ValueError(f"Server {name} not found")

        return await server.get_server_info()

    async def start_monitoring(self, interval_seconds: int = 60) -> None:
        """Запустить мониторинг серверов"""
        if self.monitoring_task and not self.monitoring_task.done():
            self.logger.warning("Monitoring already running")
            return

        self.monitoring_task = asyncio.create_task(
            self._monitoring_loop(interval_seconds)
        )
        self.logger.info(f"Started monitoring with interval {interval_seconds}s")

    async def stop_monitoring(self) -> None:
        """Остановить мониторинг"""
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
            self.logger.info("Monitoring stopped")

    async def _monitoring_loop(self, interval_seconds: int):
        """Цикл мониторинга"""
        while True:
            try:
                await self.check_all_servers()
                await asyncio.sleep(interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Monitoring loop error: {e}")
                await asyncio.sleep(interval_seconds)
                await asyncio.sleep(interval_seconds)