from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models import Job, User
from app.schemas.job import JobResponse

router = APIRouter(prefix="/jobs", tags=["Offres d'emploi"])


# LISTE / RECHERCHE D'OFFRES
@router.get("/", response_model=list[JobResponse])
def list_jobs(
    q: str | None = Query(None, description="Mot-clé (titre, entreprise, description, compétences)"),
    location: str | None = None,
    source: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Job)

    if q:
        like = f"%{q}%"
        query = query.filter(or_(
            Job.title.ilike(like),
            Job.company.ilike(like),
            Job.description.ilike(like),
            Job.required_skills.ilike(like),
        ))
    if location:
        query = query.filter(Job.location.ilike(f"%{location}%"))
    if source:
        query = query.filter(Job.source == source)

    return query.order_by(Job.id.desc()).offset(skip).limit(limit).all()


# DETAIL D'UNE OFFRE
@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Offre introuvable")
    return job
