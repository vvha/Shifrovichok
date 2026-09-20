"""Админ-панель Шифровичка: веб-приложение внутри Telegram (Mini App).

Запуск из корня проекта:
    uvicorn webapp.main:app --reload --port 8001
"""
import logging
import math
import re
from datetime import datetime
from pathlib import Path

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import BufferedInputFile
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import config
from .auth import AuthRequired, Forbidden, make_session, require_admin, verify_init_data
from . import ui
from .exports import HEADERS, build_csv
from .repository import STATUS_RU, get_repository

log = logging.getLogger("webapp")

BASE = config.BASE_PATH
PER_PAGE = 10
TG_ID_RE = re.compile(r"[0-9]{1,16}")  # только цифры; Telegram ID не длиннее 16 знаков

if config.DEV_MODE:
    log.warning("WEBAPP_DEV_MODE=1: локальные запросы пускают без проверки Telegram. В проде выключить!")
elif not (config.BOT_TOKEN and config.ADMIN_IDS):
    # без токена подпись initData и cookie можно подделать, поэтому не стартуем
    raise RuntimeError("Задайте BOT_TOKEN и ADMIN_IDS в .env")

# --- шаблоны ---------------------------------------------------------------

HERE = Path(__file__).parent
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.globals.update(base=BASE, status_ru=STATUS_RU, demo=get_repository().is_demo)
ui.register(templates.env)


def render(request: Request, name: str, status_code: int = 200, **context) -> Response:
    response = templates.TemplateResponse(request, name, context, status_code=status_code)
    response.headers["Cache-Control"] = "no-store"
    return response


# Экраны ошибок. Тексты первых трёх взяты из ТЗ. Ссылки без BASE: префикс добавляет шаблон.
SCREENS = {
    "not_found": {
        "icon": "❌",
        "tone": "error",
        "title": "Пользователь не найден",
        "lines": [
            "В базе нет пользователя с Telegram ID: {tg_id}.",
            "Возможно, пользователь ещё не запускал бота или Telegram ID указан неверно.",
        ],
        "action": "🔎 Повторить поиск",
        "url": "/users/search",
    },
    "bad_format": {
        "icon": "⚠️",
        "tone": "warn",
        "title": "Некорректный Telegram ID",
        "lines": ["ID должен состоять только из цифр."],
        "action": "🔎 Ввести заново",
        "url": "/users/search",
    },
    "failure": {
        "icon": "⚠️",
        "tone": "warn",
        "title": "Не удалось выполнить поиск",
        "lines": ["Произошла техническая ошибка. Попробуйте ещё раз."],
        "action": "🔄 Повторить",
    },
    "list_failed": {
        "icon": "⚠️",
        "tone": "warn",
        "title": "Не удалось загрузить список",
        "lines": ["Произошла техническая ошибка. Попробуйте ещё раз."],
        "action": "🔄 Повторить",
    },
    "export_failed": {
        "icon": "⚠️",
        "tone": "warn",
        "title": "Не удалось отправить файл",
        "lines": [
            "Произошла техническая ошибка. Попробуйте ещё раз.",
            "Файл приходит в чат с ботом: бот должен быть запущен и не заблокирован.",
        ],
        "action": "🔄 Повторить",
        "url": "/subscriptions/export",
    },
    "forbidden": {
        "icon": "🚫",
        "tone": "error",
        "title": "Нет доступа",
        "lines": ["Панель доступна только администраторам системы."],
        "back": False,
    },
}


def error_page(request: Request, kind: str, *, status: int = 200, retry_url: str | None = None, **fmt):
    screen = SCREENS[kind]
    return render(
        request,
        "error.html",
        status_code=status,
        title=screen["title"],
        icon=screen["icon"],
        tone=screen["tone"],
        lines=[line.format(**fmt) for line in screen["lines"]],
        action=screen.get("action"),
        action_url=retry_url or screen.get("url", "/"),
        back=screen.get("back", True),
    )


# --- приложение ------------------------------------------------------------

app = FastAPI(title="Шифровичок: админ-панель", docs_url=None, redoc_url=None, openapi_url=None)
app.mount(f"{BASE}/static", StaticFiles(directory=HERE / "static"), name="static")


@app.exception_handler(AuthRequired)
async def on_auth_required(request: Request, exc: AuthRequired):
    return render(request, "auth.html", status_code=401)


@app.exception_handler(Forbidden)
async def on_forbidden(request: Request, exc: Forbidden):
    return error_page(request, "forbidden", status=403)


# Открытый роутер: только вход. Всё остальное закрыто require_admin по умолчанию.
public = APIRouter(prefix=BASE)
router = APIRouter(prefix=BASE, dependencies=[Depends(require_admin)])


class AuthIn(BaseModel):
    init_data: str


@public.post("/auth")
async def auth(body: AuthIn):
    try:
        user_id = verify_init_data(body.init_data)
    except Exception as exc:
        log.warning("вход отклонён: %s", exc)
        return JSONResponse({"ok": False}, status_code=401)
    if user_id not in config.ADMIN_IDS:
        log.warning("вход отклонён: Telegram ID %s не в ADMIN_IDS", user_id)
        return JSONResponse({"ok": False}, status_code=403)
    response = JSONResponse({"ok": True})
    response.set_cookie(
        config.COOKIE_NAME,
        make_session(user_id),
        max_age=config.SESSION_TTL,
        httponly=True,
        secure=True,
        samesite="lax",
        path=BASE or "/",
    )
    return response


@router.get("/")
async def index(request: Request):
    return render(request, "index.html")


# --- поиск пользователя ----------------------------------------------------


@router.get("/users/search")
async def user_search(request: Request, q: str | None = None):
    if q is None:
        return render(request, "search.html")
    q = q.strip()
    if not TG_ID_RE.fullmatch(q):
        return error_page(request, "bad_format", status=400)
    return RedirectResponse(f"{BASE}/users/{int(q)}", status_code=303)


@router.get("/users/{tg_id}")
async def user_card(request: Request, tg_id: str):
    if not TG_ID_RE.fullmatch(tg_id):
        return error_page(request, "bad_format", status=400)
    tg_id_int = int(tg_id)
    try:
        user = await get_repository().get_user(tg_id_int)
    except Exception:
        log.exception("не удалось найти пользователя %s", tg_id_int)
        return error_page(request, "failure", status=500, retry_url=f"/users/{tg_id_int}")
    if user is None:
        return error_page(request, "not_found", status=404, tg_id=tg_id_int)
    return render(request, "user.html", user=user)


# --- список подписок -------------------------------------------------------


@router.get("/subscriptions")
async def subscriptions(request: Request, page: int = 1, status: str = "all"):
    status = status if status in ("all", "active", "soon", "expired") else "all"
    page = max(page, 1)
    try:
        items, total = await get_repository().list_subscriptions(page, PER_PAGE, status)
    except Exception:
        log.exception("не удалось загрузить список подписок")
        return error_page(
            request, "list_failed", status=500, retry_url=f"/subscriptions?status={status}&page={page}"
        )
    return render(
        request,
        "subs.html",
        items=items,
        total=total,
        page=page,
        pages=max(1, math.ceil(total / PER_PAGE)),
        status=status,
    )


# --- выгрузка --------------------------------------------------------------


def make_bot() -> Bot:
    """Бот для отправки файлов: ходит в Telegram через тот же прокси, что и основной бот."""
    if config.USE_PROXY and config.TELEGRAM_PROXY_FOR_BOT:
        return Bot(token=config.BOT_TOKEN, session=AiohttpSession(proxy=config.TELEGRAM_PROXY_FOR_BOT))
    return Bot(token=config.BOT_TOKEN)


def _filename() -> str:
    return f"subscriptions_{datetime.now():%Y-%m-%d}.csv"


@router.get("/subscriptions/export")
async def export_page(request: Request, sent: int = 0):
    return render(request, "export.html", sent=bool(sent), columns=HEADERS)


@router.post("/subscriptions/export")
async def export_send(request: Request, admin_id: int = Depends(require_admin)):
    """Отправляет CSV в чат администратора с ботом: в Telegram это надёжнее, чем скачивание."""
    try:
        data = build_csv(await get_repository().all_subscriptions())
        bot = make_bot()
        try:
            await bot.send_document(
                chat_id=admin_id,
                document=BufferedInputFile(data, filename=_filename()),
                caption="📤 Выгрузка подписок",
            )
        finally:
            await bot.session.close()
    except Exception:
        log.exception("не удалось отправить выгрузку админу %s", admin_id)
        return error_page(request, "export_failed", status=500)
    log.info("админ %s выгрузил подписки", admin_id)
    return RedirectResponse(f"{BASE}/subscriptions/export?sent=1", status_code=303)


@router.get("/subscriptions/export.csv")
async def export_csv():
    data = build_csv(await get_repository().all_subscriptions())
    return Response(
        data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{_filename()}"'},
    )


app.include_router(public)
app.include_router(router)
