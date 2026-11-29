from datetime import datetime
from pydantic import BaseModel, ConfigDict


class JobResponse(BaseModel):
    id: int
    source: str
    title: str
    company: str
    location: str | None = None
    description: str | None = None
    contract_type: str | None = None
    required_skills: str | None = None
    salary: str | None = None
    url: str | None = None
    posted_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
