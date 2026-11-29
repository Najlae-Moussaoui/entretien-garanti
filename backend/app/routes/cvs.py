
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    File,
    HTTPException,
    status
)
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.cv import CV
from app.models.user import User
from app.core.deps import get_current_user
from app.schemas.cv import CVResponse
from app.services.activity import log_activity
from app.services.cv_extractor import extract_text_from_cv
from app.services.plans import check_cv_quota


router = APIRouter(
    prefix="/cvs",
    tags=["Gestion des CV"]
)

# Dossier de stockage des CV
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads" / "cvs"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 Mo

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


# UPLOAD D'UN CV
@router.post(
    "/upload",
    response_model=CVResponse,
    status_code=status.HTTP_201_CREATED
)
def upload_cv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Limite de CV selon la formule de l'utilisateur
    check_cv_quota(db, current_user)

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Nom de fichier manquant"
        )

    original_filename = Path(file.filename).name
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Formats acceptés : PDF et DOCX uniquement"
        )

    content = file.file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Le fichier est vide"
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="La taille maximale autorisée est 5 Mo"
        )

    # Vérifier la signature du fichier
    if extension == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Le contenu du fichier PDF est invalide"
        )

    if extension == ".docx" and not content.startswith(b"PK"):
        raise HTTPException(
            status_code=400,
            detail="Le contenu du fichier DOCX est invalide"
        )

    stored_filename = f"{uuid4().hex}{extension}"
    file_path = UPLOAD_DIR / stored_filename

    try:
        # Enregistrer le fichier
        file_path.write_bytes(content)

        # Extraire le texte
        extracted_text = extract_text_from_cv(str(file_path))

        # Enregistrer les informations dans PostgreSQL
        new_cv = CV(
            user_id=current_user.id,
            filename=original_filename,
            stored_filename=stored_filename,
            file_type=extension[1:],
            extracted_text=extracted_text
        )

        db.add(new_cv)
        db.flush()
        log_activity(db, current_user.id, "CV_IMPORTE", original_filename)
        db.commit()
        db.refresh(new_cv)

        return new_cv

    except Exception as error:
        db.rollback()

        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=400,
            detail=f"Erreur lors du traitement du CV : {str(error)}"
        ) from error

    finally:
        file.file.close()


# CONSULTER SES CV
@router.get("/", response_model=list[CVResponse])
def get_my_cvs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    cvs = db.query(CV).filter(
        CV.user_id == current_user.id
    ).order_by(CV.uploaded_at.desc()).all()

    return cvs


# CONSULTER UN CV
@router.get("/{cv_id}", response_model=CVResponse)
def get_cv(
    cv_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    cv = db.query(CV).filter(
        CV.id == cv_id,
        CV.user_id == current_user.id
    ).first()

    if not cv:
        raise HTTPException(
            status_code=404,
            detail="CV introuvable"
        )

    return cv


# SUPPRIMER UN CV
@router.delete("/{cv_id}")
def delete_cv(
    cv_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    cv = db.query(CV).filter(
        CV.id == cv_id,
        CV.user_id == current_user.id
    ).first()

    if not cv:
        raise HTTPException(
            status_code=404,
            detail="CV introuvable"
        )

    file_path = UPLOAD_DIR / cv.stored_filename

    try:
        if file_path.exists():
            file_path.unlink()

        db.delete(cv)
        log_activity(db, current_user.id, "CV_SUPPRIME", cv.filename)
        db.commit()

        return {
            "message": "CV supprimé avec succès",
            "cv_id": cv_id
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Erreur lors de la suppression du CV"
        )
