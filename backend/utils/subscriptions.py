from backend.services.interfaces import Subscription, SubscriptionUpdate, SubscriptionPeriod
from dataclasses import fields
from datetime import datetime


def merge_subscription(
    subscription: Subscription,
    update: SubscriptionUpdate,
) -> Subscription:

    for field in fields(update):
        value = getattr(update, field.name)

        if value is not None:
            setattr(subscription, field.name, value)

    return subscription

from datetime import datetime, timezone


def ceil_to_month(old_expires_at: int, new_expires_at: int) -> int:
    old_date = datetime.fromtimestamp(old_expires_at / 1000, tz=timezone.utc)
    new_date = datetime.fromtimestamp(new_expires_at / 1000, tz=timezone.utc)

    if new_date <= old_date:
        return 1

    months = (
        (new_date.year - old_date.year) * 12
        + (new_date.month - old_date.month)
    )

    # Если новая дата не дошла до того же дня/времени,
    # считаем это неполным месяцем и округляем вверх.
    if (
        new_date.day > old_date.day
        or (
            new_date.day == old_date.day
            and new_date.time() >= old_date.time()
        )
    ):
        return months

    return months + 1


def ceil_to_days(old_expires_at: int, new_expires_at: int) -> int:
    old_date = datetime.fromtimestamp(old_expires_at / 1000, tz=timezone.utc)
    new_date = datetime.fromtimestamp(new_expires_at / 1000, tz=timezone.utc)

    if new_date <= old_date:
        return 1

    delta = new_date - old_date
    days = delta.days

    # Если есть остаток времени - добавляем день
    if delta.seconds > 0:
        return days + 1

    return days if days > 0 else 1

def calcNewExpiry(current: int = datetime.now().timestamp()*1000, plan: SubscriptionPeriod = None, expires_at: datetime = None) -> int:
    if expires_at:
        return int(expires_at.timestamp() * 1000)
    elif plan:
        result = int(current + plan.days * 86400000)
        return result
    raise Exception("No expiry date set")


def calcTraffic(traffic_by_sub: int, traffic_extended: int, used_traffic: int, current_total_GB: int = 0):
    current_total_traffic = traffic_by_sub + traffic_extended + current_total_GB
    return current_total_traffic - used_traffic if used_traffic < traffic_by_sub else traffic_extended

def GB_toBytes(gb: float) -> int:
    return int(gb * (2**30))
