from __future__ import annotations

from typing import Any
import httpx


class AsyncHTTPClient:
    def __init__(
        self,
        base_url: str,
        secret_token: str,
        *,
        timeout: float = 30.0,
        verify: bool = True,
        headers: dict[str, str] | None = None,
    ) -> None:
        self._secret_token = secret_token
        default_headers = {
            "X-Secret-Token": secret_token,
            "Accept": "application/json",
        }
        if headers:
            default_headers.update(headers)

        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers=default_headers,
            timeout=timeout,
            verify=verify,
        )

    async def __aenter__(self) -> "AsyncHTTPClient":
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    async def close(self) -> None:
        await self._client.aclose()

    async def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        headers = kwargs.pop("headers", None) or {}
        headers.setdefault("X-Secret-Token", self._secret_token)

        response = await self._client.request(method, url, headers=headers, **kwargs)
        response.raise_for_status()
        return response

    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self._request("GET", url, **kwargs)

    async def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self._request("POST", url, **kwargs)

    async def put(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self._request("PUT", url, **kwargs)

    async def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self._request("PATCH", url, **kwargs)

    async def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self._request("DELETE", url, **kwargs)

    async def get_json(self, url: str, **kwargs: Any) -> Any:
        return (await self.get(url, **kwargs)).json()

    async def post_json(self, url: str, json: Any = None, **kwargs: Any) -> Any:
        return (await self.post(url, json=json, **kwargs)).json()

    async def put_json(self, url: str, json: Any = None, **kwargs: Any) -> Any:
        return (await self.put(url, json=json, **kwargs)).json()

    async def patch_json(self, url: str, json: Any = None, **kwargs: Any) -> Any:
        return (await self.patch(url, json=json, **kwargs)).json()