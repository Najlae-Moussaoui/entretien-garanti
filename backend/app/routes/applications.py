from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user
from app.database import get_db
from app.models import Application, ApplicationStatus, CV, Job, User
from app.models.application import ALLOWED_TRANSITIONS
from app.schemas.application import (
    ActivityResponse,
    ApplicationCreate,
    ApplicationResponse,
    ApplicationUpdate,
    StatusUpdate,
)
from app.models import ActivityLog
from app.services.activity import log_activity
from app.services.plans import check_application_quota

router = APIRouter(prefix="/applications", tags=["Candidatures"])


def _get_own_application(db: Session, app_id: int, user: User) -> Application:
    application = db.query(Application).options(joinedload(Application.job)).filter(
        Application.id == app_id, Application.user_id == user.id
    ).first()
    if not application:
        raise HTTPException(404, "Candidature introuvable")
    return application


def _check_own_cv(db: Session, cv_id: int | None, user: User) -> None:
    if cv_id is None:
        return
    cv = db.query(CV).filter(CV.id == cv_id, CV.user_id == user.id).first()
    if not cv:
        raise HTTPException(404, "CV introuvable")


# CREER UNE CANDIDATURE (statut A_ENVOYER)
@router.post("/", response_model=ApplicationResponse, status_code=201)
def create_application(
    data: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Règle d'arrêt
    if not current_user.search_active:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Recherche arrêtée : un entretien a été obtenu. "
            "Utilisez /users/me/resume-search pour reprendre."
        )

    if not db.get(Job, data.job_id):
        raise HTTPException(404, "Offre introuvable")

    _check_own_cv(db, data.cv_id, current_user)

    already = db.query(Application).filter(
        Application.user_id == current_user.id,
        Application.job_id == data.job_id
    ).first()
    if already:
        raise HTTPException(status.HTTP_409_CONFLICT, "Vous avez déjà une candidature pour cette offre")

    # Limite de la formule
    check_application_quota(db, current_user)

    application = Application(
        user_id=current_user.id,
        job_id=data.job_id,
        cv_id=data.cv_id,
        score=data.score,
        match_explanation=data.match_explanation,
        cover_letter=data.cover_letter,
    )
    db.add(application)
    db.flush()
    log_activity(db, current_user.id, "CANDIDATURE_CREEE", f"offre {data.job_id}")
    db.commit()

    return _get_own_application(db, application.id, current_user)


# LISTE DE SES CANDIDATURES
@router.get("/", response_model=list[ApplicationResponse])
def list_applications(
    status_filter: ApplicationStatus | None = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Application).options(joinedload(Application.job)).filter(
        Application.user_id == current_user.id
    )
    if status_filter:
        query = query.filter(Application.status == status_filter.value)

    return query.order_by(Application.created_at.desc(), Application.id.desc()) \
        .offset(skip).limit(limit).all()


# JOURNAL D'ACTIVITE (traçabilité) -- déclaré avant /{id}
@router.get("/activity/log", response_model=list[ActivityResponse])
def activity_log(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(ActivityLog).filter(
        ActivityLog.user_id == current_user.id
    ).order_by(ActivityLog.id.desc()).limit(limit).all()


# CONSULTER UNE CANDIDATURE
@router.get("/{app_id}", response_model=ApplicationResponse)
def get_application(
    app_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return _get_own_application(db, app_id, current_user)


# MODIFIER LA LETTRE / LE CV (le candidat relit et corrige)
@router.put("/{app_id}", response_model=ApplicationResponse)
def update_application(
    app_id: int,
    data: ApplicationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    application = _get_own_application(db, app_id, current_user)

    if application.status != ApplicationStatus.A_ENVOYER.value:
        raise HTTPException(409, "Une candidature déjà envoyée ne peut plus être modifiée")

    changes = data.model_dump(exclude_unset=True)
    if "cv_id" in changes:
        _check_own_cv(db, changes["cv_id"], current_user)
    for field, value in changes.items():
        setattr(application, field, value)

    # Toute modification de la lettre impose une nouvelle validation
    if "cover_letter" in changes:
        application.letter_validated = False

    log_activity(db, current_user.id, "CANDIDATURE_MODIFIEE", f"id {app_id}")
    db.commit()
    return _get_own_application(db, app_id, current_user)


# VALIDER LA LETTRE (transparence : le candidat approuve avant envoi)
@router.post("/{app_id}/validate", response_model=ApplicationResponse)
def validate_letter(
    app_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    application = _get_own_application(db, app_id, current_user)

    if not application.cover_letter:
        raise HTTPException(400, "Aucune lettre à valider")

    application.letter_validated = True
    log_activity(db, current_user.id, "LETTRE_VALIDEE", f"id {app_id}")
    db.commit()
    return _get_own_application(db, app_id, current_user)


# CHANGER LE STATUT (+ REGLE D'ARRET)
@router.patch("/{app_id}/status", response_model=ApplicationResponse)
def update_status(
    app_id: int,
    data: StatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    application = _get_own_application(db, app_id, current_user)

    current = ApplicationStatus(application.status)
    new = data.status

    if new not in ALLOWED_TRANSITIONS[current]:
        raise HTTPException(
            400, f"Transition interdite : {current.value} -> {new.value}"
        )

    if new == ApplicationStatus.ENVOYEE:
        if application.cover_letter and not application.letter_validated:
            raise HTTPException(400, "Validez la lettre de motivation avant l'envoi")
        application.sent_at = datetime.now(timezone.utc)

    application.status = new.value
    log_activity(db, current_user.id, "STATUT_MODIFIE", f"id {app_id}: {current.value} -> {new.value}")

    # ---- RÈGLE D'ARRÊT : entretien obtenu => fin des candidatures ----
    if new == ApplicationStatus.ENTRETIEN:
        current_user.search_active = False
        current_user.interview_at = datetime.now(timezone.utc)

        pending = db.query(Application).filter(
            Application.user_id == current_user.id,
            Application.status == ApplicationStatus.A_ENVOYER.value
        ).all()
        for other in pending:
            other.status = ApplicationStatus.ANNULEE.value
        log_activity(
            db, current_user.id, "RECHERCHE_ARRETEE",
            f"Entretien obtenu ; {len(pending)} candidature(s) annulée(s)"
        )

    db.commit()
    return _get_own_application(db, app_id, current_user)


# SUPPRIMER UNE CANDIDATURE
@router.delete("/{app_id}")
def delete_application(
    app_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    application = _get_own_application(db, app_id, current_user)
    db.delete(application)
    log_activity(db, current_user.id, "CANDIDATURE_SUPPRIMEE", f"id {app_id}")
    db.commit()
    return {"message": "Candidature supprimée", "id": app_id}
