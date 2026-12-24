"""Проверки перед действиями клиента: чёрный список и лимит ссылок на оплату."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from backend.api.endpoints.accounts import verify_internal
from backend.api.resolve import account_by_id, account_by_tg

router = APIRouter(prefix="/access", tags=["Access"], dependencies=[Depends(verify_internal)])


class PaymentAccess(BaseModel):
    tg_id: Optional[int] = None
    client_id: Optional[int] = None


@router.get("/{tg_id}")
async def access(tg_id: int, request: Request, notify: bool = True):
    blacklist = request.app.state.blacklist
    blocked = blacklist.blocked(tg_id)
    if blocked and notify:
        blacklist.notify(tg_id, "обратился к боту")
    return {"blocked": blocked}


@router.post("/payment")
async def payment_access(data: PaymentAccess, request: Request):
    """Вызывает payment перед созданием ссылки. Разрешение сразу расходует попытку."""
    blacklist = request.app.state.blacklist
    if data.client_id is not None:
        account = await account_by_id(request, data.client_id)
        tg_id = account.tgId
    elif data.tg_id is not None:
        account, tg_id = None, data.tg_id
    else:
        raise HTTPException(status_code=422, detail="tg_id or client_id is required")

    if blacklist.blocked(tg_id):
        blacklist.notify(tg_id, "пытался оплатить")
        return {"allowed": False, "reason": "blacklisted", "retry_after": 0}

    # Лимит общий для бота и сайта, поэтому считается по клиенту, а не по tg_id
    account = account or await account_by_tg(request, tg_id, create=True)
    wait = request.app.state.payment_limiter.take(account.clientId)
    return {"allowed": not wait, "reason": "rate_limit" if wait else None, "retry_after": wait}
