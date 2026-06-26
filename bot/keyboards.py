from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton
from .config import Config

config = Config()

class TEXT:

    BUTTON_SUBSCIPTION = "🔑 Моя подписка"
    BUTTON_SUBSCRIBE = "💳 Оформить подписку"
    BUTTON_GUIDE = "📖 Инструкция по использованию"
    BUTTON_USAGE_POLICY = "📜 Политика использования"
    BUTTON_SUPPORT = "👨‍💻 Техническая поддержка"
    BUTTON_PROXIES = "🔓 Прокси для Telegram"

    BUTTON_BACK = "🔙 Назад в главное меню"

    BUTTON_GUIDE_PHONE = "Телефон (Android/iOS) 📱"
    BUTTON_GUIDE_PC = "Компьютер (Windows) 💻"
    BUTTON_GUIDE_TV = "ТВ (Android TV) 📺"


class KeyboardManager:

    @staticmethod
    def main_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_SUBSCIPTION, callback_data="my_subscription")],
                [InlineKeyboardButton(text=TEXT.BUTTON_SUBSCRIBE, callback_data="subscribe")],
                [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE, callback_data="guide")],
                [InlineKeyboardButton(text=TEXT.BUTTON_USAGE_POLICY, callback_data="usage_policy")],
                [InlineKeyboardButton(text=TEXT.BUTTON_SUPPORT, callback_data="support")],
                [InlineKeyboardButton(text=TEXT.BUTTON_PROXIES, callback_data="tg_proxy")]
            ]
        )

    @staticmethod
    def guide():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE_PHONE, callback_data='phone_guide')],
                [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE_PC, callback_data='pc_guide')],
                [InlineKeyboardButton(text=TEXT.BUTTON_GUIDE_TV, callback_data='tv_guide')],
                [InlineKeyboardButton(text=TEXT.BUTTON_BACK, callback_data='back_to_main')]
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
    def support():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Перейти в чат с поддрежкой", url="https://t.me/shifrsupport")],
                [InlineKeyboardButton(text=TEXT.BUTTON_BACK, callback_data="back_to_main")]
            ]
        )

    @staticmethod
    def profile():
        return KeyboardManager.back_keyboard()

    @staticmethod
    def technical_placeholder():
        return KeyboardManager.back_keyboard()

    @staticmethod
    def payment_tribute():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="💳 Оформить через Tribute", url="https://t.me/tribute/app?startapp=sF0H")],
                [InlineKeyboardButton(text="🏦 СБП", callback_data="periods")],
                [InlineKeyboardButton(text=TEXT.BUTTON_BACK, callback_data="back_to_main")]
            ]
        )

    @staticmethod
    def period_keyboard():
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="1 месяц — 179 ₽", callback_data="period_1")],
                [InlineKeyboardButton(text="3 месяца — 499 ₽", callback_data="period_3")],
                [InlineKeyboardButton(text="6 месяцев — 999 ₽", callback_data="period_6")],
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="subscribe")],
            ]
        )

    @staticmethod
    def method_keyboard(period: str):
        return InlineKeyboardMarkup(
            inline_keyboard=[
                # [InlineKeyboardButton(text="💳 Банковская карта", callback_data=f"platega_card_{period}")],
                [InlineKeyboardButton(text="📲 СБП / QR-код (Platega)", callback_data=f"platega_sbp_{period}")],
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="periods")],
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