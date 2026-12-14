from pydantic import BaseModel, Field, HttpUrl, field_validator
from typing import Optional
from datetime import datetime

VISIBILITIES = ("workspace", "private")


class ContextShare(BaseModel):
    type: str = Field(..., description="Type of shared context, e.g., page, document, highlight")
    title: str = Field(..., min_length=1, description="Title of the context item")
    url: Optional[str] = Field(None, description="URL of the webpage, if applicable")
    text_content: Optional[str] = Field(None, description="Extracted page text or highlight text")
    metadata: Optional[dict] = Field(default_factory=dict, description="Additional context metadata")
    visibility: str = Field(
        default="workspace",
        description="'workspace' for every member, 'private' for the author and workspace admins",
    )

    @field_validator("visibility")
    @classmethod
    def _known_visibility(cls, value: str) -> str:
        if value not in VISIBILITIES:
            raise ValueError(f"visibility must be one of {', '.join(VISIBILITIES)}")
        return value


class ContextVisibilityUpdate(BaseModel):
    visibility: str

    @field_validator("visibility")
    @classmethod
    def _known_visibility(cls, value: str) -> str:
        if value not in VISIBILITIES:
            raise ValueError(f"visibility must be one of {', '.join(VISIBILITIES)}")
        return value

class ContextResponse(BaseModel):
    context_id: str
    workspace_id: Optional[str] = None
    type: str
    title: str
    url: Optional[str] = None
    summary: Optional[str] = None
    created_by: str
    created_at: datetime
    metadata: Optional[dict] = None
    visibility: str = "workspace"

    class Config:
        from_attributes = True
