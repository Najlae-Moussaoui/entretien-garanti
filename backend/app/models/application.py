import enum

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey, Float, Boolean,
    JSON, UniqueConstraint
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class ApplicationStatus(str, enum.Enum):
    A_ENVOYER = "A_ENVOYER"
    ENVOYEE = "ENVOYEE"
    REPONSE = "REPONSE"
    ENTRETIEN = "ENTRETIEN"
    REFUS = "REFUS"
    ANNULEE = "ANNULEE"  # annulée par la règle d'arrêt ou par l'utilisateur


# Transitions autorisées
ALLOWED_TRANSITIONS = {
    ApplicationStatus.A_ENVOYER: {ApplicationStatus.ENVOYEE, ApplicationStatus.ANNULEE},
    ApplicationStatus.ENVOYEE: {
        ApplicationStatus.REPONSE,
        ApplicationStatus.ENTRETIEN,
        ApplicationStatus.REFUS,
    },
    ApplicationStatus.REPONSE: {ApplicationStatus.ENTRETIEN, ApplicationStatus.REFUS},
    ApplicationStatus.ENTRETIEN: set(),
    ApplicationStatus.REFUS: set(),
    ApplicationStatus.ANNULEE: set(),
}


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_application_user_job"),
    )

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False, index=True)
    cv_id = Column(Integer, ForeignKey("cvs.id", ondelete="SET NULL"), nullable=True)

    status = Column(
        String(30), default=ApplicationStatus.A_ENVOYER.value,
        nullable=False, index=True
    )

    # Résultat du matching (rempli par le module IA)
    score = Column(Float, nullable=True)
    match_explanation = Column(JSON, nullable=True)

    cv_file = Column(String(255), nullable=True)
    cover_letter = Column(Text, nullable=True)
    letter_validated = Column(Boolean, default=False, nullable=False)

    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

    user = relationship("User", back_populates="applications")
    job = relationship("Job", back_populates="applications")
