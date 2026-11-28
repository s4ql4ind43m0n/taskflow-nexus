from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field


class TaskStatus(str, Enum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"


class TaskPriority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Role(str, Enum):
    ADMIN = "admin"
    MEMBER = "member"


class ORMBaseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# Emails are validated by email-validator and stored in lower case, so login
# and the uniqueness check are case-insensitive.
Email = Annotated[EmailStr, Field(max_length=255), AfterValidator(lambda value: value.lower())]
Password = Annotated[str, Field(min_length=8, max_length=128)]


# --- Auth -------------------------------------------------------------------


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Lifetime of the token in seconds.")


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: Email
    password: Password


# --- Users ------------------------------------------------------------------


class UserBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: Email


class UserCreate(UserBase):
    password: Password
    role: Role = Role.MEMBER


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: Email | None = None
    password: Password | None = None
    role: Role | None = None


class UserRead(ORMBaseModel):
    id: int
    name: str
    email: str
    role: Role
    created_at: datetime | None = None


class UserListResponse(BaseModel):
    items: list[UserRead]
    total: int
    skip: int
    limit: int


# --- Projects ---------------------------------------------------------------


class ProjectBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)


class ProjectCreate(ProjectBase):
    # Defaults to the caller. Only admins may create projects for someone else.
    user_id: int | None = Field(default=None, gt=0)


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    user_id: int | None = Field(default=None, gt=0)


class ProjectRead(ORMBaseModel):
    id: int
    title: str
    description: str | None = None
    user_id: int
    created_at: datetime | None = None


class ProjectListResponse(BaseModel):
    items: list[ProjectRead]
    total: int
    skip: int
    limit: int


# --- Tasks ------------------------------------------------------------------


class TaskBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    due_date: date | None = None


class TaskCreate(TaskBase):
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    project_id: int = Field(..., gt=0)


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None
    project_id: int | None = Field(default=None, gt=0)


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


class TaskPriorityUpdate(BaseModel):
    priority: TaskPriority


class TaskRead(ORMBaseModel):
    id: int
    title: str
    description: str | None = None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None = None
    is_deleted: bool
    project_id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None
    completed_at: datetime | None = None


class TaskListResponse(BaseModel):
    items: list[TaskRead]
    total: int
    skip: int
    limit: int


class TaskEventRead(ORMBaseModel):
    id: int
    task_id: int
    actor_id: int | None = None
    event_type: str
    old_value: str | None = None
    new_value: str | None = None
    occurred_at: datetime


# --- Reports ----------------------------------------------------------------


class OrgSummary(BaseModel):
    as_of: date
    users: int
    projects: int
    tasks: int
    open_tasks: int
    in_progress_tasks: int
    done_tasks: int
    overdue_tasks: int
    completion_rate: float = Field(description="done_tasks / tasks, 0 to 1 (0 when there are no tasks).")
    median_cycle_time_days: float | None = Field(
        description="Median of completed_at - created_at over DONE tasks, in days."
    )
    completed_last_30_days: int


class PersonalSummary(BaseModel):
    as_of: date
    projects: int
    tasks: int
    open_tasks: int
    in_progress_tasks: int
    done_tasks: int
    overdue_tasks: int
    due_next_7_days: int
    completion_rate: float
    median_cycle_time_days: float | None
    completed_last_30_days: int


class WeeklyPoint(BaseModel):
    week_start: date
    created: int
    completed: int


class TrendResponse(BaseModel):
    as_of: date
    weeks: int
    points: list[WeeklyPoint]


class WorkloadRow(BaseModel):
    user_id: int
    name: str
    email: str
    role: Role
    projects: int
    open_tasks: int
    overdue_tasks: int
    done_last_30_days: int


class ProjectProgressRow(BaseModel):
    project_id: int
    title: str
    owner_id: int
    owner_name: str
    total: int
    todo: int
    in_progress: int
    done: int
    overdue: int
    progress: float = Field(description="done / total, 0 to 1.")


class CountByKey(BaseModel):
    key: str
    count: int


class Breakdown(BaseModel):
    as_of: date
    by_status: list[CountByKey]
    by_priority: list[CountByKey]


class TaskListItem(BaseModel):
    id: int
    title: str
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    project_id: int
    project_title: str
    owner_id: int
    owner_name: str
    days_overdue: int | None = None
    days_until_due: int | None = None


class TaskListReport(BaseModel):
    as_of: date
    total: int
    items: list[TaskListItem]
