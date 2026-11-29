from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Plan
from app.schemas.plan import PlanResponse

router = APIRouter(prefix="/plans", tags=["Formules"])


# LISTE DES FORMULES (publique : sert à la page tarifs)
@router.get("/", response_model=list[PlanResponse])
def list_plans(db: Session = Depends(get_db)):
    return db.query(Plan).filter(Plan.is_active.is_(True)).order_by(Plan.price).all()
