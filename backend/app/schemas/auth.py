
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator


# Schéma pour l'inscription
class UserRegister(BaseModel):
    nom: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    # Consentement obligatoire (loi 09-08 / RGPD)
    accepte_conditions: bool

    @field_validator("accepte_conditions")
    @classmethod
    def must_accept(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Le consentement au traitement des données est obligatoire")
        return v


# Schéma pour la connexion
class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


# Schéma pour le token JWT
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# Schéma des informations publiques de l'utilisateur
class UserResponse(BaseModel):
    id: int
    nom: str
    email: EmailStr
    formule: str
    search_active: bool = True
    interview_at: datetime | None = None
    date_inscription: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
