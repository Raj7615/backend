from pydantic import BaseModel


class FarmerProfileCreate(BaseModel):
    detail: str = "Deprecated schema"


class FarmerProfileRead(BaseModel):
    detail: str = "Deprecated schema"


class DashboardSummary(BaseModel):
    detail: str = "Deprecated schema"
