
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class CVResponse(BaseModel):
    id: int
    user_id: int
    filename: str
    file_type: str
    extracted_text: str | None = None
    uploaded_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
