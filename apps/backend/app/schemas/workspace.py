from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="The name of the workspace")
    description: Optional[str] = Field(None, max_length=255, description="Workspace description")

class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=255)


class WorkspaceJoin(BaseModel):
    invite_code: str = Field(
        ...,
        min_length=8,
        description="Invitation token from the workspace owner or an admin. A workspace id is not accepted.",
    )


class InviteCreate(BaseModel):
    role: str = Field(default="member", description="member or admin. Owner is not invitable")
    expires_in_seconds: int = Field(default=7 * 24 * 3600, ge=60, le=90 * 24 * 3600)
    max_uses: int = Field(default=1, ge=1, le=100)

class WorkspaceResponse(BaseModel):
    workspace_id: str
    name: str
    description: Optional[str] = None
    created_at: datetime
    members: List[str] = []
    projects: List[str] = []

    class Config:
        from_attributes = True
