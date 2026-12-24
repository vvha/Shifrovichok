import logging
import traceback
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from dataclasses import asdict
from backend.Config import Config
from backend.services.HTTPService import HTTPService
from backend.services.TgBot import TgBot
from backend.services.interfaces import SubscriptionDto, TrafficLimitStrategy, \
    RemnawaveUserRequestDto, SubscriptionStatus, RemnawaveUserResponseDto, DevicesListDto, DeleteUserHwidDeviceBodyDto

config: Config = Config()


class RemnawaveClient:
    def __init__(
            self,
            base_url: str, token: str,
            external_squad_uuid: UUID,
            internal_squads_uuid: list[UUID],
        ):

        self.__base_url = base_url
        self.__token = token

        self.__client = HTTPService(base_url=base_url, token=token)

        self.external_squad_uuid = external_squad_uuid
        self.internal_squads_uuid = internal_squads_uuid
        self.logger = logging.getLogger("RemnawaveClient")
        self.logger.setLevel(logging.DEBUG)

    async def get_user(
        self,
        username: str,
    ) -> RemnawaveUserResponseDto | None:
        """
        Получить пользователя по username.
        """
        try:
            response = await self.__client.get(path=f"/users/by-username/{username}")
            user: RemnawaveUserResponseDto = RemnawaveUserResponseDto.model_validate(response["response"])
            return user
        except Exception as e:
            self.logger.error(traceback.format_exc())
            self.logger.exception(
                "Failed to get Remnawave user: %s",
                username,
            )
            return None

    async def get_link(self, username: str) -> tuple[str, str] | None:
        """Текущие (shortUuid, ссылка подписки) или None, если панель не ответила."""
        user = await self.get_user(username)
        return None if user is None else (user.shortUuid, user.subscriptionUrl)

    async def revoke_subscription(self, username: str) -> tuple[str, str]:
        """
        Перевыпуск: новые short UUID, VLESS UUID и пароли. Возвращает (shortUuid, ссылка).
        """
        user = await self._get_user_or_raise(username)
        try:
            response = await self.__client.post(
                path=f"/users/{user.id}/actions/revoke", data={"revokeOnlyPasswords": False})
            data = response["response"]
            return data["shortUuid"], data["subscriptionUrl"]
        except Exception:
            # Панель могла перевыпустить, а ответ - не дойти: смотрим, изменился ли uuid
            current = await self.get_user(username)
            if current is None or current.shortUuid == user.shortUuid:
                raise
            return current.shortUuid, current.subscriptionUrl

    async def delete_all_devices(self, username: str) -> None:
        user = await self._get_user_or_raise(username)
        await self.__client.post(path="/hwid/devices/delete-all", data={"userId": user.id})

    async def _get_user_or_raise(
        self,
        username: str,
    ) -> RemnawaveUserResponseDto:
        """
        Получить пользователя и вернуть ошибку,
        если пользователь не существует.
        """
        user = await self.get_user(username)

        if user is None:
            raise ValueError(
                f"Remnawave user '{username}' not found"
            )

        return user

    async def create(
        self,
        username: str,
        expire_at: datetime,
        telegram_id: Optional[int],
        traffic_limit_bytes: Optional[int],
        hwid_device_limit: Optional[int] = 8,
        traffic_limit_strategy=TrafficLimitStrategy.MONTH_ROLLING,
    ) -> RemnawaveUserResponseDto:
        """
        Создать пользователя.
        """
        self.logger.debug("in client")
        user = RemnawaveUserRequestDto(
            username=username,
            expireAt=expire_at,
            trafficLimitStrategy=traffic_limit_strategy,
            trafficLimitBytes=traffic_limit_bytes,
            telegramId=telegram_id,
            hwidDeviceLimit=hwid_device_limit,
            externalSquadUuid=self.external_squad_uuid,
            activeInternalSquads=self.internal_squads_uuid
        )
        payload = user.model_dump(mode="json", by_alias=True, exclude_none=True)
        self.logger.debug(user)
        try:
            response = await self.__client.post(path="/users", data=payload)
            self.logger.debug(response)
            return RemnawaveUserResponseDto.model_validate(response["response"])
        except Exception as e:
            self.logger.error(e)
            raise

    async def renew(self, username: str, expires_at: datetime, **params) -> RemnawaveUserResponseDto:
        """
        Увеличить срок подписки на указанное количество дней.
        """
        self.logger.debug("Renew in client")
        user = await self._get_user_or_raise(username)
        new_expiry = expires_at
        user.expireAt=new_expiry
        payload = RemnawaveUserRequestDto(
            username=user.username,
            expireAt=new_expiry,
            status=SubscriptionStatus.ACTIVE, **params
        ).model_dump(mode="json", by_alias=True, exclude_none=True)

        return await self.__client.patch(path="/users", data=payload)

    async def update(
        self,
        username: str,
        **changes,
    ) -> SubscriptionDto:
        """
        Обновить пользователя.

        Примеры:
            await client.update_user(
                "test_user",
                description="Новый комментарий"
            )

            await client.update_user(
                "test_user",
                traffic_limit_bytes=50 * 1024 ** 3
            )

            await client.update_user(
                "test_user",
                expire_at=new_expire_at
            )
        """

        payload = RemnawaveUserRequestDto(
            username=username,
            **changes,
        ).model_dump(mode="json", by_alias=True, exclude_none=True)

        return await self.__client.patch(path="/users", data=payload)

    async def remove(
        self,
        username: str,
    ) -> bool:
        """
        Удалить пользователя.
        """

        user = await self._get_user_or_raise(username)
        response = await self.__client.post(path=f"/users/{user.username}")
        return response["response"]["is_deleted"]

    async def reset_traffic(
        self,
        username: str,
    ) -> bool:
        """
        Сбросить использованный трафик пользователя.
        """
        try:
            user: RemnawaveUserResponseDto = await self._get_user_or_raise(username)
            response = await self.__client.post(path=f"/users/{user.id}/actions/reset-traffic")
            return True
        except Exception as e:
            self.logger.error(f"Ошибка сброса траффика {username}: {e}")
            raise


    async def disable(self, username: str) -> bool:
        user: RemnawaveUserResponseDto = await self._get_user_or_raise(username)
        response = await self.__client.post(path=f"/users/{user.id}/actions/disable")
        return True

    async def enable(self, username: str) -> bool:
        user = await self._get_user_or_raise(username)
        response = await self.__client.post(path=f"/users/{user.id}/actions/enable")
        return True

    async def get_devices(self, username: str) -> DevicesListDto:
        try:
            user = await self._get_user_or_raise(username)
            payload = await self.__client.get(path=f"/hwid/devices/{user.id}")
            return DevicesListDto.model_validate(payload["response"])
        except Exception as e:
            self.logger.error(f"Ошибка получения списка устройств пользователя {username}: {e}")
            raise

    async def revoke_device(self, username: str, hwid: str) -> DevicesListDto:
        try:
            user = await self._get_user_or_raise(username)
            payload = await self.__client.post(
                path="/hwid/devices/delete",
                data=DeleteUserHwidDeviceBodyDto(userId=user.id, hwid=hwid).model_dump(mode="json", by_alias=True, exclude_none=True),
            )
            return DevicesListDto.model_validate(payload["response"])
        except Exception as e:
            self.logger.error(f"Ошибка удаления устройства из подписки {username}: {e}")
            raise