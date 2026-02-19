# bot/vpn_service.py
from typing import Dict, Any, List
import logging
from VPNManager import VPNManager


class VPNBotService:
    """Сервис для интеграции VPNManager с ботом"""

    def __init__(self):
        self.vpn_manager = VPNManager()
        self.logger = logging.getLogger("VPNBotService")

    async def initialize(self, servers_config: List[Dict[str, Any]]):
        """Инициализировать сервис с серверами"""
        for config in servers_config:
            try:
                await self.vpn_manager.add_server(
                    name=config["name"],
                    base_url=config["base_url"],
                    api_key=config["api_key"]
                )
                self.logger.info(f"Добавлен сервер: {config['name']}")
            except Exception as e:
                self.logger.error(f"Ошибка добавления сервера {config['name']}: {e}")

        # Запускаем мониторинг
        await self.vpn_manager.start_monitoring(interval_seconds=300)  # Каждые 5 минут

    async def handle_user_subscription(self, user_id: int, plan: str) -> Dict[str, Any]:
        """Обработать запрос на создание подписки"""
        try:
            # Проверяем существующие подписки
            existing = await self.vpn_manager.get_user_subscriptions(user_id)

            if existing:
                # Можно обновить существующую
                return {
                    "success": False,
                    "message": "У вас уже есть активная подписка",
                    "subscriptions": existing
                }

            # Создаем новую подписку
            subscription = await self.vpn_manager.create_subscription(user_id, plan)

            return {
                "success": True,
                "message": "Подписка создана успешно",
                "subscription": subscription,
                "vless_config": subscription.vless_config
            }

        except Exception as e:
            self.logger.error(f"Ошибка создания подписки для {user_id}: {e}")
            return {
                "success": False,
                "message": f"Ошибка создания подписки: {str(e)}"
            }

    async def get_user_vpn_status(self, user_id: int) -> Dict[str, Any]:
        """Получить статус VPN для пользователя"""
        subscriptions = await self.vpn_manager.get_user_subscriptions(user_id)
        server_stats = await self.vpn_manager.get_server_stats()

        return {
            "has_active_subscription": any(
                s.status.value == "active" for s in subscriptions
            ),
            "subscriptions": subscriptions,
            "servers_status": {
                "total": server_stats["total_servers"],
                "online": server_stats["online_servers"],
                "load": server_stats["average_load"]
            }
        }

    async def shutdown(self):
        """Корректное завершение работы"""
        await self.vpn_manager.close()