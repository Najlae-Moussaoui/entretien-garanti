
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Profile
from app.models import User
from app.core.deps import get_current_user
from app.schemas.profile import (
    ProfileCreate,
    ProfileUpdate,
    ProfileResponse
)

router = APIRouter(
    prefix="/profiles",
    tags=["Gestion du profil"]
)


# CREER UN PROFIL
@router.post(
    "/",
    response_model=ProfileResponse,
    status_code=status.HTTP_201_CREATED
)
def create_profile(
    profile_data: ProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    existing_profile = db.query(Profile).filter(
        Profile.user_id == current_user.id
    ).first()

    if existing_profile:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vous possédez déjà un profil"
        )

    new_profile = Profile(
        user_id=current_user.id,
        competences=profile_data.competences,
        experiences=profile_data.experiences,
        formations=profile_data.formations,
        langues=profile_data.langues,
        preferences=profile_data.preferences
    )

    db.add(new_profile)
    db.commit()
    db.refresh(new_profile)

    return new_profile


# CONSULTER SON PROFIL
@router.get("/me", response_model=ProfileResponse)
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    profile = db.query(Profile).filter(
        Profile.user_id == current_user.id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profil introuvable. Veuillez créer votre profil."
        )

    return profile


# MODIFIER SON PROFIL
@router.put("/me", response_model=ProfileResponse)
def update_my_profile(
    profile_data: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    profile = db.query(Profile).filter(
        Profile.user_id == current_user.id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profil introuvable. Veuillez d'abord le créer."
        )

    update_data = profile_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)

    return profile
