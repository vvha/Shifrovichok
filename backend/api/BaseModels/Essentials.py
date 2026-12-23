from pydantic import BaseModel


class BackupRequest(BaseModel):
    tg_id: int