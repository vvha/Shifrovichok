from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, WebAppInfo
from .config import Config

config = Config()

class TEXT:

    BUTTON_SUBSCIPTION = "🔐Моя подписка"
    BUTTON_SUBSCRIBE = "💳 Оформить/продлить подписку"
    BUTTON_TRAFFIC = "🌐 Докупить трафик"
    BUTTON_TRIAL = "Пробная подписка"

    BUTTON_INFO = "ℹ️ Информация"
    BUTTON_GUIDE = "📖 Инструкция по использованию"
    BUTTON_USAGE_POLICY = "📄 Правила и документы"
    BUTTON_SUPPORT = "👨‍💻 Тех. Поддержка"

    BUTTON_PROXIES = "🔓 Прокси для Telegram"

    BUTTON_BACK = "🔙 Назад в главное меню"

    BUTTON_PREVIOUS = "↩️ Назад"

    BUTTON_GUIDE_PHONE = "Телефон (Android/iOS) 📱"
    BUTTON_GUIDE_PC = "Компьютер (Windows) 💻"
    BUTTON_GUIDE_TV = "ТВ (Android TV) 📺"

    ADMIN_PANEL = "⚙️ Админ-панель"

    USER_SEARCH = "🔎 Поиск пользователя"
    SUB_LIST = "📋 Список подписок"
    EXPORT_SUBS = "📤 Выгрузить подписки"


class KeyboardManager:

    @staticmethod
    def main_keyboard(is_admin=False, has_sub=True):
        sub_row = [InlineKeyboardButton(text=TEXT.BUTTON_SUBSCIPTION, callback_data="my_subscription", style="success")]
        if not has_sub:
            sub_row.append(InlineKeyboardButton(text=TEXT.BUTTON_TRIAL, callback_data="trial", style="success"))
        kb_arr = [
                sub_row,
                [InlineKeyboardButton(text=TEXT.BUTTON_INFO, callback_data="info", style="primary")],
                [InlineKeyboardButton(text=TEXT.BUTTON_PROXIES, callback_data="tg_proxy")]
            ]
        webapp_url = config.WEBAPP_URL or ""
        if is_admin and webapp_url.startswith("https://"):
            kb_arr.append([InlineKeyboardButton(
                text=TEXT.ADMIN_PANEL,
                web_app=WebAppInfo(url=webapp_url),
            )])

        return InlineKeyboardMarkup(
            inline_keyboard=kb_arr
        )

    @staticmethod
    def info():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                # [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE, callback_data="guide")],
                [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE, url="https://file.shifrovichok.com/instructions")],
                [InlineKeyboardButton(text=TEXT.BUTTON_USAGE_POLICY, callback_data="usage_policy")],
                [InlineKeyboardButton(text="🧑‍💻Тех. Поддержка", url="https://t.me/shifrsupport")],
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
    def profile(sub_url: str = ""):

        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_SUBSCRIBE, callback_data="periods")],
                [InlineKeyboardButton(text=TEXT.BUTTON_TRAFFIC, callback_data="traffic")],
                [InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data='back_to_main')]
            ]
        )
        # if sub_url:
        #     happ_sub_url = "happ://add/" + sub_url
        #     kb.inline_keyboard.append([InlineKeyboardButton(text="вставить в Happ", url=happ_sub_url))])
        return kb

    @staticmethod
    def technical_placeholder():
        return KeyboardManager.back_keyboard()


    @staticmethod
    def period_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="1 месяц — 179 ₽", callback_data="subscription_1")],
                [InlineKeyboardButton(text="3 месяца — 499 ₽", callback_data="subscription_3")],
                [InlineKeyboardButton(text="6 месяцев — 859 ₽", callback_data="subscription_6")],
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="my_subscription")],
            ]
        )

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
    def method_keyboard(transaction_type:str, value: str):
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
                [InlineKeyboardButton(text=TEXT.USER_SEARCH, callback_data='back_to_main')],
                [InlineKeyboardButton(text=TEXT.SUB_LIST, callback_data='back_to_main')],
                [InlineKeyboardButton(text=TEXT.EXPORT_SUBS, callback_data='back_to_main')],
                [InlineKeyboardButton(text=TEXT.BUTTON_PREVIOUS, callback_data='back_to_main')]
            ]
        )