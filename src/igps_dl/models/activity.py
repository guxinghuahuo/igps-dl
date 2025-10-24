from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, List

class ActivityRow(BaseModel):
    id: str
    rideId: int
    exerciseType: int
    title: str
    startTime: str  # 例 "2025.10.17"
    rideDistance: float
    totalMovingTime: float
    avgSpeed: float
    totalAscent: Optional[float] = None

class ActivityListResp(BaseModel):
    pageNo: int
    pageSize: int
    totalPage: int
    totalRows: int
    rows: List[ActivityRow] = Field(default_factory=list)

class ActivityDetail(BaseModel):
    rideId: int
    startTime: str  # "YYYY-MM-DD HH:MM:SS"
    title: str
    rideDistance: int
    totalAscent: Optional[int] = None
    fitUrl: Optional[str] = None
