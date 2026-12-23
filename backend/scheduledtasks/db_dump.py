import asyncio
import gzip
import logging
import os
from datetime import datetime, UTC

from sqlalchemy.engine import make_url

from backend.services.TgBot import TgBot

logger = logging.getLogger("DbDump Handler")
logger.setLevel(logging.INFO)

# Лимит отправки файла ботом через Telegram Bot API
TELEGRAM_BOT_UPLOAD_LIMIT = 50 * 1024 * 1024


class DbDumpTaskHandler:

    @staticmethod
    async def send_dump(database_url: str, tg_bot: TgBot, tg_id: int) -> bool:
        """Создаёт дамп БД и отправляет его через бота. True, если дамп отправлен."""
        logger.info("Started db dump for tg_id=%s", tg_id)

        url = make_url(database_url)
        # custom-формат: plain SQL не восстанавливается через pg_restore
        cmd = [
            "pg_dump",
            "--format", "custom",
            "--host", url.host or "localhost",
            "--port", str(url.port or 5432),
            "--username", url.username or "postgres",
            "--dbname", url.database or "",
            "--no-owner",
            "--no-privileges",
        ]
        env = {**os.environ, "PGPASSWORD": url.password or ""}

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            stdout, stderr = await proc.communicate()
        except Exception:
            logger.exception("pg_dump failed to start")
            return False

        if proc.returncode != 0:
            logger.error(
                "pg_dump exited with %s: %s",
                proc.returncode,
                stderr.decode(errors="replace"),
            )
            return False

        dump = gzip.compress(stdout)
        logger.info("dump created: %s bytes (gzip)", len(dump))

        if len(dump) > TELEGRAM_BOT_UPLOAD_LIMIT:
            logger.error("dump too large for Telegram: %s bytes", len(dump))
            await tg_bot.admin_notify(
                f"⚠️ Дамп БД не отправлен: размер {len(dump)} байт превышает лимит Telegram (50 МБ)"
            )
            return False

        filename = f"dump_{datetime.now(UTC):%Y%m%d_%H%M}.dump.gz"
        status = await tg_bot.send_db_dump(tg_id=tg_id, filename=filename, content=dump)
        if status:
            logger.info("dump sent to tg_id=%s", tg_id)
        else:
            logger.error("dump send to tg_id=%s failed", tg_id)
        return status
