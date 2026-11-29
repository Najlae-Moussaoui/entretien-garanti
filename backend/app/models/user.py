from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    nom = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)

    # code de la formule (plans.code) : gratuit / essentiel / premium
    formule = Column(String(50), default="gratuit", nullable=False)
    date_inscription = Column(DateTime(timezone=True), server_default=func.now())

    # Règle d'arrêt : False dès qu'un entretien est obtenu
    search_active = Column(Boolean, default=True, nullable=False)
    interview_at = Column(DateTime(timezone=True), nullable=True)

    # Consentement (loi 09-08 / RGPD)
    consent_at = Column(DateTime(timezone=True), nullable=True)

    # Relations (cascade = droit à la suppression des données)
    profile = relationship(
        "Profile", back_populates="user", uselist=False,
        cascade="all, delete-orphan"
    )
    cvs = relationship(
        "CV", back_populates="user", cascade="all, delete-orphan"
    )
    applications = relationship(
        "Application", back_populates="user", cascade="all, delete-orphan"
    )
    activity_logs = relationship(
        "ActivityLog", back_populates="user", cascade="all, delete-orphan"
    )
