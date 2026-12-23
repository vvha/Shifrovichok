"""Вход через Telegram: OpenID Connect, Authorization Code + PKCE."""
import base64
import hashlib
import secrets
from urllib.parse import urlencode

import httpx
import jwt

from .config import Config


class TelegramLogin:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.redirect_uri = f"{config.WEB_URL}/api/auth/telegram/callback"
        self._keys: dict[str, jwt.PyJWK] = {}

    def start(self) -> tuple[str, str, str]:
        """(адрес для перехода, state, code_verifier)"""
        state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        query = urlencode({
            "client_id": self.config.TELEGRAM_CLIENT_ID, "redirect_uri": self.redirect_uri,
            "response_type": "code", "scope": "openid profile", "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256",
        })
        return f"{self.config.TELEGRAM_ISSUER}/auth?{query}", state, verifier

    async def _signing_key(self, client: httpx.AsyncClient, token: str) -> jwt.PyJWK:
        """
        Ключ подписи по kid из токена. jwt.PyJWKClient не подходит: Telegram отдаёт список
        ключей в gzip, а тот скачивает через urllib, который ответ не распаковывает.
        """
        kid = jwt.get_unverified_header(token).get("kid")
        if kid not in self._keys:
            response = await client.get(f"{self.config.TELEGRAM_ISSUER}/.well-known/jwks.json")
            response.raise_for_status()
            self._keys = {key.key_id: key for key in jwt.PyJWKSet.from_dict(response.json()).keys}
        if kid not in self._keys:
            raise jwt.InvalidTokenError(f"Неизвестный ключ подписи: {kid}")
        return self._keys[kid]

    async def finish(self, code: str, verifier: str) -> int:
        """Меняет code на id_token, проверяет подпись и возвращает числовой id пользователя."""
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                f"{self.config.TELEGRAM_ISSUER}/token",
                auth=(self.config.TELEGRAM_CLIENT_ID, self.config.TELEGRAM_CLIENT_SECRET),
                data={"grant_type": "authorization_code", "code": code, "redirect_uri": self.redirect_uri,
                      "client_id": self.config.TELEGRAM_CLIENT_ID, "code_verifier": verifier},
            )
            response.raise_for_status()
            token = response.json()["id_token"]
            key = await self._signing_key(client, token)
        claims = jwt.decode(
            token, key.key, algorithms=["RS256", "ES256"],
            audience=self.config.TELEGRAM_CLIENT_ID, issuer=self.config.TELEGRAM_ISSUER,
            options={"require": ["exp", "iat", "aud", "iss"]},
        )
        return int(claims["id"])
