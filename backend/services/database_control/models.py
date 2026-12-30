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
    # Telegram и email - способы входа. Связи всех таблиц держатся на id.
    tg_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, unique=True)
    email: Mapped[Optional[str]] = mapped_column(String, nullable=True, unique=True)
    # Имя пользователя в панели VPN. Задаётся один раз и не меняется при привязке Telegram.
    panel_username: Mapped[Optional[str]] = mapped_column(String, nullable=True, unique=True)
    trial_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    # Владение почтой подтверждено кодом из письма
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    failed_logins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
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
    # Ссылка подписки из панели; пусто у подписок, которые ещё не показывали после обновления
    sub_url: Mapped[str | None] = mapped_column(nullable=True)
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
    # Комиссия платёжной системы в %: на цену для клиента не влияет, вычитается в прогнозе дохода
    commission: Mapped[float] = mapped_column(Float, nullable=False, default=0, server_default="0")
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


class WebSession(Base):
    """Сессия личного кабинета. Сам токен не хранится, только хэш."""
    __tablename__ = "web_sessions"

    token_hash: Mapped[str] = mapped_column(String, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class LoginCode(Base):
    """Одноразовый код из письма или ссылка входа из бота (только хэш)."""
    __tablename__ = "login_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String, nullable=False)  # email | bot
    email: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    # Для email: кто привязывает почту (NULL - вход). Для bot: кто входит.
    client_id: Mapped[Optional[int]] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=True)
    code_hash: Mapped[str] = mapped_column(String, nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class PromoCode(Base):
    """Промокод. Не удаляется, а отключается, чтобы сохранялась история активаций."""
    __tablename__ = "promo_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String, nullable=False, unique=True)  # всегда в верхнем регистре
    kind: Mapped[str] = mapped_column(String, nullable=False)  # reset_traffic | extend_days | discount
    value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # дни или проценты
    max_uses: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # NULL - без лимита
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)  # NULL - бессрочный
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)


class PromoRedemption(Base):
    """Активация промокода клиентом: не больше одной на пару код + клиент."""
    __tablename__ = "promo_redemptions"
    __table_args__ = (UniqueConstraint("promo_id", "client_id", name="uq_promo_redemptions_promo_client"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    promo_id: Mapped[int] = mapped_column(ForeignKey("promo_codes.id", ondelete="CASCADE"), nullable=False)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    # applying - выдаётся сейчас; active - скидка ждёт оплаты; used - использован
    status: Mapped[str] = mapped_column(String, nullable=False)
    payment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
