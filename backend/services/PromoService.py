"""
Промокоды: сброс трафика, бесплатные дни и скидка на продление.
Создаёт только админ, клиент может активировать каждый код один раз.
"""
import logging
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, UTC

from sqlalchemy import select, update, delete, exists, func, or_
from sqlalchemy.exc import IntegrityError

from backend.services.database_control.models import PromoCode, PromoRedemption, Payment, Clients

RESET_TRAFFIC, EXTEND_DAYS, DISCOUNT = "reset_traffic", "extend_days", "discount"
CODE_PATTERN = re.compile(r"[A-Z0-9_-]{3,32}")
# Без похожих друг на друга 0/O и 1/I/L
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
MAX_DAYS = 3650
MAX_USES = 1_000_000
MSK = timezone(timedelta(hours=3))

ALREADY_USED = "Вы уже использовали этот промокод"
NOT_STACKED = "Не суммируется со скидкой за приглашение: действует большая из двух."
DISABLED_SUB = "Подписка отключена. Напишите в поддержку."
FAILED = "Не получилось применить промокод. Попробуйте позже, код не потрачен."


class PromoError(Exception):
    """Отказ, который показываем человеку. guess - попытка засчитывается в лимит подбора."""

    def __init__(self, message: str, status: int = 409, guess: bool = False) -> None:
        super().__init__(message)
        self.status = status
        self.guess = guess


@dataclass
class PromoDiscount:
    percent: int
    code: str
    redemption_id: int


def days_text(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} день"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"{n} дня"
    return f"{n} дней"


def date_text(value: datetime) -> str:
    return value.astimezone(MSK).strftime("%d.%m.%Y")


def _expired(promo: PromoCode) -> bool:
    return promo.expires_at is not None and promo.expires_at <= datetime.now(UTC)


def _promo_dict(promo: PromoCode, used: int) -> dict:
    return {
        "id": promo.id, "code": promo.code, "kind": promo.kind, "value": promo.value,
        "maxUses": promo.max_uses, "used": used, "expiresAt": promo.expires_at,
        "isActive": promo.is_active, "isExpired": _expired(promo), "createdAt": promo.created_at,
    }


class PromoService:
    def __init__(self, db, sub_service, referrals, tg_bot) -> None:
        self._sessions = db.SessionLocal
        self._sub_service = sub_service
        self._referrals = referrals
        self._tg_bot = tg_bot
        self.logger = logging.getLogger("PromoService")

    # ============================ Админ ============================

    async def create(self, kind: str, value: int, max_uses: int | None, expires_at: datetime | None,
                     code: str | None, created_by: int | None) -> dict:
        if kind == RESET_TRAFFIC:
            value = 0
        elif kind == EXTEND_DAYS and not 1 <= value <= MAX_DAYS:
            raise PromoError(f"Дней должно быть от 1 до {MAX_DAYS}", 400)
        elif kind == DISCOUNT and not 1 <= value <= 99:
            raise PromoError("Скидка должна быть от 1 до 99 процентов", 400)
        elif kind not in (EXTEND_DAYS, DISCOUNT):
            raise PromoError("Неизвестный тип промокода", 400)
        if max_uses is not None and not 1 <= max_uses <= MAX_USES:
            raise PromoError(f"Лимит активаций должен быть от 1 до {MAX_USES}", 400)
        if expires_at is not None:
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)
            if expires_at <= datetime.now(UTC):
                raise PromoError("Срок действия уже прошёл", 400)

        custom = code is not None and code.strip() != ""
        if custom:
            code = code.strip().upper()
            if not CODE_PATTERN.fullmatch(code):
                raise PromoError("Код: от 3 до 32 символов, только латиница, цифры, - и _", 400)

        for _ in range(1 if custom else 5):
            if not custom:
                code = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
            try:
                async with self._sessions() as s:
                    promo = PromoCode(code=code, kind=kind, value=value, max_uses=max_uses,
                                      expires_at=expires_at, created_by=created_by)
                    s.add(promo)
                    await s.commit()
                    return _promo_dict(promo, 0)
            except IntegrityError:
                continue
        raise PromoError("Такой код уже есть", 409)

    async def list_codes(self, page: int, per_page: int) -> tuple[list[dict], int, int]:
        async with self._sessions() as s:
            total = (await s.execute(select(func.count(PromoCode.id)))).scalar_one()
            pages = max(1, -(-total // per_page))
            page = min(page, pages - 1)
            used = select(func.count(PromoRedemption.id)).where(PromoRedemption.promo_id == PromoCode.id) \
                .scalar_subquery()
            rows = (await s.execute(
                select(PromoCode, used).order_by(PromoCode.id.desc()).offset(page * per_page).limit(per_page)
            )).all()
            return [_promo_dict(promo, count) for promo, count in rows], page, pages

    async def details(self, promo_id: int, last: int = 10) -> dict | None:
        async with self._sessions() as s:
            promo = await s.get(PromoCode, promo_id)
            if promo is None:
                return None
            used = (await s.execute(select(func.count(PromoRedemption.id))
                                    .where(PromoRedemption.promo_id == promo_id))).scalar_one()
            rows = (await s.execute(
                select(PromoRedemption, Clients.tg_id)
                .join(Clients, Clients.id == PromoRedemption.client_id)
                .where(PromoRedemption.promo_id == promo_id)
                .order_by(PromoRedemption.id.desc()).limit(last)
            )).all()
            return {**_promo_dict(promo, used), "redemptions": [
                {"clientId": r.client_id, "tgId": tg_id, "status": r.status, "createdAt": r.created_at}
                for r, tg_id in rows
            ]}

    async def set_active(self, promo_id: int, active: bool) -> dict | None:
        async with self._sessions() as s:
            await s.execute(update(PromoCode).where(PromoCode.id == promo_id).values(is_active=active))
            await s.commit()
        return await self.details(promo_id)

    # ============================ Клиент ============================

    async def redeem(self, client_id: int, code: str) -> dict:
        """Активирует код. Возвращает тип и текст для человека, отказ - PromoError."""
        code = code.strip().upper()
        if not CODE_PATTERN.fullmatch(code):
            raise PromoError("Такого промокода нет", 404, guess=True)
        sub = await self._sub_service.get(client_id=client_id)

        redemption_id, kind, value, expires_at = await self._claim(client_id, code, sub)
        if kind == DISCOUNT:
            return {"kind": kind, "message": await self._discount_message(client_id, redemption_id, value, expires_at)}

        try:
            if kind == RESET_TRAFFIC:
                await self._sub_service.reset_traffic(client_id)
                message = "Промокод принят: лимит трафика сброшен."
            else:
                if not await self._sub_service.grant_bonus_days(client_id, value):
                    raise PromoError(DISABLED_SUB)
                after = await self._sub_service.get(client_id=client_id)
                done = "подписка оформлена на" if sub is None else "подписка продлена на"
                message = f"Промокод принят: {done} {days_text(value)}. Действует до {date_text(after.expireAt)}."
        except PromoError:
            await self._release(redemption_id)
            raise
        except Exception:
            self.logger.exception(f"Промокод {code} не применён, client_id={client_id}")
            await self._release(redemption_id)
            raise PromoError(FAILED)

        async with self._sessions() as s:
            await s.execute(update(PromoRedemption).where(PromoRedemption.id == redemption_id)
                            .values(status="used", used_at=datetime.now(UTC)))
            await s.commit()
        return {"kind": kind, "message": message}

    async def _claim(self, client_id: int, code: str, sub) -> tuple[int, str, int, datetime | None]:
        """Проверяет код и занимает активацию одной транзакцией."""
        try:
            async with self._sessions() as s:
                # Блокировка строки кода: одновременные активации не превысят лимит
                promo = (await s.execute(
                    select(PromoCode).where(PromoCode.code == code).with_for_update()
                )).scalar_one_or_none()
                if promo is None:
                    raise PromoError("Такого промокода нет", 404, guess=True)
                mine = (await s.execute(select(PromoRedemption.id).where(
                    PromoRedemption.promo_id == promo.id, PromoRedemption.client_id == client_id
                ))).scalar_one_or_none()
                if mine is not None:
                    raise PromoError(ALREADY_USED, guess=True)
                if not promo.is_active or _expired(promo):
                    raise PromoError("Промокод больше не действует", guess=True)
                if promo.max_uses is not None:
                    used = (await s.execute(select(func.count(PromoRedemption.id))
                                            .where(PromoRedemption.promo_id == promo.id))).scalar_one()
                    if used >= promo.max_uses:
                        raise PromoError("Активации этого промокода закончились", guess=True)
                await self._check_subscription(s, client_id, promo.kind, sub)

                redemption = PromoRedemption(promo_id=promo.id, client_id=client_id,
                                             status="active" if promo.kind == DISCOUNT else "applying")
                s.add(redemption)
                await s.commit()
                return redemption.id, promo.kind, promo.value, promo.expires_at
        except IntegrityError:
            raise PromoError(ALREADY_USED)

    @staticmethod
    async def _check_subscription(s, client_id: int, kind: str, sub) -> None:
        """Подходит ли код к подписке клиента. Отказ здесь код не тратит."""
        if kind == DISCOUNT:
            # Только продление: подписка есть сейчас или когда-то оплачивалась
            paid = (await s.execute(select(exists().where(
                Payment.client_id == client_id, Payment.operation_type == "subscription",
                Payment.completed_at.is_not(None),
                func.coalesce(Payment.operation_data["type"].as_string(), "") != "gift",
            )))).scalar()
            if sub is None and not paid:
                raise PromoError("Скидка действует только на продление. "
                                 "Сначала оформите подписку, потом введите код.")
            return
        if sub is not None and not sub.isActive:
            raise PromoError(DISABLED_SUB)
        if kind == RESET_TRAFFIC:
            if sub is None:
                raise PromoError("Сбрасывать нечего: у вас пока нет подписки.")
            if sub.expireAt <= datetime.now(UTC):
                raise PromoError("Подписка закончилась. Сначала продлите её, потом введите код.")

    async def _release(self, redemption_id: int) -> None:
        async with self._sessions() as s:
            await s.execute(delete(PromoRedemption).where(PromoRedemption.id == redemption_id))
            await s.commit()

    async def _discount_message(self, client_id: int, redemption_id: int, value: int,
                                expires_at: datetime | None) -> str:
        lines = [f"Промокод принят: скидка {value}% на продление подписки. "
                 f"Применится при следующей оплате.", NOT_STACKED]
        if expires_at is not None:
            lines.append(f"Оплатить со скидкой нужно до {date_text(expires_at)} включительно.")
        referral = await self._referrals.discount_for(client_id)
        best = await self.best_discount(client_id)
        if referral >= value:
            lines.append(f"Сейчас у вас действует скидка за приглашение {referral}%, она не меньше, "
                         f"поэтому промокод сохранится на следующее продление.")
        elif best is not None and best.redemption_id != redemption_id:
            lines.append(f"У вас уже есть промокод на {best.percent}%: сначала сработает он, этот останется на потом.")
        return "\n".join(lines)

    # ============================ Скидка в оплате ============================

    async def best_discount(self, client_id: int) -> PromoDiscount | None:
        """Самая большая из активированных и ещё действующих скидок по промокодам."""
        async with self._sessions() as s:
            row = (await s.execute(
                select(PromoCode.value, PromoCode.code, PromoRedemption.id)
                .join(PromoRedemption, PromoRedemption.promo_id == PromoCode.id)
                .where(
                    PromoRedemption.client_id == client_id, PromoRedemption.status == "active",
                    PromoCode.kind == DISCOUNT, PromoCode.is_active.is_(True),
                    or_(PromoCode.expires_at.is_(None), PromoCode.expires_at > datetime.now(UTC)),
                )
                .order_by(PromoCode.value.desc(), PromoCode.expires_at.asc().nulls_last(), PromoRedemption.id)
                .limit(1)
            )).first()
            return PromoDiscount(*row) if row else None

    async def consume(self, transaction_id: str) -> None:
        """Отмечает скидку потраченной этим платежом. Повторный вызов ничего не делает."""
        async with self._sessions() as s:
            payment = (await s.execute(
                select(Payment).where(Payment.transaction_id == transaction_id)
            )).scalar_one_or_none()
            if payment is None or payment.status != "confirmed" or payment.operation_type != "subscription":
                return
            redemption_id = (payment.operation_data or {}).get("promo_redemption")
            if not redemption_id:
                return
            mine = (PromoRedemption.id == redemption_id, PromoRedemption.client_id == payment.client_id)
            claimed = (await s.execute(
                update(PromoRedemption).where(*mine, PromoRedemption.status == "active")
                .values(status="used", used_at=datetime.now(UTC), payment_id=payment.id)
                .returning(PromoRedemption.id)
            )).scalar_one_or_none()
            await s.commit()
            if claimed is not None:
                return
            repeat = (await s.execute(
                select(PromoCode.code)
                .join(PromoRedemption, PromoRedemption.promo_id == PromoCode.id)
                .where(*mine, PromoRedemption.status == "used", PromoRedemption.payment_id != payment.id)
            )).scalar_one_or_none()
        if repeat is not None:
            await self._tg_bot.admin_notify(
                f"Повторная оплата со скидкой по промокоду {repeat}: клиент #{payment.client_id}, "
                f"платёж #{payment.id}. Подписка выдана как обычно.")
