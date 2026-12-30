"""API для личного кабинета и входа. Вызывают только наши сервисы."""
import logging
import re
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Query, Depends
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
import hmac
import os

from backend.api.resolve import account_by_id, account_by_tg
from backend.api.reissue import reissue
from backend.api.webapp import webapp_user
from backend.services.AccountService import AccountService, AccountConflict, TooManyRequests, WrongPassword

logger = logging.getLogger("Accounts Router")
api_key = APIKeyHeader(name="X-Secret-Token")


def verify_internal(token: str = Depends(api_key)):
    """Здесь выдаются сессии, поэтому без заданного секрета не отвечаем никому."""
    expected = os.getenv("BACKEND_X_SECRET_KEY")
    if not expected or not hmac.compare_digest(token.encode(), expected.encode()):
        raise HTTPException(status_code=401)


router = APIRouter(tags=["Accounts"], dependencies=[Depends(verify_internal)])


class EmailStart(BaseModel):
    email: str
    client_id: Optional[int] = None


class EmailVerify(EmailStart):
    code: str


class Password(BaseModel):
    email: str
    password: str = Field(max_length=128)


class PasswordSet(BaseModel):
    client_id: int
    token: str  # текущая сессия: остальные после смены пароля закрываются
    password: str = Field(max_length=128)
    email: Optional[str] = None
    old_password: Optional[str] = Field(default=None, max_length=128)


class EmailChange(BaseModel):
    client_id: int
    token: str  # текущая сессия: остальные после смены почты закрываются
    email: str
    password: Optional[str] = Field(default=None, max_length=128)


class TelegramAuth(BaseModel):
    tg_id: int
    client_id: Optional[int] = None


class WebAppAuth(BaseModel):
    init_data: str = Field(max_length=8192)
    token: Optional[str] = None  # прошлая сессия Mini App: если она этого же клиента, новую не создаём


class Token(BaseModel):
    token: str


class TgId(BaseModel):
    tg_id: int


class Hwid(BaseModel):
    hwid: str


def service(request: Request) -> AccountService:
    return request.app.state.accounts


def normalize_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[^@\s,;<>\"]+", email):
        raise HTTPException(status_code=422, detail="Некорректный email")
    return email


async def signed_in(request: Request, client_id: int) -> dict:
    return {"client_id": client_id, "token": await service(request).create_session(client_id)}


@router.post("/auth/email/start")
async def email_start(data: EmailStart, request: Request):
    email = normalize_email(data.email)
    try:
        return {"email": email, "code": await service(request).start_email(email, data.client_id)}
    except TooManyRequests:
        raise HTTPException(status_code=429, detail="Слишком часто. Попробуйте позже.")


@router.post("/auth/email/verify")
async def email_verify(data: EmailVerify, request: Request):
    try:
        client_id = await service(request).verify_email(normalize_email(data.email), data.code.strip(), data.client_id)
    except AccountConflict as e:
        raise HTTPException(status_code=409, detail=str(e))
    if client_id is None:
        raise HTTPException(status_code=400, detail="Неверный или просроченный код")
    # При привязке сессия уже есть (она переезжает вместе с аккаунтом)
    return {"client_id": client_id} if data.client_id is not None else await signed_in(request, client_id)


def check_new_password(password: str) -> None:
    if len(password) < 8:
        raise HTTPException(status_code=422, detail="Пароль должен быть не короче 8 символов")


@router.post("/auth/password/register")
async def register(data: Password, request: Request):
    email = normalize_email(data.email)
    check_new_password(data.password)
    client_id = await service(request).register(email, data.password)
    if client_id is None:
        raise HTTPException(status_code=409, detail="Эта почта уже зарегистрирована. Войдите с паролем.")
    return await signed_in(request, client_id)


@router.post("/auth/password/login")
async def password_login(data: Password, request: Request):
    try:
        client_id = await service(request).login(normalize_email(data.email), data.password)
    except TooManyRequests:
        raise HTTPException(status_code=429, detail="Слишком много попыток. Подождите 15 минут.")
    except WrongPassword:
        raise HTTPException(status_code=400, detail="Неверный email или пароль")
    return await signed_in(request, client_id)


@router.post("/auth/password/set")
async def password_set(data: PasswordSet, request: Request):
    check_new_password(data.password)
    email = normalize_email(data.email) if data.email else None
    try:
        client_id = await service(request).set_password(data.client_id, data.password, email, data.old_password)
    except TooManyRequests:
        raise HTTPException(status_code=429, detail="Слишком много попыток. Подождите 15 минут.")
    except WrongPassword:
        detail = "Эта почта уже зарегистрирована. Введите пароль того аккаунта." if email and not data.old_password \
            else "Неверный текущий пароль"
        raise HTTPException(status_code=400, detail=detail)
    except AccountConflict as e:
        raise HTTPException(status_code=409, detail=str(e))
    await service(request).drop_other_sessions(client_id, data.token)
    return {"client_id": client_id}


@router.post("/auth/email/change")
async def email_change(data: EmailChange, request: Request):
    try:
        await service(request).change_email(data.client_id, normalize_email(data.email), data.password)
    except TooManyRequests:
        raise HTTPException(status_code=429, detail="Слишком много попыток. Подождите 15 минут.")
    except WrongPassword:
        raise HTTPException(status_code=400, detail="Неверный пароль")
    except AccountConflict as e:
        raise HTTPException(status_code=409, detail=str(e))
    await service(request).drop_other_sessions(data.client_id, data.token)
    return {"status": "ok"}


def check_blacklist(request: Request, tg_id: int) -> None:
    blacklist = request.app.state.blacklist
    if blacklist.blocked(tg_id):
        blacklist.notify(tg_id, "пытался войти на сайт через Telegram")
        raise HTTPException(status_code=403, detail="Доступ к сервису ограничен")


@router.post("/auth/webapp")
async def webapp_auth(data: WebAppAuth, request: Request):
    """Вход из Telegram Mini App. Подпись проверяем здесь: токен бота есть только на этом сервере."""
    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        logger.error("BOT_TOKEN не задан: вход из Mini App не работает")
        raise HTTPException(status_code=503, detail="Вход из Telegram временно недоступен")
    tg_id = webapp_user(data.init_data, bot_token)
    if tg_id is None:
        raise HTTPException(status_code=401, detail="Bad init data")
    check_blacklist(request, tg_id)
    client_id = await service(request).telegram_auth(tg_id, None)
    if data.token and await service(request).get_session(data.token) == client_id:
        return {"client_id": client_id, "token": data.token}
    return await signed_in(request, client_id)


@router.post("/auth/telegram")
async def telegram_auth(data: TelegramAuth, request: Request):
    check_blacklist(request, data.tg_id)
    try:
        client_id = await service(request).telegram_auth(data.tg_id, data.client_id)
    except AccountConflict as e:
        raise HTTPException(status_code=409, detail=str(e))
    return {"client_id": client_id} if data.client_id is not None else await signed_in(request, client_id)


@router.post("/auth/bot-link")
async def bot_link(data: TgId, request: Request):
    return {"token": await service(request).create_bot_link(data.tg_id)}


@router.post("/auth/bot-link/consume")
async def bot_link_consume(data: Token, request: Request):
    client_id = await service(request).consume_bot_link(data.token)
    if client_id is None:
        raise HTTPException(status_code=400, detail="Ссылка уже использована или устарела")
    return await signed_in(request, client_id)


@router.post("/auth/session")
async def session(data: Token, request: Request):
    client_id = await service(request).get_session(data.token)
    if client_id is None:
        raise HTTPException(status_code=401, detail="No session")
    # Все запросы кабинета проходят здесь. Клиентов без Telegram список не касается
    account = await request.app.state.db.get_account(client_id=client_id)
    blacklist = request.app.state.blacklist
    if account and blacklist.blocked(account.tgId):
        blacklist.notify(account.tgId, "открыл личный кабинет")
        raise HTTPException(status_code=403, detail="Доступ к сервису ограничен")
    return {"client_id": client_id}


@router.post("/auth/logout")
async def logout(data: Token, request: Request):
    await service(request).drop_session(data.token)
    return {"status": "ok"}


@router.get("/accounts/{client_id}")
async def overview(client_id: int, request: Request):
    account = await account_by_id(request, client_id)
    sub_service = request.app.state.sub_service
    sub = await sub_service.with_url(await sub_service.get(client_id=client_id))
    return {
        "clientId": client_id, "tgId": account.tgId, "email": account.email,
        "subscription": None if sub is None else
        {"url": sub.url, "expireAt": sub.expireAt, "isActive": sub.isActive},
        "trial": await service(request).trial_state(client_id),
        "hasPassword": await service(request).has_password(client_id),
    }


async def _activate(request: Request, client_id: int):
    sub = await service(request).activate_trial(client_id)
    if sub is None:
        raise HTTPException(status_code=409, detail="Пробный период недоступен")
    return await request.app.state.sub_service.with_url(sub)


@router.post("/accounts/{client_id}/trial")
async def trial(client_id: int, request: Request):
    account = await account_by_id(request, client_id)
    sub = await _activate(request, client_id)
    who = account.tgId if account.tgId is not None else f"#{client_id}"
    await request.app.state.tg_bot.admin_notify(f"Пробная подписка клиента {who} активирована (кабинет)")
    return sub


@router.post("/accounts/by-tg/{tg_id}/trial")
async def trial_by_tg(tg_id: int, request: Request):
    account = await account_by_tg(request, tg_id, create=True)
    return await _activate(request, account.clientId)


@router.post("/accounts/{client_id}/reissue")
async def reissue_link(client_id: int, request: Request):
    return await reissue(request, await account_by_id(request, client_id), by_admin=False)


@router.post("/accounts/{client_id}/reset-traffic")
async def reset_traffic(client_id: int, request: Request):
    await request.app.state.sub_service.reset_traffic(client_id)
    return {"status": "ok"}


@router.get("/accounts/{client_id}/devices")
async def devices(client_id: int, request: Request):
    account = await account_by_id(request, client_id)
    sub_service = request.app.state.sub_service
    if await sub_service.get(client_id=client_id) is None:
        return {"total": 0, "devices": []}
    return await sub_service.get_devices(username=account.panelUsername)


@router.delete("/accounts/{client_id}/devices")
async def revoke_device(client_id: int, data: Hwid, request: Request):
    account = await account_by_id(request, client_id)
    return await request.app.state.sub_service.revoke_device(username=account.panelUsername, hwid=data.hwid)


@router.get("/accounts/{client_id}/payments")
async def payments(client_id: int, request: Request, page: int = Query(0, ge=0), per_page: int = Query(6, ge=1, le=20)):
    items, page, pages = await request.app.state.db.get_client_payments(client_id=client_id, page=page, per_page=per_page)
    return {"items": items, "page": page, "pages": pages}


@router.get("/accounts/{client_id}/referrals")
async def referrals(client_id: int, request: Request):
    await account_by_id(request, client_id)
    return await request.app.state.referrals.get_stats(client_id)
