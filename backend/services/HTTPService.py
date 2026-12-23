from typing import Any

import httpx


class HTTPService:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Secret-Token": self.token,
        }

    async def _request(self,method: str,path: str,**kwargs: Any) -> Any:
        url = f"{self.base_url}/{path.lstrip('/')}"

        async with httpx.AsyncClient(
            headers=self._headers(),
            timeout=30.0,
        ) as client:
            response = await client.request(
                method=method,
                url=url,
                **kwargs,
            )
        response.raise_for_status()

        if not response.content:
            return None

        return response.json()

    async def get(self, path: str, *, params: dict[str, Any] | None = None) -> Any:
        return await self._request(
            "GET",
            path,
            params=params,
        )

    async def post( self, path: str, *, data: Any | None = None, params: dict[str, Any] | None = None) -> Any:
        return await self._request(
            "POST",
            path,
            json=data,
            params=params,
        )

    async def post_file(
        self,
        path: str,
        *,
        data: dict[str, Any],
        files: dict[str, Any],
        timeout: float = 120.0,
    ) -> Any:
        url = f"{self.base_url}/{path.lstrip('/')}"
        # Content-Type выставит httpx сам (multipart boundary)
        headers = {k: v for k, v in self._headers().items() if k != "Content-Type"}

        async with httpx.AsyncClient(
            headers=headers,
            timeout=timeout,
        ) as client:
            response = await client.post(
                url,
                data=data,
                files=files,
            )
        response.raise_for_status()

        if not response.content:
            return None

        return response.json()

    async def put(self,path: str,*,data: Any | None = None,params: dict[str, Any] | None = None) -> Any:
        return await self._request(
            "PUT",
            path,
            json=data,
            params=params,
        )

    async def patch(self, path: str, *, data: Any | None = None, params: dict[str, Any] | None = None) -> Any:
        return await self._request(
            "PATCH",
            path,
            json=data,
            params=params,
        )

    async def delete( self, path: str, *, params: dict[str, Any] | None = None, data: Any | None = None) -> Any:
        return await self._request(
            "DELETE",
            path,
            params=params,
            json=data,
        )