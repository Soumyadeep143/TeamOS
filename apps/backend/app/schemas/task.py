from datetime import date

from pydantic import BaseModel, Field, field_validator
from typing import List, Optional

class ChecklistItem(BaseModel):
    title: str = Field(..., min_length=1)
    completed: bool = False

def _check_due_date(value: Optional[str]) -> Optional[str]:
    """A due date must be a real calendar date, or an empty string meaning 'clear it'.

    Checking the shape alone would accept 2027-02-30, which is not a day.
    """
    if value is None or value == "":
        return value
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("due_date must be a real date in YYYY-MM-DD form") from exc
    return value


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Task title")
    assignee: Optional[str] = Field(None, description="User ID of assignee")
    checklist: List[ChecklistItem] = Field(default_factory=list, description="Task checklist items")
    due_date: Optional[str] = Field(None, description="Due date as YYYY-MM-DD, or null for none")

    _due = field_validator("due_date")(classmethod(lambda cls, v: _check_due_date(v)))

class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    assignee: Optional[str] = None
    status: Optional[str] = None
    progress: Optional[int] = Field(None, ge=0, le=100)
    checklist: Optional[List[ChecklistItem]] = None
    due_date: Optional[str] = Field(
        None, description="Due date as YYYY-MM-DD, or an empty string to clear it"
    )

    _due = field_validator("due_date")(classmethod(lambda cls, v: _check_due_date(v)))

class TaskResponse(BaseModel):
    task_id: str
    title: str
    assignee: Optional[str] = None
    status: str
    progress: int
    checklist: List[ChecklistItem] = []
    due_date: Optional[str] = None
    # Computed from the due date and the status, never stored, so it cannot go stale.
    overdue: bool = False

    class Config:
        from_attributes = True
