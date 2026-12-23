import asyncio
import smtplib
import ssl
from email.message import EmailMessage

from .config import Config


def _send(config: Config, to: str, code: str) -> None:
    message = EmailMessage()
    message["From"] = config.SMTP_FROM
    message["To"] = to
    message["Subject"] = f"Код входа: {code}"
    message.set_content(
        f"Ваш код для входа в личный кабинет: {code}\n\n"
        "Код действует 10 минут. Никому его не сообщайте.\n"
        "Если вы не запрашивали код, просто не отвечайте на это письмо."
    )
    context = ssl.create_default_context()
    if config.SMTP_PORT == 465:
        smtp = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=15, context=context)
    else:
        smtp = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15)
    with smtp:
        if config.SMTP_PORT != 465 and config.SMTP_STARTTLS:
            smtp.starttls(context=context)
        if config.SMTP_USER:
            smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
        smtp.send_message(message)


async def send_code(config: Config, to: str, code: str) -> None:
    await asyncio.to_thread(_send, config, to, code)
