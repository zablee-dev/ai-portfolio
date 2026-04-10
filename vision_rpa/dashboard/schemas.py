from __future__ import annotations

from pydantic import BaseModel, Field


class ManualRowInput(BaseModel):
    name: str
    email: str
    city: str


class ManualRowsRequest(BaseModel):
    rows: list[ManualRowInput] = Field(default_factory=list)


class StartRequest(BaseModel):
    browser: str
    workflow_path: str
