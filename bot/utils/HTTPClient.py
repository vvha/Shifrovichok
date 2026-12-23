import httpx
import logging
from typing import Optional, Dict, Any
from httpx import HTTPError, TimeoutException

logger = logging.getLogger(__name__)


class HTTPClient:
    def __init__(self, secret_token: str, base_url: str = None, timeout: int = 30):
        self.secret_token = secret_token
        self.base_url = base_url
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                # Простаивающее соединение закрываем раньше, чем это сделает uvicorn (5 с)
                limits=httpx.Limits(max_keepalive_connections=10, keepalive_expiry=3)
            )
            # Заголовок устанавливается один раз при создании клиента
            self._client.headers.update({"X-Secret-Token": self.secret_token})
        return self._client

    # Один экземпляр HTTPClient обслуживает все апдейты бота одновременно, поэтому
    # выход из `async with` не закрывает соединения: ими могут пользоваться другие.
    async def __aenter__(self):
        self._get_client()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass

    async def aclose(self) -> None:
        if self._client:
            await self._client.aclose()

    async def request(
            self,
            url: str,
            method: str = "GET",
            json: Optional[Dict] = None,
            params: Optional[Dict] = None,
            headers: Optional[Dict] = None,
            timeout: Optional[int] = None
    ) -> httpx.Response | None:
        """Универсальный метод для всех запросов"""
        try:
            response = await self._get_client().request(
                method=method,
                url=url,
                json=json,
                params=params,
                headers=headers,  # только для этого запроса
                timeout=timeout or self.timeout
            )

            # Проверяем статус ответа
            if 200 <= response.status_code < 300:
                logger.info(f"Request successful: {method} {url} -> {response.status_code}")
                return response
            else:
                logger.error(f"Request failed: {method} {url} -> {response.status_code} - {response.text}")
                return response

        except TimeoutException as e:
            logger.error(f"Timeout error: {method} {url} - {e}")
            return None
        except HTTPError as e:
            logger.error(f"HTTP error: {method} {url} - {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error: {method} {url} - {e}")
            return None

    # Удобные методы-обертки
    async def get(self, url: str, params: Optional[Dict] = None, **kwargs) -> httpx.Response | None:
        return await self.request(url=url, method="GET", params=params, **kwargs)

    async def post(self, url: str, json: Optional[Dict] = None, **kwargs) -> httpx.Response | None:
        return await self.request(url=url, method="POST", json=json, **kwargs)

    async def put(self, url: str, json: Optional[Dict] = None, **kwargs) -> httpx.Response | None:
        return await self.request(url=url, method="PUT", json=json, **kwargs)

    async def delete(self, url: str, **kwargs) -> httpx.Response | None:
        return await self.request(url=url, method="DELETE", **kwargs)

    async def patch(self, url: str, json: Optional[Dict] = None, **kwargs) -> httpx.Response | None:
        return await self.request(url=url, method="PATCH", json=json, **kwargs)


# Использование
# async def main():
#     async with BackendClient(
#             secret_token=config.BACKEND_X_SECRET_KEY,
#             base_url="http://localhost:5000"
#     ) as backend:
#         # Все методы доступны
#         data = await backend.get("/subscriptions/123")
#         result = await backend.post("/subscriptions", json={"tg_id": 123})
#         updated = await backend.put("/subscriptions/123", json={"status": "active"})
#         deleted = await backend.delete("/subscriptions/123")