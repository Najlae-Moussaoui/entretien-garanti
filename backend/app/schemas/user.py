from pydantic import BaseModel, Field


class UserUpdate(BaseModel):
    nom: str = Field(min_length=2, max_length=100)


class MessageResponse(BaseModel):
    message: str
