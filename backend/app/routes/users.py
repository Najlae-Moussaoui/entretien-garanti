from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models import CV, Plan, User
from app.routes.cvs import UPLOAD_DIR
from app.schemas.auth import UserResponse
from app.schemas.plan import PlanChange
from app.schemas.user import MessageResponse, UserUpdate
from app.services.activity import log_activity

router = APIRouter(prefix="/users", tags=["Utilisateurs"])


# MODIFIER SON NOM
@router.put("/me", response_model=UserResponse)
def update_me(
    data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    current_user.nom = data.nom
    db.commit()
    db.refresh(current_user)
    return current_user


# CHANGER DE FORMULE (simulation, aucun paiement réel)
@router.put("/me/plan", response_model=UserResponse)
def change_plan(
    data: PlanChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    plan = db.query(Plan).filter(
        Plan.code == data.code, Plan.is_active.is_(True)
    ).first()
    if not plan:
        raise HTTPException(404, "Formule introuvable")

    old = current_user.formule
    current_user.formule = plan.code
    log_activity(db, current_user.id, "CHANGEMENT_FORMULE", f"{old} -> {plan.code}")
    db.commit()
    db.refresh(current_user)
    return current_user


# REPRENDRE LA RECHERCHE après un entretien (ou une pause)
@router.post("/me/resume-search", response_model=UserResponse)
def resume_search(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    current_user.search_active = True
    log_activity(db, current_user.id, "RECHERCHE_REPRISE")
    db.commit()
    db.refresh(current_user)
    return current_user


# DROIT A LA SUPPRESSION (loi 09-08 / RGPD)
@router.delete("/me", response_model=MessageResponse)
def delete_me(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Supprimer d'abord les fichiers de CV du disque
    stored = [
        c.stored_filename
        for c in db.query(CV).filter(CV.user_id == current_user.id).all()
    ]
    for name in stored:
        path = UPLOAD_DIR / name
        if path.exists():
            path.unlink()

    # Le cascade ORM supprime profil, CV, candidatures et journal
    db.delete(current_user)
    db.commit()
    return {"message": "Compte et données personnelles supprimés"}
