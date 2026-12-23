"""Хэширование паролей: scrypt из стандартной библиотеки, параметры хранятся вместе с хэшем."""
import asyncio
import base64
import hashlib
import hmac
import secrets

N, R, P = 2 ** 14, 8, 5


def _hash(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=64 * 1024 * 1024)


def _make(password: str) -> str:
    salt = secrets.token_bytes(16)
    encode = lambda value: base64.b64encode(value).decode()
    return f"scrypt${N}${R}${P}${encode(salt)}${encode(_hash(password, salt, N, R, P))}"


def _check(password: str, stored: str) -> bool:
    _, n, r, p, salt, digest = stored.split("$")
    return hmac.compare_digest(_hash(password, base64.b64decode(salt), int(n), int(r), int(p)), base64.b64decode(digest))


# Для несуществующих адресов: ответ занимает столько же времени
DUMMY = _make(secrets.token_urlsafe(16))


async def make_hash(password: str) -> str:
    return await asyncio.to_thread(_make, password)


async def check(password: str, stored: str | None) -> bool:
    result = await asyncio.to_thread(_check, password, stored or DUMMY)
    return result and stored is not None
