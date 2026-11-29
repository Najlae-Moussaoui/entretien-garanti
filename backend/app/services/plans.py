from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Application, ApplicationStatus, CV, Plan, User

DEFAULT_PLANS = [
    dict(
        code="gratuit", name="Gratuit", price=0.0,
        description="Découverte : candidatures validées une par une",
        max_applications=5, max_cvs=1,
        allow_auto_apply=False, allow_cv_adaptation=False, allow_interview_prep=False,
    ),
    dict(
        code="essentiel", name="Essentiel", price=99.0,
        description="Plus de candidatures, envoi en un clic, CV adapté par offre",
        max_applications=30, max_cvs=3,
        allow_auto_apply=False, allow_cv_adaptation=True, allow_interview_prep=False,
    ),
    dict(
        code="premium", name="Premium", price=199.0,
        description="Candidatures automatiques + préparation à l'entretien",
        max_applications=100, max_cvs=10,
        allow_auto_apply=True, allow_cv_adaptation=True, allow_interview_prep=True,
    ),
]


def seed_plans(db: Session) -> None:
    """Crée (ou met à jour) les 3 formules."""
    for data in DEFAULT_PLANS:
        plan = db.query(Plan).filter(Plan.code == data["code"]).first()
        if plan:
            for k, v in data.items():
                setattr(plan, k, v)
        else:
            db.add(Plan(**data))
    db.commit()


def get_user_plan(db: Session, user: User) -> Plan:
    plan = db.query(Plan).filter(Plan.code == user.formule).first()
    if not plan:
        raise HTTPException(500, f"Formule '{user.formule}' introuvable. Lancez python -m app.seed")
    return plan


def month_start() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def count_month_applications(db: Session, user_id: int) -> int:
    return db.query(func.count(Application.id)).filter(
        Application.user_id == user_id,
        Application.status != ApplicationStatus.ANNULEE.value,
        Application.created_at >= month_start(),
    ).scalar() or 0


def count_cvs(db: Session, user_id: int) -> int:
    return db.query(func.count(CV.id)).filter(CV.user_id == user_id).scalar() or 0


def check_application_quota(db: Session, user: User) -> None:
    plan = get_user_plan(db, user)
    if count_month_applications(db, user.id) >= plan.max_applications:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"Limite de {plan.max_applications} candidatures/mois atteinte "
            f"pour la formule {plan.name}. Passez à une formule supérieure."
        )


def check_cv_quota(db: Session, user: User) -> None:
    plan = get_user_plan(db, user)
    if count_cvs(db, user.id) >= plan.max_cvs:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"Limite de {plan.max_cvs} CV atteinte pour la formule {plan.name}."
        )
