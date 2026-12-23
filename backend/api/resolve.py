from fastapi import Request, HTTPException

from backend.services.interfaces import AccountDto


async def account_by_tg(request: Request, tg_id: int, create: bool = False) -> AccountDto:
    db = request.app.state.db
    account = await db.get_account(tg_id=tg_id)
    if account is None and create:
        await db.add_client(tg_id=tg_id)
        account = await db.get_account(tg_id=tg_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return account


async def account_by_id(request: Request, client_id: int) -> AccountDto:
    account = await request.app.state.db.get_account(client_id=client_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return account
