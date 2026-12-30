from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, WebAppInfo
from .config import Config
from .dto import DeviceDto
from .models import Tariff
from .utils import tariff_label, tariff_label_admin, plan_label

config = Config()

class TEXT:

    BUTTON_SUBSCIPTION = "🔐Моя подписка"
    BUTTON_CHANNEL_URL = "📺 Новостной канал"
    BUTTON_SUBSCRIBE = "💳 Оформить/продлить подписку"
    BUTTON_DEVICES = "📱 Устройства"
    BUTTON_TRAFFIC = "🌐 Сбросить трафик"
    BUTTON_REISSUE = "🔁 Перевыпустить ссылку"

    BUTTON_TRIAL = "Пробная подписка"

    BUTTON_INFO = "ℹ️ Информация"
    BUTTON_GUIDE = "📖 Инструкция по использованию"
    BUTTON_USAGE_POLICY = "📄 Правила и документы"
    BUTTON_SUPPORT = "👨‍💻 Тех. Поддержка"
    BUTTON_MY_ID = "🆔 Мой TelegramID"

    BUTTON_PROXIES = "🔓 Прокси для Telegram"

    BUTTON_PAYMENTS = "🧾 Платежи"
    BUTTON_REFERRAL = "🎁 Рефералка"
    BUTTON_REFERRAL_LINK = "🔗 Реферальная ссылка"
    BUTTON_REFERRAL_TERMS = "📋 Условия"
    BUTTON_CABINET = "👤 Личный кабинет"
    BUTTON_CABINET_BROWSER = "🌐 Открыть в браузере"
    BUTTON_PROMO = "🎟 Промокод"

    BUTTON_BACK = "🔙 Назад в главное меню"

    BUTTON_PREVIOUS = "↩️ Назад"
    BUTTON_RESTART = "🔄 Перезагрузить бота"

    BUTTON_GUIDE_PHONE = "Телефон (Android/iOS) 📱"
    BUTTON_GUIDE_PC = "Компьютер (Windows) 💻"
    BUTTON_GUIDE_TV = "ТВ (Android TV) 📺"


    ADMIN_PANEL = "⚙️ Админ-панель"

    USER_SEARCH = "👤 Подписка пользователя"
    SUB_LIST = "📋 Список подписок"
    EXPORT_SUBS = "📤 Выгрузить подписки"
    BUTTON_PRICES = "💰 Цены подписки"
    BUTTON_BACKUP = "🗄 Сделать backup"
    BUTTON_ADMIN_PROMO = "🎟 Промокоды"


class KeyboardManager:

    @staticmethod
    def restart_keyboard():
        """Постоянная кнопка под полем ввода. Держится, пока её не заменят, сообщения с меню её не убирают."""
        return ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text=TEXT.BUTTON_RESTART)]], resize_keyboard=True, is_persistent=True
        )

    @staticmethod
    def main_keyboard(is_admin=False, has_sub=True, private=True):
        sub_row = [InlineKeyboardButton(text=TEXT.BUTTON_SUBSCIPTION, callback_data="my_subscription", style="success")]
        if not has_sub:
            sub_row.append(InlineKeyboardButton(text=TEXT.BUTTON_TRIAL, callback_data="trial", style="success"))
        kb_arr = [
                sub_row,
                [InlineKeyboardButton(text=TEXT.BUTTON_CHANNEL_URL, url="https://t.me/shifrovichok", style="primary"),
                InlineKeyboardButton(text=TEXT.BUTTON_INFO, callback_data="info", style="primary")],
                [InlineKeyboardButton(text=TEXT.BUTTON_REFERRAL, callback_data="referral", style="success"),
                InlineKeyboardButton(text=TEXT.BUTTON_PROMO, callback_data="promo", style="success")],
                [InlineKeyboardButton(text=TEXT.BUTTON_PROXIES, callback_data="tg_proxy", style="danger")]
            ]
        # Кнопки Mini App Telegram принимает только в личных чатах и только с https
        if config.WEB_URL.startswith("https://") and private:
            kb_arr.insert(-1, [InlineKeyboardButton(text=TEXT.BUTTON_CABINET, web_app=WebAppInfo(url=config.WEB_URL), style="primary")])
            kb_arr.insert(-1, [InlineKeyboardButton(text=TEXT.BUTTON_CABINET_BROWSER, callback_data="cabinet")])
        elif config.WEB_URL:
            kb_arr.insert(-1, [InlineKeyboardButton(text=TEXT.BUTTON_CABINET, callback_data="cabinet", style="primary")])
        if is_admin:
            kb_arr.append([InlineKeyboardButton(text=TEXT.ADMIN_PANEL, callback_data="admin_panel")])

        return InlineKeyboardMarkup(
            inline_keyboard=kb_arr
        )

    @classmethod
    def devices_keyboard(cls, devices: list[DeviceDto]) -> InlineKeyboardMarkup:
        keyboard = []
        for idx, device in enumerate(devices, start=1):
            label = f"Удалить {idx}"
            keyboard.append([InlineKeyboardButton(text=label, callback_data=f"device_revoke:{device.hwid}", style="danger")])
        keyboard.extend([
            [InlineKeyboardButton(text="🔄 Обновить список", callback_data="devices")],
            [InlineKeyboardButton(text="↩ Назад в «Моя Подписка»", callback_data="my_subscription", style="primary")]
        ])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)



    @staticmethod
    def info():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                # [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE, callback_data="guide")],
                [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE, url="https://file.shifrovichok.com/instructions", style="primary")],
                [InlineKeyboardButton(text="🧑‍💻Тех. Поддержка", url="https://t.me/shifrovichok_sup", style="primary")],
                [InlineKeyboardButton(text=TEXT.BUTTON_USAGE_POLICY, callback_data="usage_policy")],
                [InlineKeyboardButton(text=TEXT.BUTTON_MY_ID, callback_data="check_id")],
                [InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data='back_to_main')]
            ]
        )


    @staticmethod
    def guide():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE_PHONE, callback_data='phone_guide')],
                [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE_PC, callback_data='pc_guide')],
                [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE_TV, callback_data='tv_guide')],
                [InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data='info')]
            ]
        )

    @staticmethod
    def about():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_BACK, callback_data='back_to_main')]
            ]
        )

    @staticmethod
    def back_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_BACK, callback_data="back_to_main")]
            ]
        )


    @staticmethod
    def usage_policy():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🔒 Политика конфиденциальности", url="https://telegra.ph/Usloviya-ispolzovaniya-servisa-ShifrovichokVPN-08-08")],
                [InlineKeyboardButton(text="📄 Пользовательское соглашение", url="https://telegra.ph/Soglasie-na-obrabotku-personalnyh-dannyh-ShifrovichokVPN-08-08-3")],
                [InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data="info")]
            ]
        )

    @staticmethod
    def profile(sub_url: str = "", can_reissue: bool = False):

        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_SUBSCRIBE, callback_data="periods", style="success")],
                [InlineKeyboardButton(text=TEXT.BUTTON_DEVICES, callback_data="devices")],
                [InlineKeyboardButton(text=TEXT.BUTTON_PAYMENTS, callback_data="payments:0")],
                [InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data='back_to_main', style="primary")]
            ]
        )
        # С пустой ссылкой Telegram отклоняет всё сообщение целиком
        if sub_url:
            kb.inline_keyboard.insert(1, [InlineKeyboardButton(text="Подключить устройство", url=sub_url)])
        if can_reissue:
            kb.inline_keyboard.insert(-1, [InlineKeyboardButton(text=TEXT.BUTTON_REISSUE, callback_data="reissue")])
        return kb

    @staticmethod
    def reissue_confirm_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Да, перевыпустить", callback_data="reissue_yes", style="danger")],
                [InlineKeyboardButton(text="Отмена", callback_data="my_subscription")],
            ]
        )

    @staticmethod
    def to_subscription_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="↩ Назад в «Моя Подписка»", callback_data="my_subscription", style="primary")]
            ]
        )

    @staticmethod
    def payments_keyboard(buttons: list[tuple[str, int]], page: int, pages: int):
        keyboard = [
            [InlineKeyboardButton(text=label, callback_data=f"payment:{payment_id}:{page}")]
            for label, payment_id in buttons
        ]
        if pages > 1:
            nav = []
            if page > 0:
                nav.append(InlineKeyboardButton(text="◀️", callback_data=f"payments:{page - 1}"))
            nav.append(InlineKeyboardButton(text=f"{page + 1} / {pages}", callback_data="payments_noop"))
            if page < pages - 1:
                nav.append(InlineKeyboardButton(text="▶️", callback_data=f"payments:{page + 1}"))
            keyboard.append(nav)
        keyboard.append([InlineKeyboardButton(text="↩ Назад в «Моя Подписка»", callback_data="my_subscription", style="primary")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    @staticmethod
    def payment_details_keyboard(page: int):
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="↩ К списку платежей", callback_data=f"payments:{page}", style="primary")]
            ]
        )

    @staticmethod
    def referral_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_REFERRAL_LINK, callback_data="referral_link", style="success")],
                [InlineKeyboardButton(text=TEXT.BUTTON_REFERRAL_TERMS, callback_data="referral_terms")],
                [InlineKeyboardButton(text=TEXT.BUTTON_BACK, callback_data="back_to_main", style="primary")]
            ]
        )

    @staticmethod
    def referral_back_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data="referral", style="primary")]
            ]
        )

    @staticmethod
    def notice_keyboard(reset_traffic: bool = False):
        """Кнопки под уведомлениями о подписке."""
        keyboard = [[InlineKeyboardButton(text=TEXT.BUTTON_SUBSCRIBE, callback_data="periods", style="success")]]
        if reset_traffic:
            keyboard.insert(0, [InlineKeyboardButton(text="🔄 Сбросить трафик", callback_data="reset-traffic")])
        keyboard.append([InlineKeyboardButton(text=TEXT.BUTTON_SUBSCIPTION, callback_data="my_subscription")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    @staticmethod
    def promo_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=TEXT.BUTTON_BACK, callback_data="back_to_main")]]
        )

    @staticmethod
    def promo_done_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_SUBSCIPTION, callback_data="my_subscription", style="success")],
                [InlineKeyboardButton(text=TEXT.BUTTON_BACK, callback_data="back_to_main")],
            ]
        )

    # ========================= Админ: промокоды =========================

    @staticmethod
    def promo_list_keyboard(buttons: list[tuple[str, int]], page: int, pages: int):
        keyboard = [[InlineKeyboardButton(text=label, callback_data=f"adm_promo:show:{promo_id}")]
                    for label, promo_id in buttons]
        if pages > 1:
            nav = []
            if page > 0:
                nav.append(InlineKeyboardButton(text="◀️", callback_data=f"adm_promo:list:{page - 1}"))
            nav.append(InlineKeyboardButton(text=f"{page + 1} / {pages}", callback_data=f"adm_promo:list:{page}"))
            if page < pages - 1:
                nav.append(InlineKeyboardButton(text="▶️", callback_data=f"adm_promo:list:{page + 1}"))
            keyboard.append(nav)
        keyboard.append([InlineKeyboardButton(text="➕ Создать промокод", callback_data="adm_promo:new")])
        keyboard.append([InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data="admin_panel")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    @staticmethod
    def promo_card_keyboard(promo_id: int, is_active: bool):
        toggle = ("⛔ Отключить", "off") if is_active else ("✅ Включить", "on")
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=toggle[0], callback_data=f"adm_promo:{toggle[1]}:{promo_id}")],
                [InlineKeyboardButton(text="🔃 Обновить", callback_data=f"adm_promo:show:{promo_id}")],
                [InlineKeyboardButton(text="◀️ К списку", callback_data="adm_promo:list:0")],
            ]
        )

    @staticmethod
    def promo_step_keyboard(choices: list[tuple[str, str]], per_row: int = 3):
        """Шаг создания: готовые варианты и отмена. Своё значение админ присылает сообщением."""
        row = [InlineKeyboardButton(text=label, callback_data=f"adm_promo:pick:{value}") for label, value in choices]
        keyboard = [row[i:i + per_row] for i in range(0, len(row), per_row)]
        keyboard.append([InlineKeyboardButton(text="❌ Отмена", callback_data="adm_promo:list:0")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    @staticmethod
    def technical_placeholder():
        return KeyboardManager.back_keyboard()


    @staticmethod
    def period_keyboard(tariffs: list[Tariff]):
        keyboard = [
            [InlineKeyboardButton(text=tariff_label(t), callback_data=f"subscription_{t.plan}")]
            for t in tariffs
        ]
        keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="my_subscription")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    @staticmethod
    def traffic_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="5 ГБ — 30₽", callback_data="traffic_5")],
                [InlineKeyboardButton(text="10 ГБ —  50₽", callback_data="traffic_10")],
                [InlineKeyboardButton(text="20 ГБ — 90 ₽", callback_data="traffic_20")],
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="my_subscription")],
            ]
        )

    @staticmethod
    def method_keyboard(transaction_type: str, value: str):
        return InlineKeyboardMarkup(
            inline_keyboard=[
                # [InlineKeyboardButton(text="💳 Банковская карта", callback_data=f"platega_card_{period}")],
                [InlineKeyboardButton(text="📲 СБП / QR-код (Platega)", callback_data=f"platega_sbp_{transaction_type}_{value}")],
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="my_subscription")],
            ]
        )

    @staticmethod
    def telegram_proxies():
        proxy_list = config.TELEGRAM_PROXY
        inline_keyboard = [
                [InlineKeyboardButton(text=f"Прокси №{i+1}", url=proxy_list[i])] for i in range(len(proxy_list))
            ]
        inline_keyboard.append(
                [InlineKeyboardButton(text=TEXT.BUTTON_BACK, callback_data='back_to_main')]
        )
        return InlineKeyboardMarkup(
            inline_keyboard=inline_keyboard
        )


    # ============================ Admin ================================

    @staticmethod
    def admin_panel_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.USER_SEARCH, callback_data='admin_sub')],
                [InlineKeyboardButton(text=TEXT.SUB_LIST, callback_data='back_to_main')],
                [InlineKeyboardButton(text=TEXT.EXPORT_SUBS, callback_data='admin_export')],
                [InlineKeyboardButton(text=TEXT.BUTTON_PRICES, callback_data='admin_prices')],
                [InlineKeyboardButton(text=TEXT.BUTTON_ADMIN_PROMO, callback_data='adm_promo:list:0')],
                [InlineKeyboardButton(text=TEXT.BUTTON_BACKUP, callback_data='admin_backup')],
                [InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data='back_to_main')]
            ]
        )

    @staticmethod
    def admin_back_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data="admin_panel")]]
        )

    @staticmethod
    def user_card_keyboard(tg_id: int, state: str | None):
        """state: none - подписки нет, active, disabled, None - узнать не удалось."""
        def button(label: str, action: str):
            return InlineKeyboardButton(text=label, callback_data=f"adm_sub:{action}:{tg_id}")

        keyboard = []
        if state == "none":
            keyboard.append([button("➕ Выдать подписку", "create")])
        elif state:
            toggle = button("⛔ Отключить", "disable") if state == "active" else button("✅ Включить", "enable")
            keyboard.append([button("🔄 Продлить", "renew"), toggle])
        if state in ("active", "disabled"):
            keyboard.append([button(TEXT.BUTTON_REISSUE, "reissue")])
        keyboard.append([button("🔃 Обновить", "show")])
        keyboard.append([InlineKeyboardButton(text="🔎 Другой пользователь", callback_data="admin_sub")])
        keyboard.append([InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data="admin_panel")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    @staticmethod
    def admin_reissue_keyboard(tg_id: int):
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Да, перевыпустить", callback_data=f"adm_sub:reissue:{tg_id}:yes",
                                      style="danger")],
                [InlineKeyboardButton(text="❌ Отмена", callback_data=f"adm_sub:show:{tg_id}")],
            ]
        )

    @staticmethod
    def admin_period_keyboard(action: str, tg_id: int, plans: list[str]):
        buttons = [
            InlineKeyboardButton(text=plan_label(p), callback_data=f"adm_sub:{action}:{tg_id}:{p}")
            for p in plans
        ]
        keyboard = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
        keyboard.append([InlineKeyboardButton(text="❌ Отмена", callback_data=f"adm_sub:show:{tg_id}")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    @staticmethod
    def prices_keyboard(tariffs: list[Tariff]):
        keyboard = [
            [InlineKeyboardButton(text=f"✏️ {tariff_label_admin(t)}", callback_data=f"admin_price:{t.id}")]
            for t in tariffs
        ]
        keyboard.append([InlineKeyboardButton(text="➕ Добавить тариф", callback_data="admin_price_add")])
        keyboard.append([InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data="admin_panel")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    @staticmethod
    def price_edit_keyboard(tariff_id: int):
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🗑 Удалить тариф", callback_data=f"admin_price_del:{tariff_id}",
                                      style="danger")],
                [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_price_cancel")],
            ]
        )

    @staticmethod
    def price_delete_keyboard(tariff_id: int):
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Да, удалить", callback_data=f"admin_price_del:{tariff_id}:yes",
                                      style="danger")],
                [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_price_cancel")],
            ]
        )

    @staticmethod
    def plans_keyboard(plans: list[str]):
        keyboard = [
            [InlineKeyboardButton(text=plan_label(p), callback_data=f"admin_plan:{p}")]
            for p in plans
        ]
        keyboard.append([InlineKeyboardButton(text="❌ Отмена", callback_data="admin_price_cancel")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    @staticmethod
    def cancel_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_price_cancel")]
            ]
        )

    @classmethod
    def channel_keyboard(cls, CHANNEL_URL:str):
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Перейти в канал", url=CHANNEL_URL)],
            [InlineKeyboardButton(
                text="✅ Проверить подписку",
                callback_data="check_channel_sub",
            )],
        ])