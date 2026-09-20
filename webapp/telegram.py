"""Бот для отправки: выгрузки, сообщений и рассылок. Ходит в Telegram через тот же прокси, что и основной бот."""
from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession

from . import config


def make_bot() -> Bot:
    if config.USE_PROXY and config.TELEGRAM_PROXY_FOR_BOT:
        return Bot(token=config.BOT_TOKEN, session=AiohttpSession(proxy=config.TELEGRAM_PROXY_FOR_BOT))
    return Bot(token=config.BOT_TOKEN)
