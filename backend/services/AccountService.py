"""Личный кабинет: вход, сессии, привязка email и Telegram, пробный период."""
import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, UTC

from sqlalchemy import select, update, delete, exists, func
from sqlalchemy.exc import IntegrityError

from backend.services import passwords

from backend.services.database_control.models import (
    Clients, VPNSubscriptions, Payment, ReferralReward, WebSession, LoginCode, PromoRedemption,
)
from backend.services.interfaces import SubscriptionPeriod

SESSION_TTL = timedelta(days=30)
EMAIL_CODE_TTL = timedelta(minutes=10)
BOT_LINK_TTL = timedelta(minutes=5)
EMAIL_CODE_ATTEMPTS = 5
EMAIL_CODES_PER_HOUR = 5
PASSWORD_ATTEMPTS = 10
PASSWORD_LOCK = timedelta(minutes=15)


class AccountConflict(Exception):
    """Аккаунты нельзя объединить автоматически."""


class TooManyRequests(Exception):
    pass


class WrongPassword(Exception):
    pass


class AccountService:
    def __init__(self, db, sub_service, tg_bot, secret: str) -> None:
        self._sessions = db.SessionLocal
        self._db = db
        self._sub_service = sub_service
        self._tg_bot = tg_bot
        self._secret = secret.encode()
        self.logger = logging.getLogger("AccountService")

    def _hash(self, *parts: str) -> str:
        return hmac.new(self._secret, "|".join(parts).encode(), hashlib.sha256).hexdigest()

    # ============================ Сессии ============================

    async def create_session(self, client_id: int) -> str:
        token = secrets.token_urlsafe(32)
        now = datetime.now(UTC)
        async with self._sessions() as s:
            await s.execute(delete(WebSession).where(WebSession.expires_at < now))
            s.add(WebSession(token_hash=self._hash("session", token), client_id=client_id,
                             expires_at=now + SESSION_TTL))
            await s.commit()
        return token

    async def get_session(self, token: str) -> int | None:
        async with self._sessions() as s:
            return (await s.execute(select(WebSession.client_id).where(
                WebSession.token_hash == self._hash("session", token),
                WebSession.expires_at > datetime.now(UTC),
            ))).scalar_one_or_none()

    async def drop_session(self, token: str) -> None:
        async with self._sessions() as s:
            await s.execute(delete(WebSession).where(WebSession.token_hash == self._hash("session", token)))
            await s.commit()

    # ============================ Email ============================

    async def start_email(self, email: str, client_id: int | None) -> str:
        """Выдаёт код для письма. client_id задан, когда почту привязывают к аккаунту."""
        now = datetime.now(UTC)
        code = f"{secrets.randbelow(10 ** 6):06d}"
        async with self._sessions() as s:
            await s.execute(delete(LoginCode).where(LoginCode.created_at < now - timedelta(days=1)))
            count, last = (await s.execute(
                select(func.count(LoginCode.id), func.max(LoginCode.created_at)).where(
                    LoginCode.kind == "email", LoginCode.email == email,
                    LoginCode.created_at > now - timedelta(hours=1),
                )
            )).one()
            if count >= EMAIL_CODES_PER_HOUR or (last and now - last < timedelta(minutes=1)):
                await s.commit()
                raise TooManyRequests()
            s.add(LoginCode(kind="email", email=email, client_id=client_id,
                            code_hash=self._hash("email", email, code),
                            created_at=now, expires_at=now + EMAIL_CODE_TTL))
            await s.commit()
        return code

    async def _check_email_code(self, email: str, code: str, client_id: int | None) -> bool:
        now = datetime.now(UTC)
        async with self._sessions() as s:
            row = (await s.execute(
                select(LoginCode).where(
                    LoginCode.kind == "email", LoginCode.email == email,
                    LoginCode.client_id == client_id if client_id is not None else LoginCode.client_id.is_(None),
                ).order_by(LoginCode.created_at.desc()).limit(1).with_for_update()
            )).scalar_one_or_none()
            if row is None or row.used_at is not None or row.expires_at < now or row.attempts >= EMAIL_CODE_ATTEMPTS:
                return False
            row.attempts += 1
            ok = hmac.compare_digest(row.code_hash, self._hash("email", email, code))
            if ok:
                row.used_at = now
            await s.commit()
            return ok

    async def verify_email(self, email: str, code: str, client_id: int | None) -> int | None:
        """Возвращает id клиента (при привязке он может смениться) или None, если код неверный."""
        if not await self._check_email_code(email, code, client_id):
            return None
        async with self._sessions() as s:
            owner = (await s.execute(select(Clients.id).where(Clients.email == email))).scalar_one_or_none()

        if owner is not None:
            await self._claim_email(owner)

        if client_id is None:
            if owner is not None:
                return owner
            async with self._sessions() as s:
                client = Clients(email=email, email_verified=True, created_at=datetime.now(UTC))
                s.add(client)
                await s.flush()
                client.panel_username = f"web_{client.id}"
                await s.commit()
                return client.id

        if owner == client_id:
            return client_id
        if owner is not None:
            return await self.merge(client_id, owner)
        async with self._sessions() as s:
            client = await s.get(Clients, client_id)
            if client.email is not None:
                raise AccountConflict("К аккаунту уже привязана другая почта")
            client.email, client.email_verified = email, True
            await s.commit()
        return client_id

    async def _claim_email(self, client_id: int) -> None:
        """
        Почту подтвердили письмом впервые. Пароль мог задать посторонний, указавший чужой
        адрес, поэтому пароль и открытые сессии сбрасываются.
        """
        async with self._sessions() as s:
            client = await s.get(Clients, client_id)
            if client.email_verified:
                return
            client.email_verified, client.password_hash = True, None
            await s.execute(delete(WebSession).where(WebSession.client_id == client_id))
            await s.commit()

    # ============================ Пароль ============================

    async def register(self, email: str, password: str) -> int | None:
        """None - адрес уже занят."""
        password_hash = await passwords.make_hash(password)
        try:
            async with self._sessions() as s:
                client = Clients(email=email, password_hash=password_hash, created_at=datetime.now(UTC))
                s.add(client)
                await s.flush()
                client.panel_username = f"web_{client.id}"
                await s.commit()
                return client.id
        except IntegrityError:
            return None

    async def login(self, email: str, password: str) -> int:
        now = datetime.now(UTC)
        async with self._sessions() as s:
            client = (await s.execute(select(Clients).where(Clients.email == email))).scalar_one_or_none()
            if client is not None and client.locked_until and client.locked_until > now:
                raise TooManyRequests()
            # Счётчик растёт до проверки и одним запросом, чтобы параллельные попытки не обошли лимит
            if client is not None:
                attempts = (await s.execute(
                    update(Clients).where(Clients.id == client.id)
                    .values(failed_logins=Clients.failed_logins + 1).returning(Clients.failed_logins)
                    .execution_options(synchronize_session=False)
                )).scalar_one()
                if attempts >= PASSWORD_ATTEMPTS:
                    await s.execute(update(Clients).where(Clients.id == client.id)
                                    .values(failed_logins=0, locked_until=now + PASSWORD_LOCK)
                                    .execution_options(synchronize_session=False))
            await s.commit()
        if not await passwords.check(password, client.password_hash if client else None):
            raise WrongPassword()
        async with self._sessions() as s:
            await s.execute(update(Clients).where(Clients.id == client.id).values(failed_logins=0, locked_until=None))
            await s.commit()
        return client.id

    async def set_password(self, client_id: int, password: str, email: str | None,
                           old_password: str | None) -> int:
        """
        Задаёт пароль (и почту, если её ещё нет) вошедшему клиенту. Возвращает id клиента:
        при объединении аккаунтов он может смениться.
        """
        async with self._sessions() as s:
            client = await s.get(Clients, client_id)
            owner = None
            if client.email is None:
                if email is None:
                    raise AccountConflict("Укажите email")
                owner = (await s.execute(select(Clients.id).where(Clients.email == email))).scalar_one_or_none()

        if owner is not None:
            # Аккаунт с этой почтой уже есть: объединяем, только если человек знает его пароль
            await self.login(email, password)
            return await self.merge(client_id, owner)

        # Без Telegram восстановить доступ нечем, поэтому требуем старый пароль.
        # С Telegram можно задать новый: так восстанавливают забытый.
        if client.password_hash and client.tg_id is None:
            await self.login(client.email, old_password or "")

        password_hash = await passwords.make_hash(password)
        try:
            async with self._sessions() as s:
                values = {"password_hash": password_hash, "failed_logins": 0, "locked_until": None}
                if client.email is None:
                    values["email"] = email
                await s.execute(update(Clients).where(Clients.id == client_id).values(**values))
                await s.commit()
        except IntegrityError:
            raise AccountConflict("Эта почта уже занята")
        return client_id

    async def change_email(self, client_id: int, email: str, password: str | None) -> None:
        """Меняет почту для входа. Письмом адрес не подтверждаем, поэтому он считается непроверенным."""
        async with self._sessions() as s:
            client = await s.get(Clients, client_id)
        if client.email is None:
            raise AccountConflict("Сначала задайте почту и пароль")
        # Пароль проверяем первым: без него нельзя узнать, занят ли чужой адрес
        if client.password_hash:
            await self.login(client.email, password or "")
        if client.email == email:
            raise AccountConflict("Это и есть ваша текущая почта")
        try:
            async with self._sessions() as s:
                await s.execute(update(Clients).where(Clients.id == client_id)
                                .values(email=email, email_verified=False))
                await s.commit()
        except IntegrityError:
            raise AccountConflict("Эта почта уже занята другим аккаунтом")

    async def drop_other_sessions(self, client_id: int, keep_token: str) -> None:
        async with self._sessions() as s:
            await s.execute(delete(WebSession).where(
                WebSession.client_id == client_id, WebSession.token_hash != self._hash("session", keep_token)))
            await s.commit()

    async def has_password(self, client_id: int) -> bool:
        async with self._sessions() as s:
            return (await s.get(Clients, client_id)).password_hash is not None

    # ============================ Telegram ============================

    async def telegram_auth(self, tg_id: int, client_id: int | None) -> int:
        """Вход (client_id не задан) или привязка Telegram к аккаунту."""
        async with self._sessions() as s:
            owner = (await s.execute(select(Clients.id).where(Clients.tg_id == tg_id))).scalar_one_or_none()

        if client_id is None:
            return owner if owner is not None else await self._db.add_client(tg_id=tg_id)
        if owner == client_id:
            return client_id
        if owner is not None:
            result = await self.merge(client_id, owner)
        else:
            async with self._sessions() as s:
                client = await s.get(Clients, client_id)
                if client.tg_id is not None:
                    raise AccountConflict("К аккаунту уже привязан другой Telegram")
                client.tg_id = tg_id
                await s.commit()
            result = client_id
        await self._sub_service.set_panel_telegram(result)
        return result

    async def create_bot_link(self, tg_id: int) -> str:
        client_id = await self._db.add_client(tg_id=tg_id)
        token = secrets.token_urlsafe(32)
        now = datetime.now(UTC)
        async with self._sessions() as s:
            s.add(LoginCode(kind="bot", client_id=client_id, code_hash=self._hash("bot", token),
                            created_at=now, expires_at=now + BOT_LINK_TTL))
            await s.commit()
        return token

    async def consume_bot_link(self, token: str) -> int | None:
        now = datetime.now(UTC)
        async with self._sessions() as s:
            client_id = (await s.execute(
                update(LoginCode).where(
                    LoginCode.kind == "bot", LoginCode.code_hash == self._hash("bot", token),
                    LoginCode.used_at.is_(None), LoginCode.expires_at > now,
                ).values(used_at=now).returning(LoginCode.client_id)
            )).scalar_one_or_none()
            await s.commit()
            return client_id

    # ============================ Объединение ============================

    @staticmethod
    async def _has_data(s, client: Clients) -> bool:
        """Есть ли у аккаунта то, что нельзя молча перенести. Неоплаченные ссылки не считаются."""
        checks = (
            exists().where(VPNSubscriptions.uid == client.id),
            exists().where(Payment.client_id == client.id, Payment.status != "pending"),
            exists().where((ReferralReward.referrer_id == client.id) | (ReferralReward.referred_id == client.id)),
        )
        if client.trial_used_at is not None:
            return True
        for check in checks:
            if (await s.execute(select(check))).scalar():
                return True
        return False

    async def merge(self, current_id: int, other_id: int) -> int:
        """
        Объединяет два аккаунта, если хотя бы один пуст. Вызывать только когда
        человек доказал, что владеет обоими. Возвращает id оставшегося.
        """
        try:
            async with self._sessions() as s:
                rows = (await s.execute(
                    select(Clients).where(Clients.id.in_([current_id, other_id]))
                    .order_by(Clients.id).with_for_update()
                )).scalars().all()
                by_id = {c.id: c for c in rows}
                a, b = by_id[current_id], by_id[other_id]
                if a.tg_id and b.tg_id and a.tg_id != b.tg_id:
                    raise AccountConflict("У этих аккаунтов разные Telegram")
                if a.email and b.email and a.email != b.email:
                    raise AccountConflict("У этих аккаунтов разные почты")
                a_data, b_data = await self._has_data(s, a), await self._has_data(s, b)
                if a_data and b_data:
                    raise AccountConflict("Подписка или платежи есть в обоих аккаунтах. "
                                          "Мы сообщили администратору, он объединит их вручную.")
                keep, drop = (a, b) if a_data or (not b_data and a.tg_id) else (b, a)

                tg_id, email = keep.tg_id or drop.tg_id, keep.email or drop.email
                with_email = keep if keep.email else drop
                password_hash, email_verified = with_email.password_hash, with_email.email_verified
                keep_has_sub = (await s.execute(select(exists().where(VPNSubscriptions.uid == keep.id)))).scalar()
                keep_paid = (await s.execute(select(exists().where(
                    Payment.client_id == keep.id, Payment.status != "pending")))).scalar()
                referrer_id = keep.referrer_id
                if referrer_id == drop.id:
                    referrer_id = None
                elif referrer_id is None and not keep_paid and drop.referrer_id != keep.id:
                    referrer_id = drop.referrer_id
                trial_used_at = keep.trial_used_at or drop.trial_used_at
                drop_id, keep_id = drop.id, keep.id

                await s.execute(update(Payment).where(Payment.client_id == drop_id).values(client_id=keep_id))
                await s.execute(update(WebSession).where(WebSession.client_id == drop_id).values(client_id=keep_id))
                # Активации переезжают вместе с аккаунтом, чтобы код нельзя было применить повторно.
                # Дубль (код активирован на обоих) удалится вместе со вторым аккаунтом.
                await s.execute(update(PromoRedemption).where(
                    PromoRedemption.client_id == drop_id,
                    PromoRedemption.promo_id.not_in(
                        select(PromoRedemption.promo_id).where(PromoRedemption.client_id == keep_id)),
                ).values(client_id=keep_id))
                await s.execute(update(Clients).where(Clients.referrer_id == drop_id, Clients.id != keep_id)
                                .values(referrer_id=keep_id))
                await s.execute(delete(Clients).where(Clients.id == drop_id))

                keep.tg_id, keep.email, keep.referrer_id, keep.trial_used_at = tg_id, email, referrer_id, trial_used_at
                keep.password_hash, keep.email_verified = password_hash, email_verified
                if not keep_has_sub and tg_id is not None:
                    keep.panel_username = str(tg_id)
                await s.commit()
                self.logger.info(f"Аккаунт {drop_id} объединён с {keep_id}")
                return keep_id
        except AccountConflict as e:
            await self._tg_bot.admin_notify(
                f"Не удалось объединить аккаунты клиентов #{current_id} и #{other_id}: {e}")
            raise

    # ============================ Пробный период ============================

    @staticmethod
    def _trial_conditions(client_id: int):
        return (
            Clients.id == client_id,
            Clients.tg_id.is_not(None),
            Clients.trial_used_at.is_(None),
            ~exists().where(VPNSubscriptions.uid == client_id),
            ~exists().where(Payment.client_id == client_id, Payment.status == "confirmed"),
        )

    async def trial_state(self, client_id: int) -> str:
        """available | need_telegram | used"""
        async with self._sessions() as s:
            conditions = self._trial_conditions(client_id)
            if (await s.execute(select(Clients.id).where(*conditions))).scalar_one_or_none():
                return "available"
            client = await s.get(Clients, client_id)
            if client.tg_id is None:
                rest = (conditions[0], *conditions[2:])
                if (await s.execute(select(Clients.id).where(*rest))).scalar_one_or_none():
                    return "need_telegram"
            return "used"

    async def activate_trial(self, client_id: int):
        """Пробный период выдаётся один раз и только с привязанным Telegram. None - нельзя."""
        async with self._sessions() as s:
            # Отметка и проверка одним запросом, чтобы два клика не дали двойной срок
            claimed = (await s.execute(
                update(Clients).where(*self._trial_conditions(client_id))
                .values(trial_used_at=datetime.now(UTC)).returning(Clients.id)
                .execution_options(synchronize_session=False)
            )).scalar_one_or_none()
            await s.commit()
        if claimed is None:
            return None
        try:
            return await self._sub_service.create_or_renew(
                client_id=client_id, expires_at=None, period=SubscriptionPeriod.DAYS_3, auto_renew=False)
        except Exception:
            async with self._sessions() as s:
                await s.execute(update(Clients).where(Clients.id == client_id).values(trial_used_at=None))
                await s.commit()
            raise
