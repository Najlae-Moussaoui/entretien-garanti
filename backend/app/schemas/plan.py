from pydantic import BaseModel, ConfigDict


class PlanResponse(BaseModel):
    code: str
    name: str
    description: str | None = None
    price: float
    max_applications: int
    max_cvs: int
    allow_auto_apply: bool
    allow_cv_adaptation: bool
    allow_interview_prep: bool

    model_config = ConfigDict(from_attributes=True)


class PlanChange(BaseModel):
    code: str
