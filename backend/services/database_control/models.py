from datetime import datetime, UTC
from typing import Optional

from sqlalchemy import (
    Column, Integer, String, Boolean,
    DateTime, ForeignKey, UniqueConstraint, func, BigInteger
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Mapped, mapped_column, relationship

Base = declarative_base()
from datetime import datetime, UTC
from typing import Optional

from sqlalchemy import (
    Column, Integer, String, Boolean, Float,
    DateTime, ForeignKey, UniqueConstraint, func, BigInteger
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Mapped, mapped_column, relationship

Base = declarative_base()


class Clients(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_user_name: Mapped[str] = mapped_column(String, nullable=True, unique=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    # Кто пригласил клиента по реферальной ссылке
    referrer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True
    )
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="client")



class VPNSubscriptions(Base):
    __tablename__ = "vpn_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    email: Mapped[str] = mapped_column(unique=True, nullable=False)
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
    auto_renew: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")

    # Сколько всего гигабайт доступно на ТЕКУЩИЙ период (просто по подписке)
    total_gb: Mapped[float] = mapped_column(Float, nullable=False,default=10737418240, server_default="10737418240")
    extended_gb: Mapped[float] = mapped_column(Float, nullable=False, default=0, server_default="0")

    last_expire_notify: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=True)


    def __repr__(self):
        return f"<VPNSubscription(id={self.id}, uid={self.uid}, email={self.email[:8]}..., active={self.is_active})>"

    @property
    def is_expired(self) -> bool:
        """Проверить, истекла ли подписка"""
        expires_at_utc = self.expires_at
        if expires_at_utc.tzinfo is None:
            expires_at_utc = expires_at_utc.replace(tzinfo=UTC)
        return datetime.now(UTC) > expires_at_utc

    @property
    def days_remaining(self) -> int:
        """Сколько дней осталось до истечения (положительное число)"""
        if self.is_expired:
            return 0

        expires_at_utc = self.expires_at
        if expires_at_utc.tzinfo is None:
            expires_at_utc = expires_at_utc.replace(tzinfo=UTC)

        delta = expires_at_utc - datetime.now(UTC)
        return max(delta.days, 0)

    @property
    def remaining_gb(self) -> float:
        return max(self.total_gb - self.used_gb, 0)

    def renew(self, months: int, traffic_per_month: float = 10, new_expires_at: datetime = None):
        """
        Продление подписки.
        Если срок ещё не истёк — переносим неизрасходованный остаток трафика.
        Если истёк — старый остаток сгорает, считаем с нуля.
        """
        purchased = traffic_per_month * months

        if self.is_expired:
            self.total_gb = purchased
        else:
            self.total_gb = self.remaining_gb + purchased

        self.used_gb = 0
        # used_offset обнулять/обновлять нужно в момент фактического сброса
        # статистики на панели VPN (см. синхронизацию ниже)
        self.expires_at = new_expires_at


class Notifications(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    last_notify: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC)
    )
    sub_id: Mapped[int] = mapped_column(ForeignKey("vpn_subscriptions.id", ondelete="CASCADE"), nullable=False, unique=True)


from sqlalchemy import JSON, Index

class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)

    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"),nullable=False)
    client: Mapped["Clients"] = relationship("Clients",back_populates="payments")
    payment_system: Mapped[str] = mapped_column(String,nullable=False)# Внутренний идентификатор заказа
    transaction_id: Mapped[str] = mapped_column(String,nullable=False,unique=True)# Идентификатор платежа у провайдера
    provider_payment_id: Mapped[Optional[str]] = mapped_column(String,nullable=True,unique=True)
    price: Mapped[float] = mapped_column(Float,nullable=False)
    operation_type: Mapped[str] = mapped_column(String,nullable=False)
    operation_data: Mapped[dict] = mapped_column(JSON,nullable=False,default=dict)
    status: Mapped[str] = mapped_column(String,nullable=False,default="pending")
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),default=lambda: datetime.now(UTC),nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),default=lambda: datetime.now(UTC),onupdate=lambda: datetime.now(UTC),nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True),nullable=True)
    is_returned: Mapped[bool] = mapped_column(default=False,nullable=False)
    returned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True),nullable=True)

class Tariffs(Base):
    __tablename__ = "tariffs"

    id: Mapped[int] = mapped_column(primary_key=True)
    plan: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)


class ReferralReward(Base):
    """Бонус пригласившему за оплаченную подписку реферала (не больше одного на платёж)."""
    __tablename__ = "referral_rewards"

    id: Mapped[int] = mapped_column(primary_key=True)
    referrer_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    referred_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id", ondelete="CASCADE"), nullable=False, unique=True)
    days: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")  # pending | applied
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
