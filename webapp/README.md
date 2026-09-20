# Админ-панель Шифровичка (Telegram Mini App)

Веб-приложение на FastAPI + Jinja2. Открывается из бота кнопкой «⚙️ Админ-панель» прямо внутри Telegram.
Пока работает на демо-данных (`repository.py`), база не подключена.

## Локальный запуск

1. Зависимости (если ещё нет в `requirements.txt`): `fastapi`, `uvicorn[standard]`, `jinja2`. `aiogram` уже есть.
2. В `.env` добавить (только на своём компьютере):
   ```
   WEBAPP_DEV_MODE=1
   ```
3. Из корня проекта:
   ```
   uvicorn webapp.main:app --reload --port 8001
   ```
4. Открыть http://localhost:8001/admin/

Что проверить на демо-данных:

| Что ввести в поиске | Что покажет |
|---|---|
| `100000001` | карточку пользователя |
| `100000009` | карточку без подписки |
| `123456789` | экран «Пользователь не найден» |
| `abc` | экран «Некорректный Telegram ID» |
| `999` | экран «Не удалось выполнить поиск» (имитация сбоя базы) |

`WEBAPP_DEV_MODE` пускает без Telegram только запросы с этого же компьютера напрямую. Через nginx или туннель он не действует.

## Переменные .env

| Переменная | Зачем |
|---|---|
| `ADMIN_IDS` | Telegram ID админов через запятую (уже есть) |
| `BOT_TOKEN` | проверка подписи Telegram и отправка выгрузки в чат. Проверьте, что имя совпадает с вашим |
| `WEBAPP_BASE_PATH` | префикс URL за nginx, по умолчанию `/admin`. Пусто, если панель на отдельном поддомене |
| `WEBAPP_URL` | адрес панели для кнопки в боте, с `/` на конце: `https://ваш-домен/admin/` |

## Кнопка в боте

В `main_keyboard` вместо callback-кнопки:

```python
from aiogram.types import WebAppInfo

if is_admin:
    kb_arr.append([InlineKeyboardButton(text=TEXT.ADMIN_PANEL, web_app=WebAppInfo(url=WEBAPP_URL))])
```

Хендлер `admin_panel` и `admin_panel_keyboard()` после этого не нужны. Telegram принимает только HTTPS-адреса.

## Docker и nginx (черновик, сверить с вашими файлами)

`docker-compose.yml`, второй сервис на том же образе:

```yaml
  webapp:
    build: .
    command: uvicorn webapp.main:app --host 0.0.0.0 --port 8001 --proxy-headers --forwarded-allow-ips="*"
    env_file: .env
    restart: unless-stopped
```

Порт 8001 наружу не публикуем: к панели ходит только nginx.

`nginx.conf`, внутри `server` с HTTPS:

```nginx
location /admin/ {
    proxy_pass http://webapp:8001;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Без `/` после `8001` путь `/admin/...` передаётся приложению как есть.

## Как устроен вход

1. Telegram открывает страницу и передаёт ей подписанный `initData`.
2. Страница отправляет его на `POST /admin/auth`. Сервер проверяет подпись токеном бота и то, что Telegram ID есть в `ADMIN_IDS`.
3. Сервер выставляет cookie-сессию на 12 часов. Все остальные маршруты закрыты `require_admin` по умолчанию: новый маршрут, добавленный в `router`, сразу защищён.

Скрытие кнопки в боте нужно для удобства. Реальная защита это проверка на сервере.

## Подключение базы

Страницы работают только через `Repository` из `repository.py` (три метода). Когда будут модели, пишется `SqlRepository` с теми же методами и подставляется в `get_repository()`. Шаблоны и маршруты не меняются, кроме полей карточки из SF-31.
