from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user  # noqa: F401  (réexporté)
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)
from app.database import get_db
from app.models import User
from app.schemas.auth import UserRegister, UserLogin, UserResponse, Token
from app.services.activity import log_activity

router = APIRouter(
    prefix="/auth",
    tags=["Authentification"]
)


# INSCRIPTION
@router.post("/register", response_model=UserResponse, status_code=201)
def register(user_data: UserRegister, db: Session = Depends(get_db)):
    email = user_data.email.lower()

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cet email est déjà utilisé"
        )

    new_user = User(
        nom=user_data.nom,
        email=email,
        password_hash=hash_password(user_data.password),
        consent_at=datetime.now(timezone.utc),
    )

    db.add(new_user)
    db.flush()
    log_activity(db, new_user.id, "INSCRIPTION", "Compte créé avec consentement")
    db.commit()
    db.refresh(new_user)

    return new_user


# CONNEXION
@router.post("/login", response_model=Token)
def login(user_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_data.email.lower()).first()

    if not user or not verify_password(user_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect"
        )

    log_activity(db, user.id, "CONNEXION")
    db.commit()

    return {
        "access_token": create_access_token(data={"sub": str(user.id)}),
        "token_type": "bearer"
    }


# RECUPERER L'UTILISATEUR CONNECTE
@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
