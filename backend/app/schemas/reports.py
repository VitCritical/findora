from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ReportCategory = Literal[
    "electronics",
    "wallet_id",
    "keys",
    "bags",
    "accessories",
    "books",
    "clothing",
    "other",
]
ReportType = Literal["lost", "found"]


class ReportCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    description: str = Field(..., min_length=10, max_length=2000)
    private_details: str | None = Field(default=None, max_length=1000)
    category: ReportCategory
    location_zone: str = Field(..., min_length=2, max_length=100)
    location_detail: str | None = Field(default=None, max_length=200)
    occurred_at: datetime
    image_paths: list[str] = Field(default_factory=list, max_length=3)


class ReportPublicResponse(BaseModel):
    id: str
    report_type: ReportType
    user_id: str
    title: str
    description: str
    category: ReportCategory
    location_zone: str
    location_detail: str | None = None
    occurred_at: datetime
    status: str
    created_at: datetime
    image_paths: list[str] = Field(default_factory=list)


class ReportOwnerResponse(ReportPublicResponse):
    private_details: str | None = None

