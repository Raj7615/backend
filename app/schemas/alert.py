from pydantic import BaseModel


class AlertRead(BaseModel):
    detail: str = "Deprecated schema"


class AlertMarkRead(BaseModel):
    is_read: bool = True
