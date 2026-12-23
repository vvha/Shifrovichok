from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class DeviceDto(BaseModel):
    """Элемент списка устройств."""

    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
    )

    hwid: str = Field(..., description="HWID устройства")
    user_id: int = Field(..., alias="userId", description="ID пользователя")
    platform: Optional[str] = Field(..., description="Платформа")
    os_version: Optional[str] = Field(..., alias="osVersion", description="Версия ОС")
    device_model: Optional[str] = Field(..., alias="deviceModel", description="Модель устройства")
    user_agent: Optional[str] = Field(..., alias="userAgent", description="User-Agent")
    request_ip: Optional[str] = Field(..., alias="requestIp", description="IP запроса")
    created_at: datetime = Field(..., alias="createdAt", description="Дата создания (RFC 3339)")
    updated_at: datetime = Field(..., alias="updatedAt", description="Дата обновления (RFC 3339)")


class DevicesListDto(BaseModel):
    """DTO ответа со списком устройств."""

    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
    )

    total: float = Field(..., description="Общее количество устройств")
    devices: list[DeviceDto] = Field(..., description="Список устройств")