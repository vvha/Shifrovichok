import logging
import uuid
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from remnawave import RemnawaveSDK
from remnawave.models import (
    UserResponseDto,
    CreateUserRequestDto,
    CreateUserResponseDto,
    UpdateUserRequestDto,
    UpdateUserResponseDto, DeleteUserResponseDto, DisableUserResponseDto, EnableUserResponseDto
)
from remnawave.enums import UserStatus, TrafficLimitStrategy

from backend.Config import Config
from backend.services.interfaces import ISubscriptionManager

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

        self.__client = RemnawaveSDK(
            base_url=base_url,
            token=token,
        )

        self.external_squad_uuid = external_squad_uuid
        self.internal_squads_uuid = internal_squads_uuid
        self.logger = logging.getLogger("RemnawaveClient")
        self.logger.setLevel(logging.DEBUG)

    async def get_user(
        self,
        username: str,
    ) -> Optional[UserResponseDto]:
        """
        Получить пользователя по username.
        """
        try:
            return await self.__client.users.get_user_by_username(username=username)
        except Exception:
            self.logger.exception(
                "Failed to get Remnawave user: %s",
                username,
            )
            return None

    async def _get_user_or_raise(
        self,
        username: str,
    ) -> UserResponseDto:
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
        hwid_device_limit: Optional[int] = 8,
        traffic_limit_strategy=TrafficLimitStrategy.MONTH_ROLLING,
        traffic_limit_bytes: Optional[int] = 536870912000
    ) -> CreateUserResponseDto | UpdateUserResponseDto:
        """
        Создать пользователя.
        """
        self.logger.debug("in client")
        body = CreateUserRequestDto(
            username=username,
            expire_at=expire_at,
            traffic_limit_strategy=traffic_limit_strategy,
            traffic_limit_bytes=traffic_limit_bytes,
            telegram_id=telegram_id,
            hwid_device_limit=hwid_device_limit,
            external_squad_uuid=self.external_squad_uuid,
            active_internal_squads=self.internal_squads_uuid
        )
        self.logger.debug(body)
        try:
            print(":trying to create new user")

            response = await self.__client.users.create_user(body=body)
            print('success')
            return response
        except Exception as e:
            print("here2")
            print(str(e))
            raise
        #     body = UpdateUserRequestDto(
        #     username=username,
        #     expire_at=expire_at,
        #     status=status,
        #     traffic_limit_strategy=traffic_limit_strategy,
        #     traffic_limit_bytes=traffic_limit_bytes,
        #     telegram_id=telegram_id,
        #     email=email,
        #     description=description,
        #     tag=tag,
        #     hwid_device_limit=hwid_device_limit,
        #     external_squad_uuid=self.external_squad_uuid,
        #     active_internal_squads=self.internal_squads_uuid
        #     )
        #     self.logger.exception("Failed to create user (may be exist)")
        #     return await self.__client.users.update_user(body=body)

    async def renew(self, username: str, expires_at: datetime, **params) -> UserResponseDto:
        """
        Увеличить срок подписки на указанное количество дней.
        """

        user: UserResponseDto = await self._get_user_or_raise(username)
        new_expiry = expires_at

        return await self.__client.users.update_user(
            username=user.username,
            expire_at=new_expiry
        )

    async def update(
        self,
        username: str,
        **changes,
    ) -> UserResponseDto:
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

        body = UpdateUserRequestDto(
            username=username,
            **changes,
        )

        return await self.__client.users.update_user(
            body=body
        )

    async def remove(
        self,
        username: str,
    ) -> bool:
        """
        Удалить пользователя.
        """

        user = await self._get_user_or_raise(username)

        response: DeleteUserResponseDto = await self.__client.users.delete_user(uuid=user.uuid)
        return response.is_deleted

    async def reset_traffic(
        self,
        username: str,
    ) -> bool:
        """
        Сбросить использованный трафик пользователя.
        """
        try:
            user = await self._get_user_or_raise(username)
            user: UserResponseDto = await self.__client.users.reset_user_traffic(uuid=user.uuid)
            return True
        except Exception:
            self.logger.error(f"Ошибка сброса траффика {username}")
            raise


    async def disable(self, username: str) -> bool:
        user = await self._get_user_or_raise(username)
        response: DisableUserResponseDto = await self.__client.users.disable_user(uuid=user.uuid)
        return response.status == UserStatus.DISABLED

    async def enable(self, username: str) -> bool:
        user = await self._get_user_or_raise(username)
        response: EnableUserResponseDto = await self.__client.users.enable_user(uuid=user.uuid)
        return response.status == UserStatus.ACTIVE
