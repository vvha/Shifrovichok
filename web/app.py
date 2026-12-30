"""
Личный кабинет. Браузер общается только с этим сервисом: он держит сессию в HttpOnly cookie
и сам подставляет client_id, поэтому чужие данные подменой запроса не получить.
"""
import base64
import hashlib
import hmac
import json
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response, HTTPException, Depends
from fastapi.responses import FileResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Literal, Optional

from .config import Config
from .mail import send_code
from .telegram import TelegramLogin

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s: %(message)s")
logger = logging.getLogger("web")

config = Config()
telegram = TelegramLogin(config)
SESSION_COOKIE, OIDC_COOKIE = "session", "tg_oidc"
# У Mini App своя сессия: в Telegram может быть другой аккаунт, чем в браузере
WEBAPP_COOKIE = "tg_session"
SECURE = config.WEB_URL.startswith("https://")
DIST = Path(__file__).parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http = httpx.AsyncClient(timeout=30)
    yield
    await app.state.http.aclose()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    # Свой заголовок нельзя отправить с чужого сайта без разрешения CORS - защита от CSRF
    if request.method not in ("GET", "HEAD") and request.headers.get("x-cabinet") != "1":
        return JSONResponse({"detail": "Forbidden"}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        # Веб-версия Telegram открывает Mini App во фрейме, остальным сайтам нельзя
        "frame-ancestors https://web.telegram.org")
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


# Ограничение по IP. Лимиты по адресу почты и попыткам кода проверяет ещё и бэкенд.
_hits: defaultdict[str, deque] = defaultdict(deque)


def limit(request: Request, bucket: str, count: int, window: int = 3600) -> None:
    ip = request.headers.get("x-real-ip") or (request.client.host if request.client else "?")
    hits, now = _hits[f"{bucket}:{ip}"], time.monotonic()
    while hits and hits[0] < now - window:
        hits.popleft()
    if len(hits) >= count:
        raise HTTPException(429, "Слишком много попыток. Попробуйте позже.")
    hits.append(now)


async def call(request: Request, method: str, url: str, allow: tuple = (), **kwargs):
    try:
        response = await request.app.state.http.request(
            method, url, headers={"X-Secret-Token": config.SECRET}, **kwargs)
    except httpx.HTTPError as e:
        logger.error(f"{method} {url}: {e}")
        raise HTTPException(503, "Сервис временно недоступен")
    if response.status_code in allow:
        raise HTTPException(response.status_code)
    if response.status_code >= 500 or response.status_code in (401, 403, 422):
        logger.error(f"{method} {url} -> {response.status_code}: {response.text[:300]}")
        if response.status_code != 422:
            raise HTTPException(503, "Сервис временно недоступен")
    if response.status_code >= 400:
        detail = response.json().get("detail")
        raise HTTPException(response.status_code, detail if isinstance(detail, str) else "Некорректный запрос")
    return response.json()


async def backend(request: Request, method: str, path: str, **kwargs):
    return await call(request, method, f"{config.BACKEND_URL}{path}", **kwargs)


def session_cookie(request: Request) -> str:
    return WEBAPP_COOKIE if request.headers.get("x-telegram") == "1" else SESSION_COOKIE


async def current_session(request: Request) -> Optional[int]:
    token = request.cookies.get(session_cookie(request))
    if not token:
        return None
    try:
        # 401 здесь значит "сессии нет". Если бэкенд не принял секрет, это тоже 401: пишем в его лог
        return (await backend(request, "POST", "/auth/session", json={"token": token}, allow=(401, 403)))["client_id"]
    except HTTPException as e:
        if e.status_code == 401:
            return None
        if e.status_code == 403:
            raise HTTPException(403, "Доступ к сервису ограничен. Если это ошибка, напишите в поддержку.")
        raise


async def session_client(request: Request) -> int:
    client_id = await current_session(request)
    if client_id is None:
        raise HTTPException(401, "Войдите в кабинет")
    return client_id


def set_session(response: Response, token: str) -> None:
    response.set_cookie(SESSION_COOKIE, token, max_age=30 * 86400, httponly=True, secure=SECURE, samesite="lax")


def set_webapp_session(response: Response, token: str) -> None:
    # Во фрейме web.telegram.org cookie доходит только с SameSite=None. Partitioned привязывает её к Telegram,
    # а от запросов с чужих сайтов защищает заголовок X-Cabinet
    response.set_cookie(WEBAPP_COOKIE, token, max_age=30 * 86400, httponly=True, secure=SECURE,
                        samesite="none" if SECURE else "lax", partitioned=SECURE)


# ============================ Вход ============================

@app.get("/api/config")
async def public_config():
    return {
        "email": config.email_enabled, "telegram": config.telegram_enabled,
        "devicesLimit": config.DEVICES_LIMIT,
        "botUrl": f"https://t.me/{config.BOT_USERNAME}" if config.BOT_USERNAME else None,
        "supportEmail": config.EMAIL or None,
        "supportUrl": f"https://t.me/{config.SUPPORT_URL}" if config.SUPPORT_URL else None,
    }


class EmailStart(BaseModel):
    email: str
    attach: bool = False


class EmailVerify(EmailStart):
    code: str


@app.post("/api/auth/email/start")
async def email_start(data: EmailStart, request: Request):
    if not config.email_enabled:
        raise HTTPException(503, "Вход по почте пока не настроен")
    limit(request, "mail", 10)
    client_id = await session_client(request) if data.attach else None
    result = await backend(request, "POST", "/auth/email/start", json={"email": data.email, "client_id": client_id})
    try:
        await send_code(config, result["email"], result["code"])
    except Exception as e:
        logger.error(f"SMTP error: {e}")
        raise HTTPException(503, "Не удалось отправить письмо")
    return {"status": "sent"}


@app.post("/api/auth/email/verify")
async def email_verify(data: EmailVerify, request: Request, response: Response):
    limit(request, "verify", 30)
    client_id = await session_client(request) if data.attach else None
    result = await backend(request, "POST", "/auth/email/verify",
                           json={"email": data.email, "code": data.code, "client_id": client_id})
    if not data.attach:
        set_session(response, result["token"])
    return {"status": "ok"}


class Credentials(BaseModel):
    email: str
    password: str


@app.post("/api/auth/register")
async def register(data: Credentials, request: Request, response: Response):
    limit(request, "register", 5)
    result = await backend(request, "POST", "/auth/password/register", json=data.model_dump())
    set_session(response, result["token"])
    return {"status": "ok"}


@app.post("/api/auth/login")
async def login(data: Credentials, request: Request, response: Response):
    limit(request, "login", 30)
    result = await backend(request, "POST", "/auth/password/login", json=data.model_dump())
    set_session(response, result["token"])
    return {"status": "ok"}


class NewPassword(BaseModel):
    password: str
    email: Optional[str] = None
    old_password: Optional[str] = None


@app.post("/api/auth/password")
async def set_password(data: NewPassword, request: Request, client_id: int = Depends(session_client)):
    limit(request, "password", 30)
    await backend(request, "POST", "/auth/password/set",
                  json={**data.model_dump(), "client_id": client_id, "token": request.cookies[session_cookie(request)]})
    return {"status": "ok"}


class EmailChange(BaseModel):
    email: str
    password: Optional[str] = None


@app.post("/api/auth/email/change")
async def email_change(data: EmailChange, request: Request, client_id: int = Depends(session_client)):
    limit(request, "email_change", 20)
    await backend(request, "POST", "/auth/email/change",
                  json={**data.model_dump(), "client_id": client_id, "token": request.cookies[session_cookie(request)]})
    return {"status": "ok"}


class BotToken(BaseModel):
    token: str


@app.post("/api/auth/bot")
async def bot_enter(data: BotToken, request: Request, response: Response):
    limit(request, "bot", 30)
    result = await backend(request, "POST", "/auth/bot-link/consume", json={"token": data.token})
    set_session(response, result["token"])
    return {"status": "ok"}


class WebApp(BaseModel):
    init_data: str


@app.post("/api/auth/webapp")
async def webapp_enter(data: WebApp, request: Request, response: Response):
    limit(request, "webapp", 120)
    try:
        result = await backend(request, "POST", "/auth/webapp", allow=(401, 403), json={
            "init_data": data.init_data, "token": request.cookies.get(WEBAPP_COOKIE)})
    except HTTPException as e:
        if e.status_code == 403:
            raise HTTPException(403, "Доступ к сервису ограничен. Если это ошибка, напишите в поддержку.")
        raise
    set_webapp_session(response, result["token"])
    return {"status": "ok"}


@app.post("/api/auth/logout")
async def logout(request: Request, response: Response):
    if token := request.cookies.get(SESSION_COOKIE):
        await backend(request, "POST", "/auth/logout", json={"token": token})
    response.delete_cookie(SESSION_COOKIE)
    return {"status": "ok"}


def _sign(payload: dict) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    return f"{body}.{hmac.new(config.SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()}"


def _unsign(value: str) -> Optional[dict]:
    body, _, signature = value.partition(".")
    expected = hmac.new(config.SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature.encode(), expected.encode()):
        return None
    payload = json.loads(base64.urlsafe_b64decode(body))
    return payload if payload["exp"] > time.time() else None


@app.get("/api/auth/telegram/start")
async def telegram_start(request: Request, link: bool = False):
    if not config.telegram_enabled:
        return RedirectResponse("/?error=telegram_off")
    client_id = await current_session(request) if link else None
    if link and client_id is None:
        return RedirectResponse("/")
    url, state, verifier = telegram.start()
    response = RedirectResponse(url)
    response.set_cookie(
        OIDC_COOKIE, _sign({"state": state, "verifier": verifier, "link": client_id, "exp": time.time() + 600}),
        max_age=600, httponly=True, secure=SECURE, samesite="lax")
    return response


@app.get("/api/auth/telegram/callback")
async def telegram_callback(request: Request, code: str = "", state: str = ""):
    saved = _unsign(request.cookies.get(OIDC_COOKIE, ""))

    def back(error: str = "") -> RedirectResponse:
        response = RedirectResponse(f"/?error={error}" if error else "/", status_code=303)
        response.delete_cookie(OIDC_COOKIE)
        return response

    if not code or not saved or not hmac.compare_digest(state.encode(), saved["state"].encode()):
        return back("telegram")
    client_id = saved["link"]
    # Привязываем только к тому аккаунту, из которого начали
    if client_id is not None and await current_session(request) != client_id:
        return back("telegram")
    try:
        tg_id = await telegram.finish(code, saved["verifier"])
    except Exception as e:
        logger.error(f"Telegram login error: {e}")
        return back("telegram")
    try:
        result = await backend(request, "POST", "/auth/telegram", json={"tg_id": tg_id, "client_id": client_id},
                               allow=(403,))
    except HTTPException as e:
        return back({403: "blocked", 409: "conflict"}.get(e.status_code, "telegram"))
    response = back()
    if client_id is None:
        set_session(response, result["token"])
    return response


# ============================ Кабинет ============================

@app.get("/api/me")
async def me(request: Request, client_id: int = Depends(session_client)):
    return await backend(request, "GET", f"/accounts/{client_id}")


@app.get("/api/tariffs")
async def tariffs(request: Request, client_id: int = Depends(session_client)):
    # С client_id backend добавит цены со скидкой, если она положена
    return await backend(request, "GET", "/tariffs", params={"client_id": client_id})


class Pay(BaseModel):
    type: Literal["subscription", "reset-traffic"]
    plan: Optional[str] = None


@app.post("/api/pay")
async def pay(data: Pay, request: Request, client_id: int = Depends(session_client)):
    limit(request, "pay", 60)
    result = await call(request, "POST", f"{config.PAYMENT_URL}/create_payment", json={
        "client_id": client_id, "source": "web", "transaction_type": data.type, "plan": data.plan, "method": 2})
    return {"url": result["payment_url"]}


@app.get("/api/reset-price")
async def reset_price(request: Request, client_id: int = Depends(session_client)):
    try:
        return await call(request, "GET", f"{config.PAYMENT_URL}/reset_traffic_price")
    except HTTPException:
        # Без цены окно подтверждения всё равно работает: сумму человек увидит на странице оплаты
        return {"price": None}


class Promo(BaseModel):
    code: str


@app.post("/api/promo")
async def promo(data: Promo, request: Request, client_id: int = Depends(session_client)):
    limit(request, "promo", 30)
    return await backend(request, "POST", "/promo/redeem", json={"client_id": client_id, "code": data.code})


@app.post("/api/reissue")
async def reissue(request: Request, client_id: int = Depends(session_client)):
    return await backend(request, "POST", f"/accounts/{client_id}/reissue")


@app.post("/api/trial")
async def trial(request: Request, client_id: int = Depends(session_client)):
    await backend(request, "POST", f"/accounts/{client_id}/trial")
    return {"status": "ok"}


def devices_view(data: dict) -> dict:
    # IP и внутренние идентификаторы браузеру не нужны
    keys = ("hwid", "platform", "osVersion", "deviceModel", "createdAt")
    # Из User-Agent вида «Happ/3.2.1/ios» показываем только приложение, как в боте
    return {"devices": [{**{k: d.get(k) for k in keys}, "app": (d.get("userAgent") or "").split("/", 1)[0].strip() or None}
                        for d in data["devices"]]}


@app.get("/api/devices")
async def devices(request: Request, client_id: int = Depends(session_client)):
    return devices_view(await backend(request, "GET", f"/accounts/{client_id}/devices"))


class Device(BaseModel):
    hwid: str


@app.delete("/api/devices")
async def revoke(data: Device, request: Request, client_id: int = Depends(session_client)):
    return devices_view(await backend(request, "DELETE", f"/accounts/{client_id}/devices", json={"hwid": data.hwid}))


@app.get("/api/payments")
async def payments(request: Request, page: int = 0, client_id: int = Depends(session_client)):
    data = await backend(request, "GET", f"/accounts/{client_id}/payments", params={"page": max(page, 0)})
    # Сырые данные платёжной системы наружу не отдаём
    data["items"] = [{
        "id": p["id"], "price": p["price"], "status": p["status"], "type": p["operationType"],
        "plan": p["operationData"].get("plan"), "currency": p["operationData"].get("currency") or "rub",
        "system": p["paymentSystem"], "date": p["issuedAt"],
    } for p in data["items"]]
    return data


@app.get("/api/referrals")
async def referrals(request: Request, client_id: int = Depends(session_client)):
    stats = await backend(request, "GET", f"/accounts/{client_id}/referrals")
    account = await backend(request, "GET", f"/accounts/{client_id}")
    link = None
    if config.BOT_USERNAME and account["tgId"]:
        link = f"https://t.me/{config.BOT_USERNAME}?start=ref_{account['tgId']}"
    return {**stats, "link": link, "needTelegram": account["tgId"] is None}


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def unknown_api(path: str):
    raise HTTPException(404)


# ============================ Сайт ============================

if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/{path:path}")
async def spa(path: str):
    # Telegram долго держит страницу в кэше, а после обновления в ней старые имена файлов
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
