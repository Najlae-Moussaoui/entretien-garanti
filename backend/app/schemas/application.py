from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.application import ApplicationStatus
from app.schemas.job import JobResponse


class ApplicationCreate(BaseModel):
    job_id: int
    cv_id: int | None = None
    # Renseignés par le module IA (matching + lettre)
    score: float | None = Field(default=None, ge=0, le=100)
    match_explanation: Any | None = None
    cover_letter: str | None = None


class ApplicationUpdate(BaseModel):
    """Modification par le candidat (transparence : il relit/corrige)."""
    cover_letter: str | None = None
    cv_id: int | None = None


class StatusUpdate(BaseModel):
    status: ApplicationStatus


class ApplicationResponse(BaseModel):
    id: int
    user_id: int
    job_id: int
    cv_id: int | None = None
    status: str
    score: float | None = None
    match_explanation: Any | None = None
    cover_letter: str | None = None
    letter_validated: bool
    sent_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    job: JobResponse | None = None

    model_config = ConfigDict(from_attributes=True)


class ActivityResponse(BaseModel):
    id: int
    action: str
    details: str | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class DashboardPlan(BaseModel):
    code: str
    name: str
    max_applications: int
    used_this_month: int
    remaining: int
    max_cvs: int
    cvs_count: int


class DashboardResponse(BaseModel):
    nom: str
    search_active: bool
    interview_at: datetime | None = None
    plan: DashboardPlan
    stats: dict[str, int]
    recommended: list[ApplicationResponse]
    recent: list[ApplicationResponse]
