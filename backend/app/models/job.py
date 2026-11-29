from sqlalchemy import (
    Column, Integer, String, Text, DateTime, UniqueConstraint
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_job_source_extid"),
    )

    id = Column(Integer, primary_key=True, index=True)

    source = Column(String(50), nullable=False, default="demo", index=True)
    external_id = Column(String(100), nullable=True)

    title = Column(String(255), nullable=False)
    company = Column(String(255), nullable=False)
    location = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    contract_type = Column(String(100), nullable=True)
    required_skills = Column(Text, nullable=True)
    salary = Column(String(100), nullable=True)
    url = Column(String(500), nullable=True)

    posted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    applications = relationship("Application", back_populates="job")
