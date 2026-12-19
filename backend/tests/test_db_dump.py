import gzip
import unittest
from unittest.mock import AsyncMock, patch

from backend.scheduledtasks import db_dump
from backend.scheduledtasks.db_dump import DbDumpTaskHandler

DATABASE_URL = "postgresql+asyncpg://user:pass@db:5432/mydb?ssl=disable"


class FakeProc:
    def __init__(self, returncode=0, stdout=b"", stderr=b""):
        self.returncode = returncode
        self._stdout = stdout
        self._stderr = stderr

    async def communicate(self):
        return self._stdout, self._stderr


class SendDumpTests(unittest.IsolatedAsyncioTestCase):

    async def test_success_sends_gzipped_dump(self):
        tg_bot = AsyncMock()
        proc = FakeProc(stdout=b"CREATE TABLE t();")
        with patch.object(
            db_dump.asyncio, "create_subprocess_exec", AsyncMock(return_value=proc)
        ) as exec_mock:
            result = await DbDumpTaskHandler.send_dump(
                database_url=DATABASE_URL, tg_bot=tg_bot, tg_id=123
            )

        self.assertTrue(result)
        args = exec_mock.call_args.args
        self.assertEqual(args[0], "pg_dump")
        self.assertEqual(args[args.index("--format") + 1], "custom")
        self.assertIn("db", args)
        self.assertIn("mydb", args)
        self.assertEqual(exec_mock.call_args.kwargs["env"]["PGPASSWORD"], "pass")

        tg_bot.send_db_dump.assert_awaited_once()
        kwargs = tg_bot.send_db_dump.await_args.kwargs
        self.assertEqual(kwargs["tg_id"], 123)
        self.assertEqual(gzip.decompress(kwargs["content"]), b"CREATE TABLE t();")
        self.assertTrue(kwargs["filename"].endswith(".dump.gz"))

    async def test_pg_dump_failure_does_not_send(self):
        tg_bot = AsyncMock()
        proc = FakeProc(returncode=1, stderr=b"connection refused")
        with patch.object(
            db_dump.asyncio, "create_subprocess_exec", AsyncMock(return_value=proc)
        ):
            result = await DbDumpTaskHandler.send_dump(
                database_url=DATABASE_URL, tg_bot=tg_bot, tg_id=123
            )

        self.assertFalse(result)
        tg_bot.send_db_dump.assert_not_awaited()

    async def test_oversize_dump_notifies_admin(self):
        tg_bot = AsyncMock()
        proc = FakeProc(stdout=b"CREATE TABLE t();")
        with patch.object(
            db_dump.asyncio, "create_subprocess_exec", AsyncMock(return_value=proc)
        ), patch.object(db_dump, "TELEGRAM_BOT_UPLOAD_LIMIT", 1):
            result = await DbDumpTaskHandler.send_dump(
                database_url=DATABASE_URL, tg_bot=tg_bot, tg_id=123
            )

        self.assertFalse(result)
        tg_bot.send_db_dump.assert_not_awaited()
        tg_bot.admin_notify.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
