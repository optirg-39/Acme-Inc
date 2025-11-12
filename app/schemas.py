from pydantic import BaseModel
from typing import Optional


class UploadResponse(BaseModel):
    task_id: str


class ProgressResponse(BaseModel):
    task_id: str
    percent: int
    status: str
    detail: Optional[str] = None
