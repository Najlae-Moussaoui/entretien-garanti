from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user
from app.database import get_db
from app.models import Application, ApplicationStatus, User
from app.schemas.application import DashboardResponse
from app.services.plans import count_cvs, count_month_applications, get_user_plan

router = APIRouter(prefix="/dashboard", tags=["Tableau de bord"])


@router.get("/", response_model=DashboardResponse)
def dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    plan = get_user_plan(db, current_user)
    used = count_month_applications(db, current_user.id)

    # Compteurs par statut (tous les statuts présents, même à 0)
    stats = {s.value: 0 for s in ApplicationStatus}
    rows = db.query(Application.status, func.count(Application.id)).filter(
        Application.user_id == current_user.id
    ).group_by(Application.status).all()
    for status_value, n in rows:
        stats[status_value] = n
    stats["TOTAL"] = sum(stats.values())

    base = db.query(Application).options(joinedload(Application.job)).filter(
        Application.user_id == current_user.id
    )

    # Offres recommandées = candidatures à envoyer, meilleur score d'abord
    recommended = base.filter(
        Application.status == ApplicationStatus.A_ENVOYER.value
    ).order_by(Application.score.desc().nulls_last()).limit(5).all()

    recent = base.order_by(Application.created_at.desc(), Application.id.desc()).limit(5).all()

    return {
        "nom": current_user.nom,
        "search_active": current_user.search_active,
        "interview_at": current_user.interview_at,
        "plan": {
            "code": plan.code,
            "name": plan.name,
            "max_applications": plan.max_applications,
            "used_this_month": used,
            "remaining": max(plan.max_applications - used, 0),
            "max_cvs": plan.max_cvs,
            "cvs_count": count_cvs(db, current_user.id),
        },
        "stats": stats,
        "recommended": recommended,
        "recent": recent,
    }
