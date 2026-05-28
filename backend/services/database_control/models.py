from datetime import datetime, UTC
from sqlalchemy import (
    Column, Integer, String, Boolean,
    DateTime, ForeignKey, UniqueConstraint, func, BigInteger
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Mapped, mapped_column
Base = declarative_base()


class Clients(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))



class VPNSubscriptions(Base):
    __tablename__ = "vpn_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, unique=True)
    sub_uuid: Mapped[str] = mapped_column(unique=True, nullable=False)
    sub_id: Mapped[str] = mapped_column(unique=True, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)
    auto_renew: Mapped[bool] = mapped_column(nullable=False, default=False,         server_default="false")

    def __repr__(self):
        return f"<VPNSubscription(id={self.id}, uid={self.uid}, sub_uuid={self.sub_uuid[:8]}..., active={self.is_active})>"

    @property
    def is_expired(self) -> bool:
        """Проверить, истекла ли подписка"""
        return datetime.now(UTC) > self.expires_at.replace(
            tzinfo=UTC)

    @property
    def days_remaining(self) -> int:
        """Сколько дней осталось до истечения (положительное число)"""
        if self.is_expired:
            return 0

        # Приводим expires_at к UTC если нужно
        expires_at_utc = self.expires_at
        if expires_at_utc.tzinfo is None:
            expires_at_utc = expires_at_utc.replace(tzinfo=UTC)

        delta = expires_at_utc - datetime.now(UTC)
        return max(delta.days, 0)


class Notifications(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    last_notify: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                  default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))
    sub_id: Mapped[int] = mapped_column(ForeignKey("vpn_subscriptions.id", ondelete="CASCADE"),
                                        nullable=False, unique=True)
