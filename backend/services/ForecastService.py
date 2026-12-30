"""
Отчёт для админа: все подписки и прогноз дохода на 6 месяцев.
Считаем, что клиент в день окончания подписки продлевает её на тот же период, что оплатил последним,
по сегодняшней полной цене тарифа. Скидки, сброс трафика и новые клиенты в прогноз не входят.
"""
import calendar
from collections import defaultdict
from datetime import datetime, timedelta, timezone, UTC

from sqlalchemy import select, func

from backend.services.database_control.models import (
    Clients, VPNSubscriptions, Payment, PromoCode, PromoRedemption, ReferralReward,
)
from backend.services.interfaces import SubscriptionPeriod

MONTHS = 6
TRIAL = timedelta(days=SubscriptionPeriod.DAYS_3.days)
SLACK = timedelta(days=1)
MSK = timezone(timedelta(hours=3))


def add_months(value: datetime, months: int) -> datetime:
    year, month = divmod(value.month - 1 + months, 12)
    year, month = value.year + year, month + 1
    return value.replace(year=year, month=month, day=min(value.day, calendar.monthrange(year, month)[1]))


def free_until(issued_at: datetime, bonuses: list[tuple[datetime, int]]) -> datetime:
    """До какого числа подписка могла дойти без оплаты: пробный период и бонусные дни."""
    until = issued_at + TRIAL
    for granted_at, days in sorted(bonuses):
        until = max(until, granted_at) + timedelta(days=days)
    return until


def period_days(plan: str | None) -> int | None:
    try:
        return SubscriptionPeriod(plan).days
    except ValueError:
        return None


class ForecastService:
    def __init__(self, db) -> None:
        self._db = db

    async def report(self) -> dict:
        now = datetime.now(UTC)
        # Целыми днями по Москве: последний день прогноза - накануне этой даты
        until = add_months(now.astimezone(MSK), MONTHS).replace(hour=0, minute=0, second=0, microsecond=0)
        tariffs = {t.plan: t for t in await self._db.get_tariffs()}
        # Для клиентов без известного периода: тариф, который ближе всего к месяцу
        fallback = min(tariffs.values(), key=lambda t: abs(period_days(t.plan) - 30), default=None)

        rows, paid, bonuses = await self._load()
        subscriptions, renewals = [], []
        for row in rows:
            payment = paid.get(row.client_id)
            granted = bonuses.get(row.client_id, [])
            plan = payment.plan if payment else None
            if not row.is_active:
                kind = "disabled"
            elif payment is None and row.expires_at <= free_until(row.issued_at, granted) + SLACK:
                # Не платил, и весь срок объясняется бесплатными днями
                kind = "bonus" if granted else "trial"
            elif row.expires_at <= now:
                kind = "expired"
            else:
                kind = "paid" if plan in tariffs else "estimate"

            subscriptions.append({
                "client_id": row.client_id, "tg_id": row.tg_id, "username": row.username, "email": row.email,
                "created_at": row.created_at, "issued_at": row.issued_at, "expires_at": row.expires_at,
                "is_active": row.is_active, "auto_renew": row.auto_renew, "uuid": row.sub_id,
                "kind": kind, "plan": plan, "last_paid_at": payment.completed_at if payment else None,
                "last_paid_price": payment.price if payment else None,
            })
            tariff = tariffs[plan] if kind == "paid" else fallback if kind == "estimate" else None
            if tariff is None:
                continue
            date, number = row.expires_at, 1
            while date < until:
                renewals.append({
                    "client_id": row.client_id, "tg_id": row.tg_id, "date": date, "number": number,
                    "plan": tariff.plan, "price": tariff.price, "commission": tariff.commission,
                    "estimate": kind == "estimate",
                })
                date, number = date + timedelta(days=period_days(tariff.plan)), number + 1

        renewals.sort(key=lambda r: r["date"])
        return {"from": now, "until": until, "fallback_plan": fallback.plan if fallback else None,
                "subscriptions": subscriptions, "renewals": renewals}

    async def _load(self):
        async with self._db.SessionLocal() as s:
            rows = (await s.execute(
                select(
                    Clients.id.label("client_id"), Clients.tg_id, Clients.email, Clients.created_at,
                    func.coalesce(Clients.panel_username, Clients.tg_id.cast(Clients.panel_username.type))
                    .label("username"),
                    VPNSubscriptions.sub_id, VPNSubscriptions.issued_at, VPNSubscriptions.expires_at,
                    VPNSubscriptions.is_active, VPNSubscriptions.auto_renew,
                ).join(Clients, VPNSubscriptions.uid == Clients.id)
                .order_by(VPNSubscriptions.is_active, VPNSubscriptions.expires_at)
            )).all()

            # Последняя подтверждённая оплата подписки. Подарки не считаем: платил другой человек
            paid = {p.client_id: p for p in (await s.execute(
                select(Payment.client_id, Payment.completed_at, Payment.price,
                       Payment.operation_data["plan"].as_string().label("plan"))
                .distinct(Payment.client_id)
                .where(Payment.operation_type == "subscription", Payment.status == "confirmed",
                       Payment.is_returned.is_(False),
                       func.coalesce(Payment.operation_data["type"].as_string(), "") != "gift")
                .order_by(Payment.client_id, func.coalesce(Payment.completed_at, Payment.issued_at).desc(),
                          Payment.id.desc())
            )).all()}

            bonuses = defaultdict(list)
            for client_id, at, days in (await s.execute(
                select(ReferralReward.referrer_id, func.coalesce(ReferralReward.applied_at, ReferralReward.created_at),
                       ReferralReward.days).where(ReferralReward.status == "applied")
            )).all():
                bonuses[client_id].append((at, days))
            for client_id, at, days in (await s.execute(
                select(PromoRedemption.client_id, func.coalesce(PromoRedemption.used_at, PromoRedemption.created_at),
                       PromoCode.value)
                .join(PromoCode, PromoCode.id == PromoRedemption.promo_id)
                .where(PromoCode.kind == "extend_days", PromoRedemption.status == "used")
            )).all():
                bonuses[client_id].append((at, days))
        return rows, paid, bonuses
