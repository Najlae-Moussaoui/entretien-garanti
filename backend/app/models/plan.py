from sqlalchemy import Column, Integer, String, Text, Float, Boolean

from app.database import Base


class Plan(Base):
    """Formule commerciale (limites + fonctionnalités)."""
    __tablename__ = "plans"

    id = Column(Integer, primary_key=True, index=True)

    code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)

    price = Column(Float, default=0.0)  # MAD / mois (pas de paiement réel)

    # Limites
    max_applications = Column(Integer, default=5)  # candidatures / mois
    max_cvs = Column(Integer, default=1)

    # Fonctionnalités
    allow_auto_apply = Column(Boolean, default=False)
    allow_cv_adaptation = Column(Boolean, default=False)
    allow_interview_prep = Column(Boolean, default=False)

    is_active = Column(Boolean, default=True)
