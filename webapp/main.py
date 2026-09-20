"""Админ-панель Шифровичка: веб-приложение внутри Telegram (Mini App).

Запуск из корня проекта:
    uvicorn webapp.main:app --reload --port 8001
"""
import logging
import math
import re
from datetime import datetime
from pathlib import Path

from urllib.parse import parse_qs

from aiogram.types import BufferedInputFile
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import config
from .audit import GROUP_LABELS, GROUPS, KINDS, OUTCOME_RU, get_audit
from .auth import AuthRequired, Forbidden, make_session, require_admin, verify_init_data
from . import manage, ui
from .broadcast import get_manager
from .exports import HEADERS, build_csv
from .messenger import open_messenger
from .operations import get_store
from .repository import SEGMENT_LABELS, SEGMENTS, STATUS_RU, get_repository
from .telegram import make_bot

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
def _static_version() -> int:
    """Версия стилей и скриптов: меняется вместе с файлами, поэтому кэш Telegram не подсунет старые."""
    return max(int(f.stat().st_mtime) for f in (HERE / "static").iterdir() if f.is_file())


templates.env.globals.update(base=BASE, status_ru=STATUS_RU, demo=get_repository().is_demo, static_v=_static_version)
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
        "title": "Некорректный запрос",
        "lines": ["Введите Telegram ID (только цифры), @username или ключ подписки."],
        "action": "🔎 Ввести заново",
        "url": "/users/search",
    },
    "not_found_query": {
        "icon": "❌",
        "tone": "error",
        "title": "Пользователь не найден",
        "lines": [
            "По запросу «{query}» никого нет в базе.",
            "Возможно, пользователь ещё не запускал бота или запрос указан неверно.",
        ],
        "action": "🔎 Повторить поиск",
        "url": "/users/search",
    },
    "bad_gb": {
        "icon": "⚠️",
        "tone": "warn",
        "title": "Некорректный объём",
        "lines": ["Введите целое число от 1 до 500."],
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
    "bad_days": {
        "icon": "⚠️",
        "tone": "warn",
        "title": "Некорректный срок",
        "lines": ["Введите целое число от 1 до 365."],
    },
    "unavailable": {
        "icon": "⚠️",
        "tone": "warn",
        "title": "Действие недоступно",
        "lines": ["{reason}"],
        "action": "👤 К пользователю",
    },
    "already_disabled": {
        "icon": "ℹ️",
        "tone": "info",
        "title": "Подписка уже отключена",
        "lines": ["Повторное отключение не требуется."],
        "action": "👤 К пользователю",
    },
    "already_enabled": {
        "icon": "ℹ️",
        "tone": "info",
        "title": "Подписка уже включена",
        "lines": ["Повторное включение не требуется."],
        "action": "👤 К пользователю",
    },
    "op_gone": {
        "icon": "⌛",
        "tone": "warn",
        "title": "Подтверждение устарело",
        "lines": ["Экран подтверждения действует 15 минут. Откройте карточку пользователя и повторите действие."],
    },
    "forbidden": {
        "icon": "🚫",
        "tone": "error",
        "title": "Нет доступа",
        "lines": ["Панель доступна только администраторам системы."],
        "back": False,
    },
}


def error_page(
    request: Request, kind: str, *, status: int = 200, retry_url: str | None = None, back_url: str | None = None, **fmt
):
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
        back_url=back_url or "/",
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


async def _form(request: Request) -> dict[str, str]:
    """Поля обычной HTML-формы (application/x-www-form-urlencoded) без python-multipart."""
    raw = await request.body()
    if len(raw) > 64_000:
        return {}
    parsed = parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items()}


async def _search(request: Request, query: str):
    parsed = manage.parse_search(query)
    if parsed is None:
        return error_page(request, "bad_format", status=400)
    kind, value = parsed
    if kind == "id":  # дальше карточка сама покажет «не найден» или ошибку базы
        return RedirectResponse(f"{BASE}/users/{value}?from=/users/search", status_code=303)
    try:
        user = await get_repository().find_user(kind, value)
    except Exception:
        log.exception("не удалось выполнить поиск по %s", kind)
        return error_page(request, "failure", status=500, retry_url="/users/search")
    if user is None:
        shown = query.strip()
        return error_page(request, "not_found_query", status=404, query=shown if len(shown) <= 40 else shown[:40] + "…")
    return RedirectResponse(f"{BASE}/users/{user.telegram_id}?from=/users/search", status_code=303)


@router.get("/users/search")
async def user_search(request: Request, q: str | None = None):
    if q is None:
        return render(request, "search.html")
    return await _search(request, q)


@router.post("/users/search")
async def user_search_post(request: Request):
    """Поиск через POST: ключ подписки не попадает в адресную строку и в журналы nginx."""
    return await _search(request, (await _form(request)).get("q", ""))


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
    origin = ui.safe_back(request.query_params.get("from"))  # откуда открыли карточку
    sub = user.subscription
    return render(
        request, "user.html", user=user, origin=origin, back_url=ui.back_target(origin),
        show_search=origin == "/users/search",  # «Найти другого» только когда пришли из поиска
        sub_link=config.SUB_CONV_URL + sub.sub_id if sub and sub.sub_id else None,
    )


# --- управление подпиской --------------------------------------------------


def _origin(request: Request) -> str | None:
    """Откуда открыли карточку: список подписок или поиск. Передаётся через весь путь управления."""
    return ui.safe_back(request.query_params.get("from"))


async def _load_for(request: Request, tg_id: str, action: str, retry_path: str):
    """Пользователь, для которого разрешено действие, либо готовая страница с причиной отказа."""
    if not TG_ID_RE.fullmatch(tg_id):
        return None, error_page(request, "bad_format", status=400)
    uid = int(tg_id)
    origin = _origin(request)
    to_card = {"retry_url": f"/users/{uid}{ui.from_qs(origin)}", "back_url": ui.back_target(origin)}
    try:
        user = await get_repository().get_user(uid)
    except Exception:
        log.exception("не удалось загрузить пользователя %s", uid)
        return None, error_page(request, "failure", status=500, retry_url=retry_path + ui.from_qs(origin))
    if user is None:
        return None, error_page(request, "not_found", status=404, tg_id=uid)
    sub = user.subscription
    if action == "disable" and sub is not None and sub.status == "disabled":
        return None, error_page(request, "already_disabled", **to_card)
    if action == "enable" and sub is not None and sub.status != "disabled":
        return None, error_page(request, "already_enabled", **to_card)
    reason = manage.unavailable_reason(action, sub)
    if reason:
        return None, error_page(request, "unavailable", status=409, reason=reason, **to_card)
    return user, None


@router.get("/users/{tg_id}/extend")
async def extend_choose(request: Request, tg_id: str):
    user, failure = await _load_for(request, tg_id, "extend", f"/users/{tg_id}/extend")
    if failure:
        return failure
    return render(request, "extend.html", user=user, presets=manage.PRESET_DAYS, origin=_origin(request))


@router.get("/users/{tg_id}/extend/custom")
async def extend_custom(request: Request, tg_id: str, days: str | None = None):
    user, failure = await _load_for(request, tg_id, "extend", f"/users/{tg_id}/extend/custom")
    if failure:
        return failure
    origin = _origin(request)
    if days is None:
        return render(request, "extend_custom.html", user=user, origin=origin)
    parsed = manage.parse_days(days)
    if parsed is None:
        return error_page(
            request, "bad_days", status=400, back_url=f"/users/{user.telegram_id}/extend/custom{ui.from_qs(origin)}"
        )
    return RedirectResponse(
        f"{BASE}/users/{user.telegram_id}/extend/confirm?days={parsed}{ui.from_qs(origin, False)}", status_code=303
    )


@router.get("/users/{tg_id}/extend/confirm")
async def extend_confirm(request: Request, tg_id: str, days: str = "", admin_id: int = Depends(require_admin)):
    user, failure = await _load_for(request, tg_id, "extend", f"/users/{tg_id}/extend")
    if failure:
        return failure
    origin = _origin(request)
    parsed = manage.parse_days(days)
    if parsed is None:
        return error_page(
            request, "bad_days", status=400, back_url=f"/users/{user.telegram_id}/extend/custom{ui.from_qs(origin)}"
        )
    sub = user.subscription
    op = get_store().create(admin_id, "extend", user.telegram_id, parsed, sub.status, sub.expires_at, origin)
    return render(
        request,
        "confirm.html",
        op=op,
        back_url=f"/users/{user.telegram_id}/extend{ui.from_qs(origin)}",
        cancel_url=f"/users/{user.telegram_id}{ui.from_qs(origin)}",
        **manage.extend_view(user, parsed),
    )


@router.get("/users/{tg_id}/disable")
async def disable_confirm(request: Request, tg_id: str, admin_id: int = Depends(require_admin)):
    user, failure = await _load_for(request, tg_id, "disable", f"/users/{tg_id}/disable")
    if failure:
        return failure
    origin = _origin(request)
    sub = user.subscription
    op = get_store().create(admin_id, "disable", user.telegram_id, None, sub.status, sub.expires_at, origin)
    return render(
        request,
        "confirm.html",
        op=op,
        back_url=f"/users/{user.telegram_id}{ui.from_qs(origin)}",
        cancel_url=None,
        **manage.disable_view(user),
    )


@router.get("/users/{tg_id}/enable")
async def enable_confirm(request: Request, tg_id: str, admin_id: int = Depends(require_admin)):
    user, failure = await _load_for(request, tg_id, "enable", f"/users/{tg_id}/enable")
    if failure:
        return failure
    origin = _origin(request)
    sub = user.subscription
    op = get_store().create(admin_id, "enable", user.telegram_id, None, sub.status, sub.expires_at, origin)
    return render(
        request,
        "confirm.html",
        op=op,
        back_url=f"/users/{user.telegram_id}{ui.from_qs(origin)}",
        cancel_url=None,
        **manage.enable_view(user),
    )


# --- выдача трафика --------------------------------------------------------


@router.get("/users/{tg_id}/traffic")
async def traffic_choose(request: Request, tg_id: str):
    user, failure = await _load_for(request, tg_id, "traffic", f"/users/{tg_id}/traffic")
    if failure:
        return failure
    return render(request, "traffic.html", user=user, presets=manage.PRESET_GB, origin=_origin(request))


@router.get("/users/{tg_id}/traffic/custom")
async def traffic_custom(request: Request, tg_id: str, gb: str | None = None):
    user, failure = await _load_for(request, tg_id, "traffic", f"/users/{tg_id}/traffic/custom")
    if failure:
        return failure
    origin = _origin(request)
    if gb is None:
        return render(request, "traffic_custom.html", user=user, origin=origin)
    parsed = manage.parse_gb(gb)
    if parsed is None:
        return error_page(
            request, "bad_gb", status=400, back_url=f"/users/{user.telegram_id}/traffic/custom{ui.from_qs(origin)}"
        )
    return RedirectResponse(
        f"{BASE}/users/{user.telegram_id}/traffic/confirm?gb={parsed}{ui.from_qs(origin, False)}", status_code=303
    )


@router.get("/users/{tg_id}/traffic/confirm")
async def traffic_confirm(request: Request, tg_id: str, gb: str = "", admin_id: int = Depends(require_admin)):
    user, failure = await _load_for(request, tg_id, "traffic", f"/users/{tg_id}/traffic")
    if failure:
        return failure
    origin = _origin(request)
    parsed = manage.parse_gb(gb)
    if parsed is None:
        return error_page(
            request, "bad_gb", status=400, back_url=f"/users/{user.telegram_id}/traffic/custom{ui.from_qs(origin)}"
        )
    sub = user.subscription
    op = get_store().create(
        admin_id, "traffic", user.telegram_id, None, sub.status, sub.expires_at, origin,
        payload={"gb": parsed}, seen_limit=sub.traffic_limit_gb,
    )
    return render(
        request,
        "confirm.html",
        op=op,
        back_url=f"/users/{user.telegram_id}/traffic{ui.from_qs(origin)}",
        cancel_url=f"/users/{user.telegram_id}{ui.from_qs(origin)}",
        **manage.traffic_view(user, parsed),
    )


# --- сообщение пользователю ------------------------------------------------


def _sub_link(user) -> str | None:
    sub = user.subscription
    return config.SUB_CONV_URL + sub.sub_id if sub and sub.sub_id else None


def _message_page(request: Request, user, origin, text: str, error: str | None = None, status: int = 200):
    return render(
        request, "message.html", status_code=status, user=user, origin=origin, text=text, error=error,
        max_len=config.MESSAGE_MAX,
    )


@router.get("/users/{tg_id}/message")
async def message_form(request: Request, tg_id: str, preset: str | None = None, edit: str | None = None,
                       admin_id: int = Depends(require_admin)):
    user, failure = await _load_for(request, tg_id, "message", f"/users/{tg_id}/message")
    if failure:
        return failure
    text = manage.preset_text(preset, _sub_link(user))
    prior = get_store().get(edit, admin_id) if edit else None
    if prior is not None and prior.kind == "message" and prior.user_id == user.telegram_id:
        text = prior.payload["text"]  # вернулись с подтверждения: текст не теряем
    return _message_page(request, user, _origin(request), text)


@router.post("/users/{tg_id}/message")
async def message_submit(request: Request, tg_id: str, admin_id: int = Depends(require_admin)):
    user, failure = await _load_for(request, tg_id, "message", f"/users/{tg_id}/message")
    if failure:
        return failure
    origin = _origin(request)
    raw = (await _form(request)).get("text", "").replace("\r\n", "\n")
    text = raw.strip()
    if not text:
        return _message_page(request, user, origin, "", "Введите текст сообщения.", 400)
    if len(text) > config.MESSAGE_MAX:
        return _message_page(request, user, origin, raw, f"Сообщение длиннее {config.MESSAGE_MAX} знаков. Сократите его.", 400)
    op = get_store().create(admin_id, "message", user.telegram_id, None, "", None, origin, payload={"text": text})
    return RedirectResponse(f"{BASE}/operations/{op.id}/confirm", status_code=303)


# --- рассылка --------------------------------------------------------------


async def _broadcast_page(request: Request, text: str = "", segment: str = "all", error: str | None = None, status: int = 200):
    try:
        counts = await get_repository().segment_counts()
    except Exception:
        log.exception("не удалось посчитать получателей рассылки")
        return error_page(request, "failure", status=500, retry_url="/broadcast")
    return render(
        request, "broadcast.html", status_code=status,
        segments=[(code, label, counts.get(code, 0)) for code, label in SEGMENTS],
        segment=segment, text=text, error=error, max_len=config.MESSAGE_MAX, running=get_manager().running(),
    )


@router.get("/broadcast")
async def broadcast_form(request: Request, edit: str | None = None, admin_id: int = Depends(require_admin)):
    prior = get_store().get(edit, admin_id) if edit else None
    if prior is not None and prior.kind == "broadcast":
        return await _broadcast_page(request, prior.payload["text"], prior.payload["segment"])
    return await _broadcast_page(request)


@router.post("/broadcast")
async def broadcast_submit(request: Request, admin_id: int = Depends(require_admin)):
    form = await _form(request)
    segment = form.get("segment", "")
    raw = form.get("text", "").replace("\r\n", "\n")
    text = raw.strip()
    if segment not in SEGMENT_LABELS:
        return await _broadcast_page(request, raw, "all", "Выберите, кому отправить рассылку.", 400)
    if not text:
        return await _broadcast_page(request, "", segment, "Введите текст рассылки.", 400)
    if len(text) > config.MESSAGE_MAX:
        return await _broadcast_page(request, raw, segment, f"Текст длиннее {config.MESSAGE_MAX} знаков. Сократите его.", 400)
    if get_manager().running() is not None:
        return await _broadcast_page(request, raw, segment, "Другая рассылка ещё идёт. Дождитесь её завершения.", 409)
    try:
        counts = await get_repository().segment_counts()
    except Exception:
        log.exception("не удалось посчитать получателей рассылки")
        return error_page(request, "failure", status=500, retry_url="/broadcast")
    if counts.get(segment, 0) == 0:
        return await _broadcast_page(request, raw, segment, "В этом сегменте нет получателей.", 400)
    op = get_store().create(
        admin_id, "broadcast", 0, None, "", None, None,
        payload={"segment": segment, "text": text, "count": counts[segment]},
    )
    return RedirectResponse(f"{BASE}/operations/{op.id}/confirm", status_code=303)


# --- подтверждение, выполнение и результат ---------------------------------

CONFIRM_NOTICES = {
    "tested": ("Тест отправлен в ваш чат с ботом.", False),
    "test_failed": ("Не удалось отправить тест. Проверьте, что вы запускали бота и он вам доступен.", True),
}


@router.get("/operations/{op_id}/confirm")
async def operation_confirm(request: Request, op_id: str, notice: str | None = None, admin_id: int = Depends(require_admin)):
    """Подтверждение для операций, которые создаются формой: сообщение и рассылка."""
    op = get_store().get(op_id, admin_id)
    if op is None:
        return error_page(request, "op_gone", status=410)
    if op.result is not None and op.result.ok:
        return RedirectResponse(f"{BASE}/operations/{op.id}", status_code=303)
    text, warn = CONFIRM_NOTICES.get(notice, (None, False))
    if op.kind == "message":
        try:
            user = await get_repository().get_user(op.user_id)
        except Exception:
            log.exception("не удалось загрузить пользователя %s", op.user_id)
            return error_page(request, "failure", status=500, retry_url=f"/operations/{op.id}/confirm")
        if user is None:
            return error_page(request, "not_found", status=404, tg_id=op.user_id)
        return render(
            request, "confirm.html", op=op, notice_text=text, notice_warn=warn,
            back_url=f"/users/{user.telegram_id}/message?edit={op.id}" + ui.from_qs(op.origin, False),
            cancel_url=f"/users/{user.telegram_id}{ui.from_qs(op.origin)}",
            **manage.message_view(user, op.payload["text"]),
        )
    if op.kind == "broadcast":
        return render(
            request, "confirm.html", op=op, notice_text=text, notice_warn=warn,
            back_url=f"/broadcast?edit={op.id}", cancel_url="/",
            **manage.broadcast_view(op),
        )
    return RedirectResponse(f"{BASE}/users/{op.user_id}{ui.from_qs(op.origin)}", status_code=303)


@router.post("/operations/{op_id}/test")
async def operation_test(request: Request, op_id: str, admin_id: int = Depends(require_admin)):
    """Тест рассылки: то же сообщение, но только в чат самого администратора."""
    op = get_store().get(op_id, admin_id)
    if op is None or op.kind != "broadcast":
        return error_page(request, "op_gone", status=410)
    ok = False
    try:
        async with open_messenger(False) as sender:  # по-настоящему даже в демо: проверяет токен и прокси
            ok = (await sender.send(admin_id, op.payload["text"])).ok
    except Exception:
        log.exception("не удалось отправить тест рассылки админу %s", admin_id)
    return RedirectResponse(f"{BASE}/operations/{op.id}/confirm?notice={'tested' if ok else 'test_failed'}", status_code=303)


@router.post("/operations/{op_id}/stop")
async def operation_stop(request: Request, op_id: str, admin_id: int = Depends(require_admin)):
    op = get_store().get(op_id, admin_id)
    if op is None or op.kind != "broadcast":
        return error_page(request, "op_gone", status=410)
    get_manager().stop(op.id)
    return RedirectResponse(f"{BASE}/operations/{op.id}", status_code=303)


def _on_broadcast_finish(job) -> None:
    outcome = {"done": "success", "stopped": "stopped"}.get(job.state, "failed")
    get_audit().record(
        job.admin_id, "broadcast", None, job.label,
        f"Рассылка «{job.label}»: доставлено {job.sent} из {job.total}, заблокировали бота {job.blocked}, ошибок {job.failed}",
        outcome, job.op_id,
    )


async def _audit_operation(op, result, admin_id: int) -> None:
    """Запись в журнал: кто, что и над кем сделал, и чем закончилось."""
    if op.kind == "broadcast":
        target = SEGMENT_LABELS[op.payload["segment"]]
        outcome = "started" if result.ok else "failed"
    else:
        target = str(op.user_id)
        try:
            user = await get_repository().get_user(op.user_id)
            target = ui.who(user) if user else target
        except Exception:
            log.exception("журнал: не удалось получить имя пользователя %s", op.user_id)
        outcome = manage.outcome(result)
    get_audit().record(admin_id, op.kind, op.user_id or None, target, manage.audit_summary(op), outcome, op.id)


@router.post("/operations/{op_id}")
async def operation_run(request: Request, op_id: str, admin_id: int = Depends(require_admin)):
    """Выполняет подтверждённую операцию. Повторная отправка возвращает уже сохранённый результат."""
    store = get_store()
    op = store.get(op_id, admin_id)
    if op is None:
        return error_page(request, "op_gone", status=410)
    attempts_before = op.attempts
    result = await store.run(
        op,
        lambda: manage.execute(
            get_repository(), op, messenger=open_messenger, broadcasts=get_manager(), on_broadcast_finish=_on_broadcast_finish
        ),
    )
    if op.attempts != attempts_before:  # повторные нажатия в журнал не пишем
        await _audit_operation(op, result, admin_id)
    log.info(
        "админ %s: %s, пользователь %s, дней %s, операция %s, итог %s",
        admin_id, op.kind, op.user_id, op.days, op.id, manage.outcome(result),
    )
    return RedirectResponse(f"{BASE}/operations/{op.id}", status_code=303)


@router.get("/operations/{op_id}")
async def operation_result(request: Request, op_id: str, admin_id: int = Depends(require_admin)):
    op = get_store().get(op_id, admin_id)
    if op is None:
        return error_page(request, "op_gone", status=410)
    if op.result is None:  # подтверждение ещё не нажато
        if op.kind in ("message", "broadcast"):
            return RedirectResponse(f"{BASE}/operations/{op.id}/confirm", status_code=303)
        return RedirectResponse(f"{BASE}/users/{op.user_id}{ui.from_qs(op.origin)}", status_code=303)
    if op.kind == "broadcast" and op.result.ok:
        job = get_manager().get(op.id)
        if job is not None:
            return render(request, "broadcast_status.html", op=op, job=job)
    return render(
        request, "result.html", op=op, origin=op.origin, back_url=ui.back_target(op.origin),
        **manage.result_screen(op, op.result),
    )


# --- журнал действий -------------------------------------------------------

JOURNAL_PER_PAGE = 10


@router.get("/journal")
async def journal(request: Request, page: int = 1, kind: str = "all", user: str | None = None):
    kind = kind if kind in GROUPS else "all"
    user_id = int(user) if user and TG_ID_RE.fullmatch(user) else None
    page = max(page, 1)
    items, total = get_audit().query(kind, user_id, page, JOURNAL_PER_PAGE)
    here = f"/journal?kind={kind}&page={page}" + (f"&user={user_id}" if user_id else "")
    return render(
        request, "journal.html", items=items, total=total, page=page, pages=max(1, math.ceil(total / JOURNAL_PER_PAGE)),
        kind=kind, user_id=user_id, here=here, groups=GROUP_LABELS, kinds=KINDS, outcomes=OUTCOME_RU,
    )


# --- список подписок -------------------------------------------------------


@router.get("/subscriptions")
async def subscriptions(request: Request, page: int = 1, status: str = "all"):
    status = status if status in ("all", "active", "soon", "expired", "disabled") else "all"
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
        here=f"/subscriptions?status={status}&page={page}",
    )


# --- выгрузка --------------------------------------------------------------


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
