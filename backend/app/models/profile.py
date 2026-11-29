from sqlalchemy import Column, Integer, ForeignKey, JSON
from sqlalchemy.orm import relationship

from app.database import Base


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    competences = Column(JSON, default=list)
    experiences = Column(JSON, default=list)
    formations = Column(JSON, default=list)
    langues = Column(JSON, default=list)

    preferences = Column(JSON, default=dict)

    # Relation avec User
    user = relationship("User", back_populates="profile")