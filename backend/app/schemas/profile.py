
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ProfileCreate(BaseModel):
    competences: list[Any] = Field(default_factory=list)
    experiences: list[Any] = Field(default_factory=list)
    formations: list[Any] = Field(default_factory=list)
    langues: list[Any] = Field(default_factory=list)
    preferences: dict[str, Any] = Field(default_factory=dict)


class ProfileUpdate(BaseModel):
    competences: list[Any] | None = None
    experiences: list[Any] | None = None
    formations: list[Any] | None = None
    langues: list[Any] | None = None
    preferences: dict[str, Any] | None = None


class ProfileResponse(BaseModel):
    id: int
    user_id: int
    competences: list[Any]
    experiences: list[Any]
    formations: list[Any]
    langues: list[Any]
    preferences: dict[str, Any]

    model_config = ConfigDict(from_attributes=True)
